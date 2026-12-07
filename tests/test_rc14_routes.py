import unittest
from unittest.mock import Mock
from optimizer_jhk.navigation import SECTIONS
from optimizer_jhk.premium_ui import Premium


class RouteTests(unittest.TestCase):
    def test_routes_are_distinct(self):
        required = {"Rendimiento", "Procesos", "Modo juego", "Sesión y energía", "Equipo y discos", "Herramientas"}
        self.assertTrue(required.issubset(SECTIONS))
        self.assertEqual(len(SECTIONS), len(set(SECTIONS)))

    def test_inactive_monitor_does_not_start_on_home(self):
        premium = Premium.__new__(Premium)
        premium.tabs = Mock()
        premium.tabs.select.return_value = "home"
        premium.enabled = {"live", "processes"}
        premium.ready = False
        premium.wake = Mock()
        premium.changed()
        premium.wake.assert_not_called()
        self.assertFalse(hasattr(premium, "monitor_job"))
