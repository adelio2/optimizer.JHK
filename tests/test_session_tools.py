import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from optimizer_jhk import session_tools as tools
from optimizer_jhk.premium_services import ProcessManagerService as Manager


class SessionTests(unittest.TestCase):
    def test_energy_round_trip_and_external_change(self):
        old = "381b4222-f694-41f0-9685-ff5bb260df2e"
        current = [old]
        def power(cmd, *args):
            if cmd == "/list":
                return [old, tools.HIGH]
            if cmd == "/setactive":
                current[:] = args
            return current.copy()
        with tempfile.TemporaryDirectory() as folder, patch.object(tools,"product_data",return_value=Path(folder)), patch.object(tools,"power",power):
            tools.energy()
            self.assertEqual(current,[tools.HIGH])
            current[:] = ["unexpected"]
            with self.assertRaises(ValueError):
                tools.energy(True)
            current[:] = [tools.HIGH]
            tools.energy(True)
            self.assertEqual(current,[old])
            self.assertFalse(list(Path(folder).iterdir()))

    def test_priority_round_trip_and_special_priority(self):
        import psutil
        proc = Mock()
        value = [psutil.NORMAL_PRIORITY_CLASS]
        def nice(*args):
            if args:
                value[:] = args
            return value[0]
        proc.nice.side_effect = nice
        with patch.object(Manager,"checked_process",return_value=(proc,None)):
            Manager.priority((10,1), False)
            self.assertEqual(value,[psutil.BELOW_NORMAL_PRIORITY_CLASS])
            Manager.priority((10,1), True)
            self.assertEqual(value,[psutil.NORMAL_PRIORITY_CLASS])
            value[:] = [psutil.HIGH_PRIORITY_CLASS]
            with self.assertRaises(ValueError):
                Manager.priority((10,1), False)

    def test_partial_group_reports_each_result(self):
        with patch.object(Manager,"act",side_effect=[OSError("ocupado"),"OK"]):
            result = Manager.close_group([((11,1),"Uno"),((12,2),"Dos")])
            self.assertIn("ocupado",result)
            self.assertIn("Dos (12): detenido",result)
            self.assertIn("RAM disponible",result)

    def test_bits_validates_id_before_call(self):
        with patch.object(tools,"query_hardware") as query:
            with self.assertRaises(ValueError):
                tools.transfers("identificador inválido")
            query.assert_not_called()
