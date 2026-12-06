import os
from pathlib import Path

FILE = Path(os.environ["LOCALAPPDATA"]) / "optimizerJHK" / "theme.txt"
try:
    LIGHT = FILE.read_text(encoding="ascii").strip() == "light"
except OSError:
    LIGHT = False

def toggle_theme():
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("dark" if LIGHT else "light",encoding="ascii")

def level(percent):
    if percent is None:
        return "Sin lectura", "#89959b"
    if percent < 5:
        return "Muy bajo", "#dc675d"
    if percent < 15:
        return "Limitado", "#d79c36"
    return "Disponible", "#329778"
