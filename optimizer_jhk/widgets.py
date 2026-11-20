"""Small native Tk components; no images or external theme dependencies."""
import tkinter as tk
from tkinter import ttk

BG = "#101722"
SIDE = "#0b111b"
CARD = "#1a2433"
BORDER = "#2b394e"
TEXT = "#edf3fb"
MUTED = "#a3b4ca"
ACCENT = "#61ddc2"
BLUE = "#8ab8ff"


def label(parent, text=None, *, variable=None, size=10, color=TEXT, bold=False):
    options = {"textvariable": variable} if variable is not None else {"text": text}
    widget = tk.Label(parent, bg=parent.cget("bg"), fg=color,
                      font=("Segoe UI", size, "bold" if bold else "normal"),
                      anchor="w", justify="left", **options)
    widget.pack(fill="x", pady=(0, 8))
    widget.bind("<Configure>", lambda event: widget.configure(wraplength=max(80, event.width - 4)))
    return widget


def card(parent, eyebrow, title):
    outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    inner = tk.Frame(outer, bg=CARD, padx=20, pady=18)
    inner.pack(fill="both", expand=True)
    label(inner, eyebrow.upper(), color=ACCENT, size=9, bold=True)
    if title:
        label(inner, title, size=16, bold=True)
    return outer, inner


class ScrollPage:
    def __init__(self, parent):
        self.frame = tk.Frame(parent, bg=BG)
        self.canvas = tk.Canvas(self.frame, bg=BG, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=BG)
        self.window_id = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._content_changed)
        self.canvas.bind("<Configure>", self._resized)

    def _content_changed(self, _event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resized(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def wheel(self, event):
        widget = event.widget
        # Leave scrolling over comboboxes and text areas to their native handlers.
        if isinstance(widget, (ttk.Combobox, tk.Text)):
            return
        while widget is not None:
            if widget is self.frame:
                if self.body.winfo_height() > self.canvas.winfo_height():
                    self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
                return
            widget = getattr(widget, "master", None)
