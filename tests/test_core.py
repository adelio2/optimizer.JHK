import ctypes
import unittest
from dataclasses import replace
from unittest.mock import patch

from optimizer_jhk.diagnostics import (
    GIB, MemorySnapshot, PerformanceInformation, assess,
    read_windows_memory, snapshot_from_info, _performance_reader,
)
from fixtures import demo_snapshot
from lab_fixture import Lab


class MemoryTests(unittest.TestCase):
    def setUp(self):
        _performance_reader.cache_clear()
        self.addCleanup(_performance_reader.cache_clear)

    def test_demo_has_clear_origin(self):
        self.assertIn("SIMULACIÓN", demo_snapshot().source)
        self.assertEqual(demo_snapshot().used_percent, 87.5)

    def test_invalid_measurements_are_rejected(self):
        for field, value in [("total_bytes", 0), ("available_bytes", -1),
                             ("available_bytes", 9 * GIB), ("committed_bytes", -1),
                             ("committed_bytes", 17 * GIB), ("commit_limit_bytes", 0)]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                replace(demo_snapshot(), **{field: value})

    def test_high_use_is_not_called_a_leak(self):
        notes = assess(demo_snapshot())
        self.assertTrue(any("Poca RAM" in note for note in notes))
        self.assertTrue(any("no demuestra" in note for note in notes))

    def test_commit_pressure_independent_of_physical_use(self):
        sample = replace(demo_snapshot(), available_bytes=4 * GIB, committed_bytes=15 * GIB)
        notes = assess(sample)
        self.assertTrue(any("cerca del límite" in note for note in notes))
        self.assertFalse(any("Poca RAM" in note for note in notes))

    def test_normal_sample(self):
        self.assertIn("no supera", assess(replace(demo_snapshot(), available_bytes=4 * GIB))[0])

    def test_native_page_counts_are_converted_to_bytes(self):
        info = PerformanceInformation()
        info.PageSize = 4096
        info.PhysicalTotal = 2097152
        info.PhysicalAvailable = 262144
        info.CommitTotal = 2359296
        info.CommitLimit = 4194304
        snapshot = snapshot_from_info(info)
        self.assertEqual(snapshot.total_bytes, 8 * GIB)
        self.assertEqual(snapshot.available_bytes, GIB)
        self.assertEqual(snapshot.committed_bytes, 9 * GIB)
        self.assertEqual(snapshot.commit_limit_bytes, 16 * GIB)

    def test_bad_page_size_fails(self):
        with self.assertRaises(ValueError):
            snapshot_from_info(PerformanceInformation())

    def test_native_structure_layout(self):
        expected = 104 if ctypes.sizeof(ctypes.c_void_p) == 8 else 56
        self.assertEqual(ctypes.sizeof(PerformanceInformation), expected)

    def test_non_windows_is_explicit(self):
        with patch("optimizer_jhk.diagnostics.sys.platform", "linux"):
            with self.assertRaises(OSError):
                read_windows_memory()

    def test_api_failure_does_not_become_fake_success(self):
        class FailingFunction:
            def __call__(self, *args):
                return 0
        class FakeLibrary:
            GetPerformanceInfo = FailingFunction()
        # No real Windows API is loaded or invoked by this test.
        with patch("optimizer_jhk.diagnostics.sys.platform", "win32"), \
             patch.object(ctypes, "WinDLL", return_value=FakeLibrary(), create=True), \
             patch.object(ctypes, "get_last_error", return_value=5, create=True), \
             patch.object(ctypes, "WinError", return_value=OSError("denied"), create=True):
            with self.assertRaisesRegex(OSError, "denied"):
                read_windows_memory()


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()

    def test_preview_does_not_apply(self):
        self.lab.plan()
        self.assertTrue(self.lab.enabled)
        self.assertEqual(self.lab.revision, 0)

    def test_requires_explicit_approval(self):
        self.assertEqual(self.lab.apply(self.lab.plan()).status, "blocked")
        self.assertTrue(self.lab.enabled)

    def test_success_and_idempotence(self):
        self.assertEqual(self.lab.apply(self.lab.plan(), approved=True).status, "applied")
        self.assertFalse(self.lab.enabled)
        self.assertEqual(self.lab.apply(self.lab.plan(), approved=True).status, "unchanged")

    def test_access_denied_does_not_change_state(self):
        result = self.lab.apply(self.lab.plan(), approved=True, fault="denied")
        self.assertEqual(result.status, "blocked")
        self.assertTrue(self.lab.enabled)
        self.assertEqual(self.lab.revision, 0)

    def test_verification_failure_rolls_back(self):
        result = self.lab.apply(self.lab.plan(), approved=True, fault="verify")
        self.assertEqual(result.status, "rolled_back")
        self.assertTrue(self.lab.enabled)

    def test_failed_reversal_is_reported_honestly(self):
        result = self.lab.apply(self.lab.plan(), approved=True, fault="rollback")
        self.assertEqual(result.status, "recovery_required")
        self.assertFalse(self.lab.enabled)

    def test_old_plan_rejected_even_after_reversal(self):
        plan = self.lab.plan()
        self.lab.apply(plan, approved=True, fault="verify")
        self.assertEqual(self.lab.apply(plan, approved=True).status, "conflict")

    def test_reversal_failure_stops_subsequent_operations(self):
        self.lab.apply(self.lab.plan(), approved=True, fault="rollback")
        self.assertEqual(self.lab.apply(self.lab.plan(), approved=True).status, "blocked")
        self.assertTrue(self.lab.recovery_required)

    def test_unknown_targets_and_actions_are_blocked(self):
        for plan in [replace(self.lab.plan(), target="Windows.Update"),
                     replace(self.lab.plan(), after=True)]:
            self.assertEqual(self.lab.apply(plan, approved=True).status, "blocked")
        self.assertTrue(self.lab.enabled)

    def test_history_records_failure_and_success(self):
        self.lab.apply(self.lab.plan(), approved=True, fault="denied")
        self.lab.apply(self.lab.plan(), approved=True)
        self.assertEqual([entry.status for entry in self.lab.history], ["blocked", "applied"])


if __name__ == "__main__":
    unittest.main()
