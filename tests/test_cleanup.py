import os
import tempfile
import time
import unittest
from pathlib import Path

from optimizer_jhk.cleanup import clean, scan


class TempCleanupTests(unittest.TestCase):
    def test_only_approved_unchanged_unused_files_are_removed(self):
        scratch = Path(__file__).resolve().parents[1] / "build"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as location:
            folder = Path(location)
            old = time.time() - 8 * 86400
            for name in ("eligible.tmp", "changed.tmp", "busy.tmp", "recent.tmp", "keep.txt"):
                path = folder / name
                path.write_bytes(b"123")
                if name != "recent.tmp":
                    os.utime(path, (old, old))
            nested = folder / "folder.tmp"
            nested.mkdir()
            plan = scan(folder)
            self.assertEqual({item.name for item in plan}, {"eligible.tmp", "changed.tmp", "busy.tmp"})
            (folder / "changed.tmp").write_bytes(b"changed")
            later = folder / "later.tmp"
            later.write_bytes(b"456")
            os.utime(later, (old, old))
            from unittest.mock import patch
            with self.assertRaises(PermissionError):
                clean(folder,plan)
            with patch("optimizer_jhk.cleanup.locations",return_value={"Temporales (.tmp, 7 días)":folder}), (folder / "busy.tmp").open("rb"):
                count,size,skipped,reasons = clean(folder, plan)
                self.assertEqual((count,size,skipped),(1,3,2))
                self.assertIn("En uso",reasons)
            self.assertEqual({p.name for p in folder.iterdir()}, {
                "changed.tmp", "busy.tmp", "recent.tmp", "keep.txt", "folder.tmp", "later.tmp"})
