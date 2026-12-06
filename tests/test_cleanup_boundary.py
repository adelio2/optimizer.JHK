import os
import tempfile
import time
import unittest
import _winapi
from pathlib import Path
from unittest.mock import patch
from optimizer_jhk import cleanup


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[1]/"build"
        scratch.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base/"Temp"
        self.root.mkdir()
        self.file = self.root/"old.tmp"
        self.file.write_bytes(b"test")
        old = time.time()-10*86400
        os.utime(self.file,(old,old))
        self.plan = cleanup.scan(self.root)
        guard = patch.object(cleanup,"locations",return_value={cleanup.DEFAULT:self.root})
        guard.start()
        self.addCleanup(guard.stop)

    def test_new_hard_link_rejected(self):
        os.link(self.file,self.base/"keep")
        self.assertEqual(cleanup.clean(self.root,self.plan)[:3],(0,0,1))
        self.assertTrue(self.file.exists())

    def test_root_replaced_with_junction(self):
        original = self.base/"original"
        self.root.rename(original)
        _winapi.CreateJunction(str(original),str(self.root))
        try:
            with self.assertRaises(PermissionError):
                cleanup.clean(self.root,self.plan)
            self.assertTrue((original/self.file.name).exists())
        finally:
            self.root.rmdir()

    def test_denied_is_reported(self):
        exc = PermissionError("denegado")
        exc.winerror = 5
        with patch.object(cleanup,"_delete_candidate",side_effect=exc):
            self.assertIn("Acceso denegado",cleanup.clean(self.root,self.plan)[3])
        self.assertTrue(self.file.exists())
