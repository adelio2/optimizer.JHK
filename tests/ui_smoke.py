"""UI checks with injected counters; no real operating-system readings."""
import sys
import threading
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tkinter as tk
from optimizer_jhk.diagnostics import demo_snapshot
from optimizer_jhk.live_metrics import LiveSnapshot
from optimizer_jhk.ui import Application


def pump_until(root, predicate):
    expired = []
    token = root.after(2000, lambda: (expired.append(True), root.quit()))
    def check():
        if predicate():
            root.quit()
        else:
            root.after(10, check)
    check()
    if not predicate():
        root.mainloop()
    root.after_cancel(token)
    assert not expired, "UI did not complete within the test deadline"


class FakeSampler:
    def __init__(self):
        self.calls = 0
        self.gate = threading.Event()
        self.gate.set()
        self.fail = False
        self.value = LiveSnapshot(demo_snapshot(), 25.0, 3.0,
            ("TEST:", SimpleNamespace(total=100 * 1024**3, free=60 * 1024**3)),
            20 * 1024**2, {}, "TEST SAMPLE", 1.0)

    def sample(self):
        self.calls += 1
        self.gate.wait(2)
        if self.fail:
            raise OSError("test failure")
        return self.value


def main():
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)
    fake = FakeSampler()
    app = None
    try:
        with patch("optimizer_jhk.live_metrics.WindowsCounters", side_effect=AssertionError("Real counters forbidden")):
            app = Application(root, sampler=fake, initial_read=False)
            root.update_idletasks()
            assert not app.auto.get()
            assert fake.calls == 0
            assert not hasattr(app, "lab")
            assert "optimizer_jhk.simulation" not in sys.modules
            assert all(value.get() == "—" for value in app.values.values())

            app.reflow(SimpleNamespace(width=900))
            assert app.columns == 2
            assert int(app.cards[1].grid_info()["column"]) == 1
            app.reflow(SimpleNamespace(width=500))
            assert app.columns == 1
            assert all(int(widget.grid_info()["column"]) == 0 for widget in app.cards)

            # A blocked reader must not block the Tk event loop or spawn another reader.
            fake.gate.clear()
            app.read_button.invoke()
            app.request()
            heartbeat = []
            root.after(25, lambda: heartbeat.append(True))
            root.after(70, fake.gate.set)
            pump_until(root, lambda: not app.worker.busy)
            assert heartbeat and fake.calls == 1
            assert app.values["cpu"].get() == "25.0 %"
            assert app.values["own"].get() == "20.0 MiB"
            assert app.read_button.instate(["!disabled"])
            assert app.refresh_token is None

            # An unavailable field must replace, not preserve, a previous number.
            partial = replace(fake.value, memory=None, disk=None, errors={"RAM": "test", "Disco": "test"})
            app.show(partial)
            assert app.values["ram"].get() == "No disponible"
            assert app.values["disk"].get() == "No disponible"
            assert app.values["cpu"].get() == "25.0 %"
            assert "lectura parcial" in app.status.get()
            app.show(replace(fake.value, cpu_percent=None, cpu_interval_seconds=None))
            assert app.values["cpu"].get() == "Esperando intervalo"

            app.auto.set(True)
            app.auto_changed()
            pump_until(root, lambda: not app.worker.busy)
            assert app.refresh_token is not None
            app.auto.set(False)
            app.auto_changed()
            assert app.refresh_token is None
            calls_before = fake.calls
            assert not app.worker.busy

            fake.fail = True
            app.auto.set(True)
            app.auto_changed()
            pump_until(root, lambda: not app.worker.busy)
            assert fake.calls == calls_before + 1
            assert not app.auto.get()
            assert app.refresh_token is None
            assert all(value.get() == "No disponible" for value in app.values.values())

            # Closing does not wait for an outstanding read.
            fake.fail = False
            fake.gate.clear()
            app.request()
            app.close()
            assert app.closed and app.worker.closed.is_set()
            assert app.poll_token is None and app.refresh_token is None
            fake.gate.set()
            app.worker.thread.join(2)
            assert not errors, errors
            print("UI smoke OK: real-only surface, responsive layout, async reads, no overlapping workers, partial errors, manual/auto, stop and close.")
    finally:
        fake.gate.set()
        if app is not None and not app.closed:
            app.close()
        elif app is None:
            root.destroy()


if __name__ == "__main__":
    main()
