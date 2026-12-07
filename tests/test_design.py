"""Automated tests for Fluent design tokens, typography, spacing, and WCAG contrast."""
import unittest
from unittest.mock import patch

from optimizer_jhk import appearance, design


class DesignSystemTests(unittest.TestCase):
    def test_spacing_uses_4px_scale(self):
        for key, value in design.SPACE.items():
            self.assertEqual(value % 4, 0, f"SPACE[{key!r}]={value} is not a multiple of 4")

    def test_minimum_font_size_is_11pt(self):
        self.assertGreaterEqual(design.FONT_MIN_PT, 11)
        for key, value in design.FONT_SIZES.items():
            self.assertGreaterEqual(value, 11, f"FONT_SIZES[{key!r}]={value} < 11")
        spec = design.font_spec(size=8)
        self.assertEqual(spec[1], 11)

    def test_font_family_prefers_segoe_ui_variable_and_falls_back(self):
        design.clear_font_cache()
        fake_root = object()
        with patch("optimizer_jhk.design.tkfont.families", return_value=("Arial", "Segoe UI Variable Text", "Segoe UI")):
            self.assertEqual(design.resolve_font_family(fake_root), "Segoe UI Variable Text")
        design.clear_font_cache()
        with patch("optimizer_jhk.design.tkfont.families", return_value=("Arial", "Segoe UI")):
            self.assertEqual(design.resolve_font_family(fake_root), "Segoe UI")
        design.clear_font_cache()

    def test_wcag_contrast_all_themes_and_presets(self):
        for mode in ("dark", "light"):
            for accent in ("teal", "blue", "indigo", "#2563eb"):
                t = design.get_tokens(mode, accent)
                text_pairs = [
                    ("text/bg", t["text"], t["bg"]),
                    ("text/side", t["text"], t["side"]),
                    ("text/card", t["text"], t["card"]),
                    ("muted/bg", t["muted"], t["bg"]),
                    ("muted/card", t["muted"], t["card"]),
                    ("accent/card", t["accent"], t["card"]),
                    ("accent_fg/accent", t["accent_fg"], t["accent"]),
                    ("danger_fg/danger", t["danger_fg"], t["danger"]),
                    ("status_ok/card", t["status_ok"], t["card"]),
                    ("status_warn/card", t["status_warn"], t["card"]),
                    ("status_error/card", t["status_error"], t["card"]),
                    ("status_info/card", t["status_info"], t["card"]),
                    ("badge_safe", t["badge_safe_fg"], t["badge_safe_bg"]),
                    ("badge_caution", t["badge_caution_fg"], t["badge_caution_bg"]),
                    ("badge_expert", t["badge_expert_fg"], t["badge_expert_bg"]),
                    ("selection", t["selection_fg"], t["selection_bg"]),
                ]
                for name, fg, bg in text_pairs:
                    ratio = design.contrast_ratio(fg, bg)
                    self.assertGreaterEqual(ratio, 4.5, f"{mode}/{accent} {name}: {ratio:.2f} < 4.5")

                control_pairs = [
                    ("border/card", t["border"], t["card"]),
                    ("border/bg", t["border"], t["bg"]),
                    ("focus/card", t["focus_ring"], t["card"]),
                ]
                for name, fg, bg in control_pairs:
                    ratio = design.contrast_ratio(fg, bg)
                    self.assertGreaterEqual(ratio, 3.0, f"{mode}/{accent} {name}: {ratio:.2f} < 3.0")

    def test_level_badge_has_distinct_non_color_icons(self):
        badges = [appearance.level_badge(v) for v in (None, 4, 10, 25)]
        icons = [b[0] for b in badges]
        labels = [b[1] for b in badges]
        self.assertEqual(len(set(icons)), 4)
        self.assertEqual(labels, ["Sin lectura", "Muy bajo", "Limitado", "Disponible"])

    def test_scroll_page_max_width_is_1100(self):
        from optimizer_jhk import widgets
        self.assertEqual(widgets.ScrollPage.MAX_WIDTH, 1100)

    def test_network_status_formats_adapters(self):
        import socket
        from types import SimpleNamespace
        from optimizer_jhk import windows_options
        fake_stats = {"Wi-Fi": SimpleNamespace(isup=True, speed=866, mtu=1500)}
        fake_addrs = {"Wi-Fi": [SimpleNamespace(family=socket.AF_INET, address="192.168.1.50")]}
        with patch("psutil.net_if_stats", return_value=fake_stats), \
             patch("psutil.net_if_addrs", return_value=fake_addrs):
            text = windows_options.network_status()
        self.assertIn("Wi-Fi", text)
        self.assertIn("Activo", text)
        self.assertIn("866 Mbps", text)
        self.assertIn("192.168.1.50", text)


if __name__ == "__main__":
    unittest.main()
