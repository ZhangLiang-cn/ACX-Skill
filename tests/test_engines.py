import tempfile
import unittest
from unittest.mock import patch

from acx import config, knowledge, lab, memory, runtime, service, verification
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
