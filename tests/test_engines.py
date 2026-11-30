import tempfile
import unittest

from acx import knowledge, lab, memory, runtime, service, verification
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
