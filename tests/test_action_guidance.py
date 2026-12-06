import unittest
from optimizer_jhk import action_help as help
from optimizer_jhk.extra_ui import ACTIONS, LARGE, DUP
from optimizer_jhk.extra_files import CACHES
from optimizer_jhk.maintenance import GROUPS


class GuidanceTests(unittest.TestCase):
    def test_all_tools_have_three_explanations_and_a_level(self):
        keys = set(ACTIONS) | set(CACHES) | {LARGE, DUP}
        for group in GROUPS.values():
            keys.update(group)
        for key in keys:
            with self.subTest(key=key):
                self.assertIn(help.risk(key), help.COLORS)
                self.assertEqual(len(help.GUIDE[key]), 3)
                self.assertTrue(all(help.GUIDE[key]))

    def test_preview_and_execution_have_separate_levels(self):
        self.assertEqual(help.risk("Vista previa"), "Seguro")
        self.assertEqual(help.risk("Limpiar temporales antiguos"), "Precaución")
        self.assertEqual(help.risk("Caché de Windows Update"), "Solo expertos")
        with self.assertRaises(KeyError):
            help.risk("desconocida")
