import unittest
from unittest.mock import Mock, patch

from optimizer_jhk.guided import Window, Windows


class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.api=Windows.__new__(Windows)
        self.window=Window(42,(100,345),"editor.exe","Prueba",1024)
        self.api.identity=Mock(return_value=100)
        self.api.visible=Mock(return_value=True)
        self.api.post=Mock(return_value=True)

    @patch("optimizer_jhk.guided.ProcessManagerService.checked_process",side_effect=ValueError("Identidad"))
    def test_changed_process(self,check):
        with self.assertRaises(ValueError):
            self.api.close(self.window)
        self.api.post.assert_not_called()

    @patch("optimizer_jhk.guided.ProcessManagerService.checked_process")
    def test_reassigned_window(self,check):
        self.api.identity.return_value=101
        with self.assertRaises(ValueError):
            self.api.close(self.window)
        self.api.post.assert_not_called()

    @patch("optimizer_jhk.guided.time.sleep")
    @patch("optimizer_jhk.guided.ProcessManagerService.checked_process")
    def test_app_can_decline_close(self,check,sleep):
        self.assertIn("sigue abierta",self.api.close(self.window))
        self.api.post.assert_called_once_with(42,0x0010,0,0)

