import unittest
from unittest.mock import patch

from optimizer_jhk import startup


class FakeKey:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.data = {startup.RUN: {"Ejemplo": ("ejemplo.exe", startup.winreg.REG_SZ)},
                     startup.BACKUP: {}}
        self.open = patch.object(startup, "_items", side_effect=lambda path: dict(self.data[path]))
        self.open.start()
        self.addCleanup(self.open.stop)
        self.patches = [
            patch.object(startup.winreg, "CreateKeyEx", side_effect=lambda *args: FakeKey(self.data[args[1]])),
            patch.object(startup.winreg, "OpenKey", side_effect=lambda *args: FakeKey(self.data[args[1]])),
            patch.object(startup.winreg, "SetValueEx", side_effect=lambda key, name, _, kind, value:
                         key.values.__setitem__(name, (value, kind))),
            patch.object(startup.winreg, "QueryValueEx", side_effect=lambda key, name: key.values[name]),
            patch.object(startup.winreg, "DeleteValue", side_effect=lambda key, name: key.values.pop(name)),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_disable_and_restore_preserves_original(self):
        startup.disable("Ejemplo", "ejemplo.exe")
        self.assertNotIn("Ejemplo", self.data[startup.RUN])
        self.assertFalse(startup.list_startup()[0].enabled)
        startup.restore("Ejemplo")
        self.assertEqual(self.data[startup.RUN]["Ejemplo"], ("ejemplo.exe", startup.winreg.REG_SZ))
        self.assertEqual(self.data[startup.BACKUP], {})

    def test_registry_value_with_backslash_round_trips(self):
        name = r"Vendor\App"
        value = self.data[startup.RUN].pop("Ejemplo")
        self.data[startup.RUN][name] = value
        startup.disable(name, value[0])
        self.assertFalse(startup.list_startup()[0].enabled)
        startup.restore(name)
        self.assertEqual(self.data[startup.RUN][name], value)

    def test_stale_plan_does_not_change_registry(self):
        with self.assertRaises(RuntimeError):
            startup.disable("Ejemplo", "old.exe")
        self.assertEqual(self.data[startup.BACKUP], {})

    def test_conflicting_backup_is_rejected(self):
        self.data[startup.BACKUP]["Ejemplo"] = ('{}', startup.winreg.REG_SZ)
        with self.assertRaises(RuntimeError):
            startup.disable("Ejemplo", "ejemplo.exe")

    def test_backup_denied_preserves_active_entry(self):
        with patch.object(startup.winreg, "SetValueEx", side_effect=PermissionError), self.assertRaises(PermissionError):
            startup.disable("Ejemplo", "ejemplo.exe")
        self.assertEqual(self.data[startup.RUN]["Ejemplo"][0], "ejemplo.exe")
        self.assertFalse(self.data[startup.BACKUP])

    def test_restore_preserves_entry_created_after_preview(self):
        startup.disable("Ejemplo", "ejemplo.exe")
        replacement = ("actualizado.exe", startup.winreg.REG_SZ)
        def open_after_update(*args):
            self.data[startup.RUN]["Ejemplo"] = replacement
            return FakeKey(self.data[startup.RUN])
        with patch.object(startup.winreg, "CreateKeyEx", side_effect=open_after_update):
            try:
                startup.restore("Ejemplo")
            except RuntimeError:
                pass
        self.assertEqual(self.data[startup.RUN]["Ejemplo"], replacement)

    def test_retry_after_interruption_finishes_restoration(self):
        startup.disable("Ejemplo", "ejemplo.exe")
        # Simulate termination after verifying Run and before removing its backup.
        with patch.object(startup.winreg, "DeleteValue", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            startup.restore("Ejemplo")
        startup.restore("Ejemplo")
        self.assertTrue(startup.list_startup()[0].enabled)
        self.assertFalse(self.data[startup.BACKUP])


if __name__ == "__main__":
    unittest.main()
