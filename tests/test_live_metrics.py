import ctypes
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from optimizer_jhk.diagnostics import demo_snapshot
from optimizer_jhk.live_metrics import FileTime, LiveSampler, ProcessMemory, cpu_percent
from optimizer_jhk.sampling import SingleFlight


class FakeCounters:
    def __init__(self):
        self.ticks = (100, 200, 100)
        self.fail_cpu = False

    def memory(self):
        return demo_snapshot()

    def cpu(self):
        if self.fail_cpu:
            raise PermissionError("test")
        return self.ticks

    def disk(self):
        return "TEST:", SimpleNamespace(total=1000, used=400, free=600)

    def own_memory(self):
        return 20 * 1024 ** 2


class LiveTests(unittest.TestCase):
    def test_cpu_first_sample_is_not_a_fake_zero(self):
        self.assertIsNone(cpu_percent(None, (100, 200, 100)))

    def test_cpu_subtracts_idle_from_kernel(self):
        self.assertEqual(cpu_percent((100, 200, 100), (150, 270, 130)), 50.0)

    def test_cpu_idle_and_busy(self):
        self.assertEqual(cpu_percent((0, 0, 0), (100, 100, 0)), 0.0)
        self.assertEqual(cpu_percent((0, 0, 0), (0, 100, 100)), 100.0)

    def test_invalid_deltas_do_not_produce_percentages(self):
        for previous, current in [((1, 1, 1), (1, 1, 1)), ((10, 20, 10), (1, 2, 1)),
                                  ((0, 0, 0), (100, 10, 10))]:
            self.assertIsNone(cpu_percent(previous, current))

    def test_native_layout(self):
        self.assertEqual(ctypes.sizeof(FileTime), 8)
        self.assertEqual(ctypes.sizeof(ProcessMemory), 72 if ctypes.sizeof(ctypes.c_void_p) == 8 else 40)
        value = FileTime(3, 2)
        self.assertEqual(value.ticks, 2 * 2 ** 32 + 3)

    def test_sampler_uses_two_samples_and_wall_interval(self):
        counters = FakeCounters()
        times = iter([0, 0.1, 0.2, 3, 3.1, 3.2])
        sampler = LiveSampler(counters, clock=lambda: next(times))
        first = sampler.sample()
        self.assertIsNone(first.cpu_percent)
        counters.ticks = (150, 270, 130)
        second = sampler.sample()
        self.assertEqual(second.cpu_percent, 50.0)
        self.assertAlmostEqual(second.cpu_interval_seconds, 3)
        self.assertEqual(second.own_working_set_bytes, 20 * 1024 ** 2)

    def test_partial_failure_does_not_replace_good_readings(self):
        counters = FakeCounters()
        with patch.object(counters, "disk", side_effect=OSError("offline")):
            result = LiveSampler(counters).sample()
        self.assertIsNone(result.disk)
        self.assertIn("Disco", result.errors)
        self.assertIsNotNone(result.memory)

    def test_cpu_failure_discards_baseline(self):
        counters = FakeCounters()
        sampler = LiveSampler(counters)
        sampler.sample()
        counters.fail_cpu = True
        self.assertIn("CPU", sampler.sample().errors)
        counters.fail_cpu = False
        counters.ticks = (150, 270, 130)
        self.assertIsNone(sampler.sample().cpu_percent)


class WorkerTests(unittest.TestCase):
    def test_overlapping_requests_are_rejected_and_queue_is_bounded(self):
        gate = threading.Event()
        calls = []

        def read():
            calls.append(1)
            gate.wait(2)
            return 42

        worker = SingleFlight(read)
        try:
            self.assertTrue(worker.request())
            for _ in range(20):
                self.assertFalse(worker.request())
            gate.set()
            worker.thread.join(2)
            self.assertFalse(worker.thread.is_alive())
            self.assertFalse(worker.request())  # Result must be consumed first.
            self.assertEqual(worker.take(), (42, None))
            self.assertEqual(calls, [1])
            self.assertIsNone(worker.take())
        finally:
            gate.set()
            worker.close()

    def test_reader_exception_is_delivered(self):
        def read():
            raise OSError("denied")
        worker = SingleFlight(read)
        worker.request()
        worker.thread.join(2)
        value, error = worker.take()
        self.assertIsNone(value)
        self.assertIn("denied", error)
        self.assertFalse(worker.busy)
        worker.close()

    def test_close_during_blocked_read_does_not_wait_or_resubmit(self):
        gate = threading.Event()
        worker = SingleFlight(lambda: gate.wait(2))
        worker.request()
        worker.close()
        self.assertFalse(worker.request())
        gate.set()
        worker.thread.join(2)
        self.assertIsNone(worker.take())


if __name__ == "__main__":
    unittest.main()
