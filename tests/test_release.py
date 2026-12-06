import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from optimizer_jhk import cleanup
from optimizer_jhk import startup_sources as sources


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[1] / "build"
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_categories_keep_unselected_files(self):
        tmp, logs, dumps = cleanup.CATEGORIES
        old = time.time() - 31 * 86400
        for name in ("a.tmp", "a.log", "a.dmp"):
            path = self.root / name
            path.write_bytes(b"1234")
            os.utime(path, (old, old))
        (self.root / "recent.log").write_bytes(b"keep")
        plan = {key: cleanup.scan(self.root, key) for key in (tmp, logs, dumps)}
        self.assertTrue(all(len(v) == 1 for v in plan.values()))
        with patch.object(cleanup,'locations',return_value={logs:self.root}):
            self.assertEqual(cleanup.clean(self.root, plan[logs], logs), (1, 4, 0, ''))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["a.dmp","a.tmp","recent.log"])

    def test_startup_folder_survives_reload_and_name_collision(self):
        active, saved = self.root/"Startup", self.root/"Saved"
        active.mkdir()
        file = active/"demo.lnk"
        file.write_bytes(b"original shortcut fixture")
        with patch.object(sources, "folders", return_value=(active, saved)):
            entry, = sources.folder_entries(False)
            sources.toggle(entry)
            self.assertFalse(file.exists())
            disabled, = sources.folder_entries(False)
            file.write_bytes(b"new shortcut")
            with self.assertRaises(FileExistsError):
                sources.toggle(disabled)
            self.assertEqual(file.read_bytes(), b"new shortcut")
            file.unlink()
            sources.toggle(disabled)
            self.assertEqual(file.read_bytes(), b"original shortcut fixture")

    def test_inaccessible_source_keeps_other_results(self):
        with patch.object(sources, "list_startup", return_value=[]), \
             patch.object(sources, "folder_entries", return_value=[]), \
             patch.object(sources, "tasks", side_effect=PermissionError("Acceso denegado")):
            entries, errors = sources.list_sources()
        self.assertEqual(entries, [])
        self.assertIn("Acceso denegado", errors[0])

    def test_protected_task_cannot_be_modified(self):
        entry = sources.StartupEntry("demo", "\\demo", True, "Tarea de inicio", "hash", False)
        with patch.object(sources, "tasks") as backend, self.assertRaises(ValueError):
            sources.toggle(entry)
        backend.assert_not_called()
