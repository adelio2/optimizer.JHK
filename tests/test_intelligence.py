import unittest
from collections import deque, namedtuple
from types import SimpleNamespace

from optimizer_jhk.diagnostics import GIB
from optimizer_jhk.intelligence import evaluate
from optimizer_jhk.processes import ProcessRow
from optimizer_jhk.startup import StartupEntry


Disk = namedtuple("Disk", "total free")


class AnalysisTests(unittest.TestCase):
    def analyze(self, disk=None, status=None, startup=None, memory=None, rows=(), history=None, now=0):
        return evaluate(disk, startup, status or {}, memory, rows,
                        deque(maxlen=3) if history is None else history, now)

    def test_missing_is_not_success(self):
        result = self.analyze()
        self.assertIsNone(result.score)
        self.assertEqual(result.coverage, 0)
        self.assertFalse(result.findings)

    def test_explainable_partial_score(self):
        result = self.analyze(Disk(100*GIB, 5*GIB), {"integrity":"Healthy"})
        self.assertEqual((result.score,result.coverage), (75,60))
        self.assertEqual(len(result.findings), 1)
        self.assertTrue(all(vars(result.findings[0]).values()))

    def test_large_disk_with_ample_space(self):
        result = self.analyze(Disk(2000*GIB, 60*GIB))
        self.assertEqual(result.checks[0].earned, 30)
        self.assertFalse(result.findings)

    def test_full_coverage(self):
        status = {"integrity":"Healthy", "updates":0, "restart":False}
        result = self.analyze(Disk(100*GIB,90*GIB), status, [])
        self.assertEqual((result.score,result.coverage),(100,100))

    def test_multiple_signals_do_not_double_count(self):
        status = {"integrity":"Repairable", "updates":3, "restart":True}
        result = self.analyze(Disk(100*GIB,GIB), status, [StartupEntry("X","",True)])
        self.assertEqual(result.score,30)
        self.assertEqual(len(result.findings),5)

    def test_busy_memory_is_context_only(self):
        row = ProcessRow("editor", 37, 4*GIB, 11)
        memory = SimpleNamespace(available_bytes=GIB,total_bytes=16*GIB)
        result = self.analyze(memory=memory, rows=[row])
        self.assertEqual(result.findings[0].severity,"Informativa")
        self.assertIsNone(result.score)

    def test_growth_requires_same_instance_and_duration(self):
        def sample(history, stamp, size, clock):
            return self.analyze(rows=[ProcessRow("app", 31, size, stamp)], history=history, now=clock)
        for final_stamp, duration, expected in [(1,60,True),(1,20,False),(2,60,False)]:
            history = deque(maxlen=3)
            sample(history,1,GIB,0)
            sample(history,1,GIB+1,10)
            result = sample(history,final_stamp,2*GIB,duration)
            self.assertEqual(bool(result.findings), expected)

    def test_duplicates_are_only_for_review(self):
        result = self.analyze(startup=[StartupEntry("A","app.exe",True),StartupEntry("B","app.exe",True)])
        self.assertEqual(result.checks[-1].earned,10)
        self.assertEqual(result.findings[0].severity,"Informativa")
