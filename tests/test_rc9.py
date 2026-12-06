import os
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch
from types import SimpleNamespace
from optimizer_jhk import extra_files as f, windows_options as w, session_tools as energy
from optimizer_jhk.appearance import level


class ExtraTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.cancel=Event()

    def test_lights(self):
        self.assertEqual([level(i)[0] for i in (None,4,10,25)],["Sin lectura","Muy bajo","Limitado","Disponible"])

    def test_cache_categories_and_changed_file(self):
        for kind,name in [(f.THUMBS,"thumbcache_256.db"),(f.BIN,"$Rdemo.txt"),(f.EDGE,"Default/Cache/Cache_Data/a"),(f.CHROME,"Profile 1/Cache/Cache_Data/b"),(f.UPDATE,"package/a")]:
            root=self.root/kind
            payload=root/name
            payload.parent.mkdir(parents=True)
            payload.write_bytes(b"old")
            os.utime(payload,(1_600_000_000,1_600_000_000))
            if kind==f.BIN:
                (root/"$Idemo.txt").write_bytes(b"info")
            with self.subTest(kind=kind),patch.object(f,"root_for",return_value=root),patch.object(f,"check_available"):
                rows=f.inventory(kind,self.cancel)
                self.assertEqual(len(rows),1)
                payload.write_bytes(b"changed payload")
                f.apply_cache(kind,rows,self.cancel)
                self.assertTrue(payload.exists())
                if kind==f.UPDATE:
                    os.utime(payload,(1_600_000_000,1_600_000_000))
                f.apply_cache(kind,f.inventory(kind,self.cancel),self.cancel)
                self.assertFalse(payload.exists())
                if kind==f.BIN:
                    self.assertFalse((root/"$Idemo.txt").exists())

    def test_browser_and_update_guards(self):
        with patch.object(f.psutil,"process_iter",return_value=[SimpleNamespace(info={"name":"msedge.exe"})]),self.assertRaises(ValueError):
            f.check_available(f.EDGE)
        with patch.object(f.ctypes.windll.shell32,"IsUserAnAdmin",return_value=0),self.assertRaises(PermissionError):
            f.check_available(f.UPDATE)
        with patch.object(f.ctypes.windll.shell32,"IsUserAnAdmin",return_value=1),patch.object(f.psutil,"win_service_get") as get,self.assertRaises(ValueError):
            get.return_value.status.return_value="running"
            f.check_available(f.UPDATE)

    def test_cache_outside_root_and_hard_link(self):
        inner=self.root/"profile"
        inner.mkdir()
        path=inner/"thumbcache_one.db"
        path.write_bytes(b"a")
        with patch.object(f,"root_for",return_value=inner):
            rows=f.inventory(f.THUMBS,self.cancel)
            os.link(path,self.root/"other")
            f.apply_cache(f.THUMBS,rows,self.cancel)
            self.assertTrue(path.exists())
            forged=[(self.root/"other",rows[0][1],None)]
            f.apply_cache(f.THUMBS,forged,self.cancel)
            self.assertTrue((self.root/"other").exists())

    def test_recycle_partner_changed(self):
        for name in ("$R1","$I1"):
            (self.root/name).write_bytes(b"old")
        with patch.object(f,"root_for",return_value=self.root):
            rows=f.inventory(f.BIN,self.cancel)
            (self.root/"$I1").write_bytes(b"changed")
            f.apply_cache(f.BIN,rows,self.cancel)
        self.assertTrue((self.root/"$R1").exists())

    def test_file_search_read_only(self):
        for name in ("a","b"):
            (self.root/name).write_bytes(b"same")
        (self.root/"c").write_bytes(b"else")
        self.assertIn(str(self.root/"c"),f.inspect_files(self.root,self.cancel,False))
        report=f.inspect_files(self.root,self.cancel,True)
        self.assertIn(str(self.root/"b"),report)
        self.assertNotIn(str(self.root/"c"),report)
        self.assertEqual(len(list(self.root.iterdir())),3)

    def test_energy_saver_restores(self):
        old="381b4222-f694-41f0-9685-ff5bb260df2e"
        active=[old]
        def api(cmd,*args):
            if cmd=="/list":return [old,energy.SAVE]
            if cmd=="/setactive":active[:]=args
            return active.copy()
        with patch.object(energy,"product_data",return_value=self.root),patch.object(energy,"power",api):
            energy.energy(saver=True)
            self.assertEqual(active,[energy.SAVE])
            energy.energy(True)
            self.assertEqual(active,[old])

    def test_effects_round_trip(self):
        data={"EnableTransparency":(1,w.winreg.REG_DWORD)}
        handle=Mock()
        from contextlib import nullcontext
        def query(k,n):
            if n not in data:raise FileNotFoundError
            return data[n]
        with patch.object(w,"product_data",return_value=self.root),patch.object(w.winreg,"OpenKey",side_effect=lambda *a:nullcontext(handle)),patch.object(w.winreg,"CreateKeyEx",side_effect=lambda *a:nullcontext(handle)),patch.object(w.winreg,"QueryValueEx",query),patch.object(w.winreg,"SetValueEx",side_effect=lambda k,n,z,t,v:data.update({n:(v,t)})),patch.object(w.winreg,"DeleteValue",side_effect=lambda k,n:data.pop(n)):
            w.effects()
            self.assertEqual(data["MinAnimate"][0],"0")
            w.effects(True)
            self.assertEqual(data,{"EnableTransparency":(1,w.winreg.REG_DWORD)})

    def test_disk_suggestion_only_hdd(self):
        for dtype in ("SSD","Unspecified","HDD"):
            with patch.object(w,"query_hardware",return_value={"rows":[dict(name="drive",type=dtype,health="Healthy")]}):
                self.assertEqual("fragmentación" in w.disks(),dtype=="HDD")

    def test_uninstall_uses_windows(self):
        with patch.object(w.os,"startfile") as start:
            w.uninstall_settings()
            start.assert_called_once_with("ms-settings:appsfeatures")

    def test_weekly_preview_and_cancel(self):
        import json
        for remove in (True,False):
            with patch.object(w.subprocess,"run",return_value=SimpleNamespace(returncode=0)) as api:
                w.weekly(remove)
                data=json.loads(api.call_args.kwargs["env"]["JHK_WEEKLY"])
                self.assertEqual(data["remove"],remove)
                self.assertIn("--weekly-review",data["args"])

    def test_installed_orders_by_reported_size(self):
        from contextlib import nullcontext
        items = {"Pequeña":4,"Grande":4096,"Sin dato":None}
        def query(app,key):
            if key=="DisplayName": return app,1
            if items[app] is None: raise FileNotFoundError
            return items[app],4
        with patch.object(w.winreg,"OpenKey",side_effect=lambda parent,path,*_:nullcontext(path)), patch.object(w.winreg,"QueryInfoKey",return_value=(3,0,0)), patch.object(w.winreg,"EnumKey",side_effect=lambda key,i:list(items)[i]), patch.object(w.winreg,"QueryValueEx",side_effect=query):
            result=w.installed()
            self.assertLess(result.index("Grande"),result.index("Pequeña"))
            self.assertLess(result.index("Pequeña"),result.index("Sin dato"))

    def test_smart_reports_driver_status(self):
        with patch.object(w,"query_hardware",return_value={"rows":[],"smart":[{"device":"fixture","predicted":True}]}):
            self.assertIn("fallo previsto",w.disks())

    def test_large_duplicate_group_caps_visible_paths(self):
        for i in range(25):
            (self.root/f"item-{i:02}").write_bytes(b"identical")
        report=f.inspect_files(self.root,self.cancel,True)
        self.assertIn("25 archivos",report)
        self.assertIn("5 rutas adicionales",report)
        self.assertEqual(report.count(str(self.root)),20)

    def test_cancelled_duplicate_lookup(self):
        self.cancel.set()
        self.assertIn("cancelada",f.inspect_files(self.root,self.cancel,True))
