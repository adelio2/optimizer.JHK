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
from fixtures import demo_snapshot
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
            assert app.extra is None and not hasattr(app.premium,"table")
            app.workspace.tabs.select(9)
            root.update()
            assert all(value.get() == "—" for value in app.values.values())

            app.reflow(SimpleNamespace(width=900))
            assert app.columns == 2
            assert int(app.cards[1].grid_info()["column"]) == 1
            app.reflow(SimpleNamespace(width=500))
            assert app.columns == 1
            assert all(int(widget.grid_info()["column"]) == 0 for widget in app.cards)

            from tkinter import ttk
            from tkinter.font import Font

            def controls(parent):
                for widget in parent.winfo_children():
                    yield widget
                    yield from controls(widget)

            tabs = app.workspace.tabs
            original_scale = root.tk.call("tk", "scaling")
            root.deiconify()
            for scale, width in ((1.333, 520), (1.667, 640), (2.0, 640), (1.333, 1050)):
                root.tk.call("tk", "scaling", scale)
                root.geometry(f"{width}x600")
                tabs.select(3)
                root.update()
                assert app.workspace.compact == (width < 850 or root.winfo_height() < 640)
                assert not any(isinstance(w, tk.Toplevel) for w in root.winfo_children())
                page = root.nametowidget(tabs.select())
                links = [w for w in controls(page) if isinstance(w, ttk.Button) and w.winfo_ismapped()]
                assert [link["text"] for link in links] == ["Consultar"]
                for link in links:
                    font = Font(root, font=ttk.Style(root).lookup("TButton", "font"))
                    assert link.winfo_width() >= font.measure(link["text"]) + 10, link["text"]
            from optimizer_jhk.cleanup import Candidate
            previews = [Candidate("cache.tmp", (1, 1, 100, 0))]
            with patch("optimizer_jhk.action_help.confirm",return_value=True), patch("optimizer_jhk.maintenance.locations", return_value={"Temporales (.tmp, 7 días)": Path("build")}), \
                 patch("optimizer_jhk.maintenance.scan", return_value=previews), \
                 patch("optimizer_jhk.maintenance.clean", return_value=(1,100,0,'')) as clean:
                buttons = [w for w in controls(page) if isinstance(w, ttk.Button)]
                confirm = next(w for w in buttons if w["text"] == "Confirmar")
                discard = next(w for w in buttons if w["text"] == "Cancelar")
                links[0].invoke()
                pump_until(root, confirm.winfo_ismapped)
                clean.assert_not_called()
                discard.invoke()
                root.update()
                clean.assert_not_called()
                links[0].invoke()
                pump_until(root, confirm.winfo_ismapped)
                confirm.invoke()
                pump_until(root, lambda: links[0].instate(["!disabled"]))
                clean.assert_called_once_with(Path("build"), previews, "Temporales (.tmp, 7 días)")
            home = app.home
            assert home.optimize.cget("state") == "disabled" and ".dmp" in home.scope.get()
            tabs.select(0)
            root.update()
            group = "Temporales (.tmp, 7 días)"
            inventory = ({group:(Path("build"),previews)}, [], [])
            with patch("optimizer_jhk.action_help.confirm",return_value=True), patch("optimizer_jhk.home_review.inspect_pc", return_value=inventory), \
                 patch("optimizer_jhk.home_review.cleanup.clean",return_value=(1,100,0,'')) as remove:
                home.primary.invoke()
                pump_until(root, lambda: home.job is None)
                assert "100 B" in home.scope.get() and home.optimize.cget("state") == "normal"
                assert "100 B" in home.title["text"]
                home.primary.invoke()
                assert home.primary["text"] == "Eliminar 1 archivo"
                home.secondary.invoke()
                remove.assert_not_called()
                home.primary.invoke()
                home.primary.invoke()
                pump_until(root,lambda:home.job is None)
                remove.assert_called_once_with(Path("build"),previews,group)
                assert "100 B" in home.title["text"] and "0 omitidos" in home.note["text"]
                home.primary.invoke()
                assert "omitidos 0" in home.details.winfo_children()[0]["text"]
            home.reviewed(({},[],["Inicio: acceso denegado"]))
            assert "parcial" in home.title["text"] and "acceso denegado" in home.note["text"]
            root.tk.call("tk", "scaling", original_scale)
            with patch("optimizer_jhk.premium_services.ProcessManagerService.sample", return_value=[]):
                tabs.select(0)
                root.update()
                app.process_link.invoke()
                root.update()
                assert tabs.index("current") == 1 and hasattr(app.premium, "table")
                panel = app.premium.processes
                def selected_panels():
                    return [w for w in controls(panel.body) if isinstance(w,tk.Label) and w.cget("text")=="Proceso seleccionado"]
                selected, = selected_panels()
                for direction in (1,-1,1,-1):
                    panel.canvas.yview_scroll(direction,"pages")
                    root.update()
                    assert selected_panels()==[selected]
                assert not any(isinstance(w,ttk.Button) and "perfil" in w.cget("text").lower() for w in controls(panel.body))
                tabs.select(8)
                root.update()
                session_buttons = {w.cget("text"):w for w in controls(app.premium.session_page.body) if isinstance(w,ttk.Button)}
                for title in ("Alto rendimiento","Restaurar","Paginación","Pausar","Cambiar hora","Consultar tareas"):
                    assert session_buttons[title].winfo_ismapped(),title
                with patch("optimizer_jhk.startup_sources.tasks",return_value={"rows":[],"partial":False}):
                    session_buttons["Consultar tareas"].invoke()
                    pump_until(root,lambda:app.premium.action is None)
                    assert "0 tareas compatibles" in app.premium.session_result.get()
                    assert tabs.index("current")==8 and app.premium.delay_apply.instate(["disabled"])
                tabs.select(1)
                root.update()
                live = app.premium
                live.process_result([dict(key=(8,1), name="Editor", ram=200*2**20, cpu=4.0, exe="", status="running"),
                                     dict(key=(9,2), name="Notas", ram=30*2**20, cpu=6.0, exe="", status="running")])
                assert live.leaders["ram"][1].get() == "Editor" and live.leaders["cpu"][1].get() == "Notas"
                editor, notes = live.table.get_children()
                live.table.selection_set(editor)
                live.add_to_group()
                assert live.group == {(8, 1):"Editor"}
                with patch("optimizer_jhk.action_help.confirm",return_value=False):
                    live.run_group()
                    assert live.action is None and len(live.group) == 1
                live.clear_group()
                assert live.group_run.instate(["disabled"])
                with patch.object(live.table, "item", side_effect=AssertionError("Reescritura al ordenar")):
                    live.sort_by("ram")
                    assert live.table.get_children() == (notes, editor)
                    live.sort_by("ram")
                    assert live.table.get_children() == (editor, notes)
                    live.sort_by("cpu")
                    assert live.table.get_children() == (notes, editor)
                    assert live.table.selection() == (editor,)
                live.high_only.set(True)
                live.render()
                assert len(live.table.get_children()) == 1
                live.query.set("inexistente")
                assert not live.table.get_children() and live.proc_buttons[0].instate(["disabled"])
                buttons = [w["text"] for w in controls(app.page.body) if isinstance(w, ttk.Button)]
                assert (6, "Rendimiento") in app.workspace.primary_routes and "Ver detalles" not in buttons
                from tempfile import TemporaryDirectory
                from optimizer_jhk import startup_sources
                from optimizer_jhk.startup import StartupEntry
                locked = StartupEntry("Tarea protegida", "demo", True, "Tarea de inicio", editable=False)
                scratch = Path(__file__).resolve().parents[1] / "build"
                scratch.mkdir(exist_ok=True)
                with TemporaryDirectory(dir=scratch) as folder:
                    active, saved = Path(folder)/"Inicio", Path(folder)/"Desactivado"
                    active.mkdir()
                    program = active/"Aplicación de prueba.lnk"
                    program.write_bytes(b"local test")
                    def read_test_sources():
                        return startup_sources.folder_entries(False) + [locked], []
                    with patch.object(startup_sources, "folders", return_value=(active, saved)), \
                         patch("optimizer_jhk.ui.list_sources", side_effect=read_test_sources), \
                         patch("optimizer_jhk.premium_services.record"), \
                         patch("optimizer_jhk.action_help.confirm", return_value=True):
                        tabs.select(2)
                        root.update()
                        pump_until(root, lambda: app.startup_loaded and app.startup_job is None)
                        tree = app.startup_box
                        assert len(tree.get_children()) == 1
                        tree.selection_set("0")
                        root.update()
                        assert tree.set("0","state") == "Activado" and app.disable_button.instate(["!disabled"])
                        app.disable_button.invoke()
                        pump_until(root, lambda: app.startup_job is None)
                        root.update()
                        assert not program.exists() and (saved/program.name).is_file()
                        assert tree.set("0","state") == "Desactivado" and app.restore_button.instate(["!disabled"])
                        app.restore_button.invoke()
                        pump_until(root, lambda: app.startup_job is None)
                        assert program.read_bytes() == b"local test" and tree.set("0","state") == "Activado"
                        app.show_protected.set(True)
                        app.filter_startup()
                        tree.selection_set("1")
                        root.update()
                        assert app.disable_button.instate(["disabled"]) and "Solo lectura" in app.startup_list.get()
                tabs.select(0)
                root.update()

            pump_until(root,lambda:app.premium.timer is None)
            assert not app.premium.proc_job.busy
            from optimizer_jhk.intelligence import Analysis, Check
            def delayed(cancel, progress):
                progress("Probando cancelación")
                cancel.wait(1)
                return Analysis((), (), "Hora de prueba")
            with patch("optimizer_jhk.health_view.Analyzer.collect", side_effect=delayed):
                tabs.select(4)
                root.update()
                app.health.start()
                assert app.health.worker.busy
                app.health.stop.invoke()
                pump_until(root, lambda: not app.health.worker.busy)
                assert "cancelado" in app.health.status.get()
            with patch("optimizer_jhk.health_view.Analyzer.collect", return_value=Analysis((Check("Inicio (Run)", 10, 10, "Un comando válido"),), (), "Prueba")):
                app.health.start()
                pump_until(root, lambda: not app.health.worker.busy)
                assert app.health.result.timestamp == "Prueba"
                assert "1 de 1" in app.health.score["text"]
                app.health.tool.invoke()
                assert app.health.book.index("current") == 1
                app.health.check_action.invoke()
                root.update()
                assert tabs.index("current") == 2
            with patch("optimizer_jhk.report.collect_report", return_value=("Prueba", [("Sistema", [("CPU", "Muestra")])])):
                tabs.select(5)
                root.update()
                pump_until(root, lambda: not app.report.worker.busy)
                assert "CPU · Muestra" in app.report.text
                with patch.object(app.report.parent, "clipboard_clear"), patch.object(app.report.parent, "clipboard_append") as copy:
                    app.report.copy_button.invoke()
                    copy.assert_called_once_with(app.report.text)
            assert not any(isinstance(w, tk.Toplevel) for w in root.winfo_children())
            for idx in range(7):
                root.event_generate(f"<Control-Key-{idx + 1}>")
                root.update()
                expected_tab = idx
                assert tabs.index("current") == expected_tab, f"Shortcut Ctrl+{idx + 1} failed"
            tabs.select(0)
            root.update()

            tabs.select(9)
            root.update()
            # A blocked reader must not block the Tk event loop or spawn another reader.
            fake.gate.clear()
            app.read_button.invoke()
            app.request()
            heartbeat = []
            root.after(25, lambda: heartbeat.append(True))
            root.after(70, fake.gate.set)
            pump_until(root, lambda: not app.worker.busy)
            assert heartbeat and fake.calls == 1
            assert set(app.values) == {"ram", "disk"}
            assert app.values["disk"].get() == "60.0 GiB"
            assert app.read_button.instate(["!disabled"])
            assert app.refresh_token is None

            # An unavailable field must replace, not preserve, a previous number.
            partial = replace(fake.value, memory=None, disk=None, errors={"RAM": "test", "Disco": "test"})
            app.show(partial)
            assert app.values["ram"].get() == "No disponible"
            assert app.values["disk"].get() == "No disponible"
            assert "lectura parcial" in app.status.get()
            app.show(replace(fake.value, cpu_percent=None, cpu_interval_seconds=None))
            assert app.values["ram"].get() != "No disponible"
            assert app.home.lamps["RAM"].cget("text").startswith(("✓", "▲", "✕", "○"))
            tabs.select(10)
            root.update()
            assert "Selecciona una herramienta" in app.extra.output.get("1.0", "end")

            tabs.select(9)
            root.update()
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


def verify_all_screens_in_theme(light):
    import importlib
    from optimizer_jhk import appearance, design, widgets, navigation, home_review, maintenance, health_view, action_help, premium_ui, extra_ui, report, ui as ui_mod
    with patch.object(appearance, "LIGHT", light), \
         patch.object(appearance, "TOKENS", design.get_tokens("light" if light else "dark", appearance.ACCENT_NAME)):
        for mod in (widgets, navigation, action_help, home_review, maintenance, health_view, extra_ui, report, premium_ui, ui_mod):
            importlib.reload(mod)
        root = tk.Tk()
        root.withdraw()
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        fake = FakeSampler()
        app = None
        try:
            from optimizer_jhk.intelligence import Analysis
            with patch("optimizer_jhk.live_metrics.WindowsCounters", side_effect=AssertionError("Real counters forbidden")), \
                 patch("optimizer_jhk.health_view.Analyzer.collect", return_value=Analysis((), (), "Prueba")), \
                 patch("optimizer_jhk.report.collect_report", return_value=("Prueba", [])), \
                 patch("optimizer_jhk.ui.list_sources", return_value=([], [])), \
                 patch("optimizer_jhk.premium_services.ProcessManagerService.sample", return_value=[]):
                app = ui_mod.Application(root, sampler=fake, initial_read=False)
                root.deiconify()
                for geom in ("900x600", "1920x1080"):
                    root.geometry(geom)
                    root.update()
                    for idx in range(len(app.workspace.tabs.tabs())):
                        app.workspace.tabs.select(idx)
                        root.update()
                    assert app.workspace.tabs.tab("current","text") == "Plan"
                    app.workspace.tabs.select(11)
                    root.update()
                    assert app.workspace.tabs.tab("current","text") == "Comparar"
                    assert app.comparison.table.winfo_ismapped()
                    assert app.page.body.winfo_width() <= widgets.ScrollPage.MAX_WIDTH + 2
                    app.workspace.tabs.select(6)
                    root.update()
                if not light:
                    app = app.reload_appearance()
                    root.update()
                    assert app.workspace.tabs.index("current") == 6
                assert not errors, errors
        finally:
            if app is not None and not app.closed:
                app.close()
            elif app is None:
                root.destroy()


if __name__ == "__main__":
    main()
    verify_all_screens_in_theme(False)
    verify_all_screens_in_theme(True)
    print("UI smoke themes OK: all 13 screens verified in dark and light themes.")
