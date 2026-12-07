"""Native Tk and Fluent-themed components backed by design tokens."""
import tkinter as tk
from tkinter import ttk

from .appearance import TOKENS
from .design import FONT_MIN_PT, FONT_SIZES, RADIUS, SPACE, font_spec, resolve_font_family

BG = TOKENS["bg"]
SIDE = TOKENS["side"]
CARD = TOKENS["card"]
CARD_ALT = TOKENS["card_alt"]
BORDER = TOKENS["border"]
TEXT = TOKENS["text"]
MUTED = TOKENS["muted"]
ACCENT = TOKENS["accent"]
BLUE = TOKENS["status_info"]


def _parent_bg(parent):
    try:
        return parent.cget("bg")
    except (tk.TclError, ValueError):
        return CARD


def label(parent, text=None, *, variable=None, size=FONT_SIZES["body"], color=TEXT,
          bold=False, family=None, mono=False):
    options = {"textvariable": variable} if variable is not None else {"text": text}
    pt = max(FONT_MIN_PT, size)
    resolved_family = family or resolve_font_family(parent, mono=mono)
    widget = tk.Label(
        parent,
        bg=_parent_bg(parent),
        fg=color,
        font=(resolved_family, pt, "bold" if bold else "normal"),
        anchor="w",
        justify="left",
        **options,
    )
    widget.pack(fill="x", pady=(0, SPACE["sm"]))

    def wrap(event):
        width = max(80, event.width - SPACE["xs"])
        if int(widget.cget("wraplength")) != width:
            widget.configure(wraplength=width)

    widget.bind("<Configure>", wrap)
    return widget


def card(parent, eyebrow, title):
    import customtkinter as ctk
    outer = ctk.CTkFrame(
        parent,
        fg_color=CARD,
        border_color=BORDER,
        border_width=1,
        corner_radius=RADIUS["md"],
    )
    inner = tk.Frame(outer, bg=CARD, padx=SPACE["lg"], pady=SPACE["md"])
    inner.pack(fill="both", expand=True, padx=SPACE["xs"], pady=SPACE["xs"])
    label(inner, eyebrow.upper(), color=ACCENT, size=FONT_SIZES["caption"], bold=True)
    if title:
        label(inner, title, size=FONT_SIZES["subtitle"] + 2, bold=True)
    return outer, inner


def tile(parent, *, padx=SPACE["lg"], pady=SPACE["md"]):
    """Create a rounded Fluent surface tile with subtle border and inner tk.Frame."""
    import customtkinter as ctk
    outer = ctk.CTkFrame(
        parent,
        fg_color=CARD,
        border_color=BORDER,
        border_width=1,
        corner_radius=RADIUS["md"],
    )
    inner = tk.Frame(outer, bg=CARD, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True, padx=SPACE["xs"], pady=SPACE["xs"])
    return outer, inner


def fluent_button(parent, text, command, *, variant="secondary", width=None, height=34, anchor="center"):
    """Create a CTkButton with Fluent hierarchy (primary/secondary/danger) and focus ring."""
    import customtkinter as ctk
    if variant == "primary":
        fg, hover, fg_text = TOKENS["accent"], TOKENS["accent_hover"], TOKENS["accent_fg"]
        border_w, border_c = 1, TOKENS["accent"]
    elif variant == "danger":
        fg, hover, fg_text = TOKENS["danger"], TOKENS["danger_hover"], TOKENS["danger_fg"]
        border_w, border_c = 1, TOKENS["danger"]
    else:
        fg, hover, fg_text = TOKENS["btn_sec_bg"], TOKENS["btn_sec_hover"], TOKENS["btn_sec_fg"]
        border_w, border_c = 1, BORDER
    kwargs = dict(
        text=text,
        command=command,
        fg_color=fg,
        hover_color=hover,
        text_color=fg_text,
        text_color_disabled=TOKENS["btn_sec_disabled_fg"],
        border_width=border_w,
        border_color=border_c,
        corner_radius=RADIUS["sm"],
        height=height,
        anchor=anchor,
        font=font_spec("body", bold=(variant == "primary"), root=parent),
    )
    if width is not None:
        kwargs["width"] = width
    btn = ctk.CTkButton(parent, **kwargs)
    btn.bind("<FocusIn>", lambda _e: btn.configure(border_width=2, border_color=TOKENS["focus_ring"]), add="+")
    btn.bind("<FocusOut>", lambda _e: btn.configure(border_width=border_w, border_color=border_c), add="+")
    return btn


def fluent_select(parent, values, *, variable=None, command=None, width=220, height=34):
    """Create a Fluent-styled CTkOptionMenu matching theme tokens."""
    import customtkinter as ctk
    kwargs = dict(
        values=list(values) if values else [""],
        width=width,
        height=height,
        corner_radius=RADIUS["sm"],
        fg_color=TOKENS["input_bg"],
        button_color=TOKENS["btn_sec_bg"],
        button_hover_color=TOKENS["btn_sec_hover"],
        dropdown_fg_color=CARD,
        dropdown_hover_color=TOKENS["selection_bg"],
        dropdown_text_color=TEXT,
        text_color=TEXT,
        text_color_disabled=TOKENS["text_disabled"],
        font=font_spec("body", root=parent),
        dropdown_font=font_spec("body", root=parent),
    )
    if variable is not None:
        kwargs["variable"] = variable
    if command is not None:
        kwargs["command"] = command
    return ctk.CTkOptionMenu(parent, **kwargs)


def themed_textbox(parent, *, height=8, empty_text="", padx=SPACE["md"], pady=SPACE["sm"]):
    """Create a tk.Text with themed CTkScrollbar (shown only on overflow) and empty-state text."""
    import customtkinter as ctk
    container = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    box = tk.Text(
        container,
        height=height,
        width=1,
        wrap="word",
        bg=TOKENS["input_bg"],
        fg=MUTED if empty_text else TEXT,
        insertbackground=TEXT,
        relief="flat",
        bd=0,
        padx=padx,
        pady=pady,
        font=font_spec("body", root=parent),
        highlightthickness=1,
        highlightbackground=TOKENS["input_bg"],
        highlightcolor=TOKENS["focus_ring"],
    )
    scroll = ctk.CTkScrollbar(
        container,
        orientation="vertical",
        command=box.yview,
        fg_color=TOKENS["input_bg"],
        button_color=BORDER,
        button_hover_color=TOKENS["border_strong"],
        width=12,
    )

    def on_scroll(first, last):
        scroll.set(first, last)
        if float(first) <= 0.0 and float(last) >= 1.0:
            if scroll.winfo_ismapped():
                scroll.pack_forget()
        else:
            if not scroll.winfo_ismapped():
                scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)

    box.configure(yscrollcommand=on_scroll)
    box.pack(side="left", fill="both", expand=True)
    if empty_text:
        box.insert("1.0", empty_text)
    box.configure(state="disabled")
    box._empty_text = empty_text
    box._container = container
    return container, box


def set_textbox_content(box, text):
    """Write text to a themed_textbox, restoring empty_text in muted color if blank."""
    empty_text = getattr(box, "_empty_text", "")
    cleaned = (text or "").strip()
    box.configure(state="normal")
    box.delete("1.0", "end")
    if cleaned:
        box.configure(fg=TEXT)
        box.insert("1.0", text)
    elif empty_text:
        box.configure(fg=MUTED)
        box.insert("1.0", empty_text)
    box.configure(state="disabled")


class ScrollPage:
    MAX_WIDTH = 1100

    def __init__(self, parent):
        self.frame = tk.Frame(parent, bg=BG)
        self._body = None

    @property
    def body(self):
        if self._body is not None:
            return self._body
        import customtkinter as ctk
        self.canvas = tk.Canvas(self.frame, bg=BG, highlightthickness=0, bd=0, takefocus=0, yscrollincrement=24)
        self.bar = ctk.CTkScrollbar(
            self.frame,
            orientation="vertical",
            command=self.canvas.yview,
            fg_color=BG,
            button_color=BORDER,
            button_hover_color=TOKENS["border_strong"],
            width=12,
        )
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.canvas.pack(side="left", fill="both", expand=True)
        self._body = tk.Frame(self.canvas, bg=BG)
        self.window_id = self.canvas.create_window(SPACE["lg"], SPACE["sm"], window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._content_changed)
        self.canvas.bind("<Configure>", self._resized)
        return self._body

    def _on_scroll(self, first, last):
        self.bar.set(first, last)
        if float(first) <= 0.0 and float(last) >= 1.0:
            if self.bar.winfo_ismapped():
                self.bar.pack_forget()
        else:
            if not self.bar.winfo_ismapped():
                self.bar.pack(side="right", fill="y", padx=(0, 2), pady=SPACE["xs"])

    def _content_changed(self, _event):
        bounds = self.canvas.bbox("all")
        if bounds != getattr(self,"_bounds",None):
            self._bounds = bounds
            self.canvas.configure(scrollregion=bounds)

    def _resized(self, event):
        pad = SPACE["lg"]
        usable = max(220, event.width - 2 * pad)
        target_w = min(self.MAX_WIDTH, usable)
        x = max(pad, (event.width - target_w) // 2)
        self.canvas.coords(self.window_id, x, SPACE["sm"])
        self.canvas.itemconfigure(self.window_id, width=target_w)

    def wheel(self, event):
        widget = event.widget
        # Leave scrolling over comboboxes, trees, and scrollable text with overflow to their handlers.
        if isinstance(widget, (ttk.Combobox, ttk.Treeview)):
            return
        if isinstance(widget, tk.Text):
            first, last = widget.yview()
            if float(first) > 0.0 or float(last) < 1.0:
                return
        while widget is not None:
            if widget is self.frame:
                if self.body.winfo_height() > self.canvas.winfo_height():
                    self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
                return
            widget = getattr(widget, "master", None)
