"""Centralized Fluent-inspired design system tokens and WCAG contrast helpers."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

FONT_MIN_PT = 11
FONT_FALLBACK = "Segoe UI"
FONT_VARIABLE_CANDIDATES = ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI")
FONT_MONO_CANDIDATES = ("Cascadia Mono", "Consolas", "Segoe UI")

SPACE = {
    "none": 0,
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 20,
    "2xl": 24,
    "3xl": 32,
}

RADIUS = {
    "none": 0,
    "sm": 4,
    "md": 8,
    "lg": 12,
    "pill": 999,
}

FONT_SIZES = {
    "caption": 11,
    "body": 11,
    "subtitle": 14,
    "title": 18,
    "display": 22,
    "metric": 24,
}

ACCENT_PRESETS = {
    "teal": {
        "dark": {
            "accent": "#5eead4",
            "accent_hover": "#7ef2df",
            "accent_pressed": "#3dd9c1",
            "accent_fg": "#0b1917",
            "accent_subtle": "#16332f",
        },
        "light": {
            "accent": "#0f6b58",
            "accent_hover": "#0d5c4c",
            "accent_pressed": "#0a4a3d",
            "accent_fg": "#ffffff",
            "accent_subtle": "#d9f0ea",
        },
    },
    "blue": {
        "dark": {
            "accent": "#60cdff",
            "accent_hover": "#7ad6ff",
            "accent_pressed": "#47b8eb",
            "accent_fg": "#081926",
            "accent_subtle": "#153247",
        },
        "light": {
            "accent": "#005fb8",
            "accent_hover": "#00529e",
            "accent_pressed": "#004585",
            "accent_fg": "#ffffff",
            "accent_subtle": "#dcebfa",
        },
    },
    "indigo": {
        "dark": {
            "accent": "#a5b4fc",
            "accent_hover": "#b9c5fd",
            "accent_pressed": "#8c9ef8",
            "accent_fg": "#0e122b",
            "accent_subtle": "#1f2447",
        },
        "light": {
            "accent": "#4338ca",
            "accent_hover": "#3730a3",
            "accent_pressed": "#312e81",
            "accent_fg": "#ffffff",
            "accent_subtle": "#e2e0fa",
        },
    },
}

_BASE_THEMES = {
    "dark": {
        "bg": "#14181b",
        "side": "#111518",
        "card": "#1c2226",
        "card_alt": "#232a2f",
        "input_bg": "#161b1e",
        "border": "#62717a",
        "border_strong": "#7f909a",
        "text": "#f0f4f8",
        "muted": "#b0bec5",
        "text_disabled": "#819099",
        "selection_bg": "#244659",
        "selection_fg": "#f0f4f8",
        "btn_sec_bg": "#283036",
        "btn_sec_hover": "#323c44",
        "btn_sec_pressed": "#20262b",
        "btn_sec_fg": "#f0f4f8",
        "btn_sec_disabled_bg": "#1e2428",
        "btn_sec_disabled_fg": "#819099",
        "danger": "#d13438",
        "danger_hover": "#e04a4e",
        "danger_pressed": "#b3282c",
        "danger_fg": "#ffffff",
        "danger_subtle": "#3b1a1c",
        "status_ok": "#6ee7b7",
        "status_warn": "#fcd34d",
        "status_error": "#fca5a5",
        "status_info": "#7dd3fc",
        "chart_disk_read": "#f5b971",
        "chart_disk_write": "#c4b5fd",
        "badge_safe_bg": "#173a2a",
        "badge_safe_fg": "#86efac",
        "badge_caution_bg": "#3f3012",
        "badge_caution_fg": "#fde047",
        "badge_expert_bg": "#471a1d",
        "badge_expert_fg": "#fca5a5",
        "brand_bg": "#1a2b36",
        "brand_highlight": "#7dd3fc",
    },
    "light": {
        "bg": "#f3f5f7",
        "side": "#e8ecef",
        "card": "#ffffff",
        "card_alt": "#f6f8fa",
        "input_bg": "#ffffff",
        "border": "#7a868e",
        "border_strong": "#5c6870",
        "text": "#141d22",
        "muted": "#45545d",
        "text_disabled": "#64727a",
        "selection_bg": "#cde4df",
        "selection_fg": "#141d22",
        "btn_sec_bg": "#e1e7eb",
        "btn_sec_hover": "#d2dbe0",
        "btn_sec_pressed": "#c4cfd6",
        "btn_sec_fg": "#141d22",
        "btn_sec_disabled_bg": "#edf1f4",
        "btn_sec_disabled_fg": "#64727a",
        "danger": "#b91c1c",
        "danger_hover": "#991b1b",
        "danger_pressed": "#7f1d1d",
        "danger_fg": "#ffffff",
        "danger_subtle": "#fee2e2",
        "status_ok": "#116b45",
        "status_warn": "#854d0e",
        "status_error": "#b91c1c",
        "status_info": "#1d4ed8",
        "chart_disk_read": "#b45309",
        "chart_disk_write": "#6d28d9",
        "badge_safe_bg": "#dcf4e5",
        "badge_safe_fg": "#125c32",
        "badge_caution_bg": "#fff0bd",
        "badge_caution_fg": "#674600",
        "badge_expert_bg": "#ffe0e0",
        "badge_expert_fg": "#882323",
        "brand_bg": "#15323d",
        "brand_highlight": "#7dd3fc",
    },
}

_FONT_CACHE: dict[str, str] = {}


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _adjust_hex(hex_color: str, delta: int) -> str:
    r, g, b = hex_to_rgb(hex_color)
    clamp = lambda v: max(0, min(255, v + delta))
    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"


def relative_luminance(hex_color: str) -> float:
    """Return WCAG 2.1 relative luminance in [0.0, 1.0]."""
    channels = []
    for c in hex_to_rgb(hex_color):
        s = c / 255.0
        channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    """Return WCAG 2.1 contrast ratio between two hex colors."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def meets_contrast(fg: str, bg: str, minimum: float = 4.5) -> bool:
    return contrast_ratio(fg, bg) >= minimum


def _custom_accent_tokens(hex_color: str, mode: str) -> dict[str, str]:
    card_bg = _BASE_THEMES[mode]["card"]
    accent = hex_color.lower()
    step = 12 if mode == "dark" else -12
    for _ in range(20):
        if contrast_ratio(accent, card_bg) >= 4.5:
            break
        nxt = _adjust_hex(accent, step)
        if nxt == accent:
            break
        accent = nxt
    fg_dark = "#0b1917"
    fg_light = "#ffffff"
    fg = fg_dark if contrast_ratio(fg_dark, accent) >= contrast_ratio(fg_light, accent) else fg_light
    hover_delta = 18 if mode == "dark" else -16
    press_delta = -18 if mode == "dark" else -32
    subtle_delta = -120 if mode == "dark" else 140
    return {
        "accent": accent,
        "accent_hover": _adjust_hex(accent, hover_delta),
        "accent_pressed": _adjust_hex(accent, press_delta),
        "accent_fg": fg,
        "accent_subtle": _adjust_hex(accent, subtle_delta),
    }


def get_tokens(mode: str = "dark", accent: str = "teal") -> dict[str, str]:
    """Return a complete color token dictionary for 'dark' or 'light' mode."""
    normalized = "light" if mode == "light" else "dark"
    tokens = dict(_BASE_THEMES[normalized])
    accent_key = (accent or "teal").strip().lower()
    if accent_key in ACCENT_PRESETS:
        tokens.update(ACCENT_PRESETS[accent_key][normalized])
    elif accent_key.startswith("#") and len(accent_key) == 7:
        tokens.update(_custom_accent_tokens(accent_key, normalized))
    else:
        tokens.update(ACCENT_PRESETS["teal"][normalized])
    tokens["focus_ring"] = tokens["accent"]
    return tokens


def resolve_font_family(root: tk.Misc | None = None, *, mono: bool = False) -> str:
    """Return 'Segoe UI Variable' if installed on this system, else 'Segoe UI'."""
    cache_key = "mono" if mono else "sans"
    if cache_key in _FONT_CACHE:
        return _FONT_CACHE[cache_key]
    candidates = FONT_MONO_CANDIDATES if mono else FONT_VARIABLE_CANDIDATES
    fallback = candidates[-1]
    target = root if root is not None else tk._default_root
    if target is None:
        return fallback
    try:
        available = set(tkfont.families(target))
    except tk.TclError:
        return fallback
    for name in candidates:
        if name in available:
            _FONT_CACHE[cache_key] = name
            return name
    _FONT_CACHE[cache_key] = fallback
    return fallback


def font_spec(size_key: str = "body", *, bold: bool = False, mono: bool = False,
              root: tk.Misc | None = None, size: int | None = None) -> tuple:
    """Return a Tk font tuple enforcing FONT_MIN_PT."""
    pt = max(FONT_MIN_PT, size if size is not None else FONT_SIZES.get(size_key, FONT_MIN_PT))
    family = resolve_font_family(root, mono=mono)
    if bold:
        return (family, pt, "bold")
    return (family, pt)


def clear_font_cache() -> None:
    _FONT_CACHE.clear()
