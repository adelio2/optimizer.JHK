import os
from pathlib import Path

from .design import ACCENT_PRESETS, get_tokens

DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "optimizerJHK"
FILE = DIR / "theme.txt"
ACCENT_FILE = DIR / "accent.txt"

try:
    LIGHT = FILE.read_text(encoding="ascii").strip() == "light"
except OSError:
    LIGHT = False

try:
    ACCENT_NAME = ACCENT_FILE.read_text(encoding="ascii").strip().lower() or "teal"
except OSError:
    ACCENT_NAME = "teal"

TOKENS = get_tokens("light" if LIGHT else "dark", ACCENT_NAME)


def toggle_theme():
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("dark" if LIGHT else "light", encoding="ascii")


def set_accent(accent_name: str):
    """Persist accent preset ('teal', 'blue', 'indigo') or '#rrggbb' for next launch."""
    cleaned = (accent_name or "teal").strip().lower()
    if cleaned not in ACCENT_PRESETS and not (cleaned.startswith("#") and len(cleaned) == 7):
        cleaned = "teal"
    ACCENT_FILE.parent.mkdir(exist_ok=True)
    ACCENT_FILE.write_text(cleaned, encoding="ascii")


def level(percent):
    if percent is None:
        return "Sin lectura", TOKENS["muted"]
    if percent < 5:
        return "Muy bajo", TOKENS["status_error"]
    if percent < 15:
        return "Limitado", TOKENS["status_warn"]
    return "Disponible", TOKENS["status_ok"]


def level_badge(percent):
    """Return (icon, text, color) so status never relies on color alone."""
    if percent is None:
        return "○", "Sin lectura", TOKENS["muted"]
    if percent < 5:
        return "✕", "Muy bajo", TOKENS["status_error"]
    if percent < 15:
        return "▲", "Limitado", TOKENS["status_warn"]
    return "✓", "Disponible", TOKENS["status_ok"]
