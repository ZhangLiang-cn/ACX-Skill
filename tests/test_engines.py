import tempfile
import unittest
from unittest.mock import patch

from acx import config, knowledge, lab, memory, planning, runtime, service, verification
from acx.store import Database, Store


class Engines(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ctx = Database(folder.name).connect()
        self.s = Store(self.ctx.__enter__(), "alpha")
        self.addCleanup(self.ctx.__exit__, None, None, None)
        self.kb = service.command(self.s, "base", {"name": "制度"})["id"]
        knowledge.index(
            self.s, self.kb, "业务手册", [("第 8 页", "采购申请应在10日内完成审批。")]
        )

    def test_retrieval_modes_and_provenance(self):
        for mode in ("BM25", "本地向量", "混合检索"):
            self.assertEqual(
                knowledge.search(self.s, "采购申请", mode=mode)[0]["source"], "第 8 页"
            )

    def test_duplicate_and_isolation(self):
        with self.assertRaises(ValueError):
            knowledge.index(
                self.s, self.kb, "another", [("正文", "采购申请应在10日内完成审批。")]
            )
        self.assertFalse(knowledge.search(Store(self.s.db, "beta"), "采购"))

    def test_conflict_and_missing_evidence(self):
        for answer, status in [
            ("采购申请应在15日内完成审批", "数字或日期冲突"),
            ("采购申请应在10日内完成审批", "与原文一致"),
            ("香蕉成熟度", "证据不足"),
        ]:
            self.assertEqual(
                verification.verify(self.s, answer)["claims"][0]["verdict"], status
            )

    def test_auto_correction_requires_independent_agreement(self):
        config.save(self.s, "verify", {"correct": True})
        model = self.s.put(
            "models",
            {
                "name": "核验测试模型",
                "model": "fixture",
                "context": 4096,
                "price": 0,
                "keyEnv": "",
            },
        )
        generated = "采购申请应在15日内完成审批。"

        with patch("acx.runtime.models.complete", return_value=(generated, 12)):
            single_source = runtime.run(
                self.s, "采购申请审批期限是什么？", model["id"]
            )
        self.assertIn("15日", single_source["answer"])
        single_review = next(
            item["detail"]
            for item in single_source["steps"]
            if item["name"] == "结果验证"
        )
        self.assertFalse(single_review["safeToAutoCorrect"])
        self.assertEqual(single_review["claims"][0]["independentSources"], 1)

        knowledge.index(
            self.s,
            self.kb,
            "第二份审批手册",
            [("第 3 页", "采购申请应在10日内完成审批。补充说明：本手册适用于常规采购。")],
        )
        with patch("acx.runtime.models.complete", return_value=(generated, 12)):
            agreed_sources = runtime.run(
                self.s, "采购申请审批期限是什么？", model["id"]
            )
        self.assertIn("10日", agreed_sources["answer"])
        self.assertNotIn("15日", agreed_sources["answer"])
        correction = next(
            item["detail"]
            for item in agreed_sources["steps"]
            if item["name"] == "自动修正"
        )
        self.assertEqual(correction["状态"], "已执行")

        knowledge.index(
            self.s,
            self.kb,
            "第三份旧版手册",
            [("第 1 页", "采购申请应在12日内完成审批。旧版流程说明。")],
        )
        with patch("acx.runtime.models.complete", return_value=(generated, 12)):
            conflicting_sources = runtime.run(
                self.s, "采购申请审批期限是什么？", model["id"]
            )
        self.assertIn("15日", conflicting_sources["answer"])
        conflict_review = next(
            item["detail"]
            for item in conflicting_sources["steps"]
            if item["name"] == "结果验证"
        )
        self.assertFalse(conflict_review["safeToAutoCorrect"])
        self.assertEqual(conflict_review["claims"][0]["verdict"], "来源间冲突")
        blocked = next(
            item["detail"]
            for item in conflicting_sources["steps"]
            if item["name"] == "自动修正"
        )
        self.assertEqual(blocked["状态"], "已阻止")

    def test_model_planner_selects_real_runtime_actions(self):
        model = self.s.put(
            "models",
            {
                "name": "规划验证模型",
                "model": "fixture",
                "context": 4096,
                "price": 0,
                "keyEnv": "",
            },
        )
        question = (
            "请分析这项复杂业务需求的约束、依赖、风险和交付路径，并给出分阶段建议，"
            "说明哪些信息必须先核实、哪些环节可以并行推进，以及如何验证最终结果。"
        )
        plan_json = (
            '{"actions":["generate_answer","verify_answer"],'
            '"rationale":"当前问题可直接解释，不需要调用知识库或历史记忆。"}'
        )
        with patch(
            "acx.models.complete",
            side_effect=[(plan_json, 7), ("模型给出的综合结论。", 11)],
        ):
            trace = runtime.run(self.s, question, model["id"])

        plan_step = next(
            item["detail"] for item in trace["steps"] if item["name"] == "任务规划"
        )
        retrieval_step = next(
            item["detail"]
            for item in trace["steps"]
            if item["name"] == "知识与记忆检索"
        )
        self.assertEqual(plan_step["规划器"], "模型辅助规划")
        self.assertEqual(plan_step["动作"], ["generate_answer", "verify_answer"])
        self.assertEqual(retrieval_step["证据"], [])
        self.assertEqual(retrieval_step["记忆"], [])
        self.assertEqual(trace["tokens"], 18)

    def test_planner_rejects_unlisted_actions_and_falls_back(self):
        model = self.s.put(
            "models",
            {
                "name": "规划夹具",
                "model": "fixture",
                "context": 4096,
                "price": 0,
                "keyEnv": "",
            },
        )
        question = "请分析这个复杂问题并规划执行路径。"
        with patch(
            "acx.models.complete",
            return_value=(
                '{"actions":["run_shell","read_private_files"],"rationale":"越权动作"}',
                3,
            ),
        ):
            plan = planning.build_plan(
                question,
                model,
                "复杂",
                {},
                enabled=True,
                verify_enabled=True,
            )
        self.assertEqual(plan["source"], "本地规则回退")
        self.assertIn("search_knowledge", plan["actions"])
        self.assertNotIn("run_shell", plan["actions"])
        self.assertTrue(plan["error"])

    def test_external_embedding_semantic_retrieval_and_reindex_guard(self):
        embedding_model = self.s.put(
            "models",
            {
                "name": "语义向量测试模型",
                "model": "embedding-fixture",
                "role": "Embedding（登记）",
                "url": "http://127.0.0.1:1234/v1",
                "context": 4096,
                "price": 0,
                "keyEnv": "",
            },
        )
        config.save(
            self.s,
            "rag",
            {"embedding": "外部 Embedding", "embeddingModel": embedding_model["id"]},
        )

        def fixture_embed(model, texts):
            return [
                [1.0, 0.0]
                if "采购申请" in text or "流程时限" in text
                else [0.0, 1.0]
                for text in texts
            ]

        with patch("acx.knowledge.models.embed", side_effect=fixture_embed):
            with self.assertRaisesRegex(ValueError, "重建"):
                knowledge.search(self.s, "流程时限", mode="向量检索")
            old_document = self.s.all("docs")[0]
            knowledge.index(
                self.s,
                self.kb,
                old_document["name"],
                old_document["sections"],
                old_document["id"],
            )
            knowledge.index(
                self.s,
                self.kb,
                "采购手册",
                [("第 1 页", "采购申请须在10日内完成审批。")],
            )
            knowledge.index(
                self.s,
                self.kb,
                "水果指南",
                [("第 2 页", "香蕉成熟度由品种和储存条件决定。")],
            )
            hits = knowledge.search(self.s, "流程时限", mode="向量检索")
            lexical_hits = knowledge.search(self.s, "流程时限", mode="BM25")

        self.assertEqual(hits[0]["name"], "采购手册")
        self.assertEqual(lexical_hits, [])

        replacement_model = self.s.put(
            "models",
            {
                "name": "另一向量模型",
                "model": "embedding-fixture-2",
                "role": "Embedding（登记）",
                "url": "http://127.0.0.1:1234/v1",
                "context": 4096,
                "price": 0,
                "keyEnv": "",
            },
        )
        config.save(self.s, "rag", {"embeddingModel": replacement_model["id"]})
        with patch("acx.knowledge.models.embed", side_effect=fixture_embed):
            with self.assertRaisesRegex(ValueError, "重建"):
                knowledge.search(self.s, "流程时限", mode="向量检索")

    def test_memory_layers_and_decay(self):
        for layer in memory.LAYERS:
            memory.save(
                self.s, {"text": "采购流程", "layer": layer, "expiry": "2000-01-01"}
            )
        self.assertFalse(memory.recall(self.s, "采购"))
        with self.assertRaises(ValueError):
            memory.save(self.s, {"text": "hi", "layer": "other"})

    def test_defensive_regression(self):
        report = lab.run(self.s, list(lab.CASES))
        self.assertEqual(report["passed"], 4)

    def test_local_trace(self):
        trace = runtime.run(self.s, "采购申请")
        self.assertIn("10日", trace["answer"])
        self.assertIsNone(trace["tokens"])
        self.assertEqual(trace["model"], "本地证据摘录")

    def test_delete_cascades_and_import(self):
        b = service.command(self.s, "backup", {})
        service.command(self.s, "delete", {"kind": "bases", "id": self.kb})
        self.assertFalse(self.s.all("docs"))
        service.command(self.s, "restore", {"backup": b})
        self.assertEqual(len(self.s.all("docs")), 1)
