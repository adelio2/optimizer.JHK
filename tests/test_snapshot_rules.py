import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from optimizer_jhk import snapshots
from optimizer_jhk.snapshot_rules import GIB, compare, diagnose


class RulesTests(unittest.TestCase):
    def check(self,positive,negative):
        self.assertEqual(len(diagnose(positive)),1)
        self.assertEqual(diagnose(negative),[])

    def test_memory_requires_both(self):
        self.check(dict(total=100,available=9,pages=50),dict(total=100,available=9,pages=49))

    def test_drive(self):
        self.check(dict(media="HDD"),dict(media="SSD"))

    def test_space(self):
        self.check(dict(free=14.9),dict(free=15))

    def test_thermal_sustained(self):
        samples=[dict(seconds=i,temp=95,clock=1400) for i in (2,10,18)]
        positive=dict(base=2400,cpu=70,samples=samples)
        self.check(positive,dict(positive,cpu=5))
        self.assertFalse(diagnose(dict(positive,samples=samples[:2])))

    def test_boot_only_apps(self):
        self.check(dict(events=[dict(id=101,delay_ms=5000)]),dict(events=[dict(id=103,delay_ms=9000)]))

    def test_browser(self):
        self.check(dict(browsers=30,total=100),dict(browsers=29,total=100))

    def test_hibernation(self):
        self.check(dict(hiber=GIB),dict(hiber=0))

    def test_restart(self):
        self.check(dict(restart=True),dict(restart=False))

    def test_compare(self):
        a=dict(total=100,date="1",uptime=300,cpu=2,pages=0,free=20)
        b=dict(a,date="2",free=15,pages=1)
        warnings,rows=compare(a,b)
        self.assertFalse(warnings)
        values={row[0]:row[2:] for row in rows}
        self.assertEqual(values["Espacio libre"],(20,15,-5,-25))
        self.assertIsNone(values["Paginación"][-1])
        self.assertEqual(values["Temperatura CPU"],(None,)*4)
        for key,value in (("total",99),("uptime",299),("cpu",25),("cpu",None)):
            self.assertTrue(compare(a,dict(b,**{key:value}))[0])

    def test_incomplete_samples_never_diagnose_heat(self):
        s=dict(base=2000,cpu=80,samples=[dict(seconds=i,temp=99) for i in (1,12,26)])
        self.assertEqual(diagnose(s),[])

    def test_different_frequency_sources(self):
        a=dict(total=8,uptime=400,cpu=0,date="1",clock_source="sensor")
        warnings,_=compare(a,dict(a,date="2",clock_source="Windows"))
        self.assertTrue(any("frecuencia" in text for text in warnings))

    def test_unavailable_and_persistence(self):
        with TemporaryDirectory() as folder, patch.object(snapshots,"directory",return_value=Path(folder)):
            with patch.object(snapshots,"system_dir",return_value=Path(folder)), \
                    patch.object(snapshots,"optional",return_value=None), patch.object(snapshots.time,"sleep"):
                data=snapshots.capture("Antes")
            for key in ("cpu","available","top","pagefile","pages","free","boot","events","restart","temperature"):
                self.assertIsNone(data[key],key)
            snapshots.save(data)
            self.assertEqual(snapshots.latest("Antes"),data)
            self.assertFalse(snapshots.latest("Después"))
