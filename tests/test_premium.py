import unittest
from unittest.mock import Mock, patch

from optimizer_jhk.premium_services import AlertService, CachedService, Plan, ProcessManagerService


class PremiumTests(unittest.TestCase):
    def test_trial_is_not_renewed_by_clicking_twice(self):
        plan=Plan(":memory:")
        self.addCleanup(plan.db.close)
        with patch("time.time",return_value=1000):
            self.assertFalse(plan.pro)
            self.assertTrue(plan.trial())
            plan.count()
            self.assertEqual(plan.used(),1)
        with patch("time.time",return_value=1001+7*86400):
            self.assertFalse(plan.trial())

    def test_cache(self):
        service=CachedService()
        service.read=Mock(side_effect=[1,2])
        with patch("time.monotonic",side_effect=[1,1.499,1.5]):
            self.assertEqual([service.sample() for _ in range(3)],[1,1,2])

    def test_growth_windows_and_reused_pid(self):
        def run(last,age,changed=False):
            service=AlertService()
            for t in range(0,age+1,2):
                row=dict(key=(7,2 if t==age and changed else 1),ram=(last if t==age else 100)*2**20)
                result=service.update(t,[row])
            return bool(result)
        self.assertTrue(run(301,30))
        self.assertFalse(run(300,30))
        self.assertTrue(run(151,60))
        self.assertFalse(run(150,60))
        self.assertFalse(run(999,60,True))

    def test_reused_pid_is_never_terminated(self):
        target=Mock(pid=42)
        target.create_time.return_value=2
        with patch("psutil.Process",side_effect=[target,Mock(pid=12)]),self.assertRaises(ValueError):
            ProcessManagerService.act((42,1))
        target.terminate.assert_not_called()
