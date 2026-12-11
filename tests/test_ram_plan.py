import unittest
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch

from optimizer_jhk.ram_plan import browser_usage, journal, ranked, policy
from optimizer_jhk.startup import StartupEntry


class RamPlanTests(unittest.TestCase):
    def test_event_path_unique_only(self):
        app=StartupEntry("A",r'"C:\Tools\a.exe" --start',True)
        other=StartupEntry("B",r'C:\Tools\b.exe',True)
        event=dict(id=101,path=r'C:\Tools\a.exe',delay_ms=4100)
        self.assertEqual(ranked([other,app],[event]),[(app,4100),(other,None)])
        self.assertTrue(all(ms is None for _,ms in ranked([app,app],[event])))
        self.assertEqual(ranked([app],[dict(event,id=103)]),[(app,None)])

    def test_browser_verified_path(self):
        rss=SimpleNamespace(rss=40)
        paths=[r'C:\Apps\BraveSoftware\Brave-Browser\Application\brave.exe',r'C:\Temp\brave.exe',None]
        procs=[SimpleNamespace(info=dict(name="brave.exe",exe=p,memory_info=rss)) for p in paths]
        with patch.dict("os.environ",{"ProgramFiles":r'C:\Apps'}),patch("psutil.process_iter",return_value=procs):
            result=browser_usage(100)
        self.assertEqual(result["Brave"],dict(count=1,rss=40,pct=40))
        self.assertEqual(len(result),5)

    def test_plan_retained_by_date(self):
        with TemporaryDirectory() as d,patch("optimizer_jhk.ram_plan.directory",return_value=Path(d)):
            self.assertEqual(journal("2026-12-01"),[])
            journal("2026-12-01","Cambio confirmado")
            self.assertEqual(journal("2026-12-01"),["Cambio confirmado"])
            self.assertEqual(journal("2026-12-02"),[])

    def test_missing_policy(self):
        with patch("winreg.OpenKey",side_effect=FileNotFoundError):
            self.assertIsNone(policy("test","test"))

    def test_policy_value_and_access(self):
        with patch("winreg.OpenKey"),patch("winreg.QueryValueEx",return_value=(2,4)):
            self.assertEqual(policy("test","test"),2)
        with patch("winreg.OpenKey",side_effect=PermissionError):
            self.assertEqual(policy("test","test"),"sin acceso")

