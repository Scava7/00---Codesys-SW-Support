import json
import re
import sys
import tkinter as tk
from pathlib import Path
from tempfile import NamedTemporaryFile
from tkinter import colorchooser, messagebox, ttk

from Modules.Parameters_Import.gui import monitor_work_area
from Modules.UI.constants import COLORE_BG, COLORE_TESTATA
from Modules.UI.ui_theme import testo_leggibile


DEFAULT_COLORS = (COLORE_BG, COLORE_TESTATA)
COLOR_KEYS = ("main_color", "secondary_color")


def settings_path():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().with_name("settings.json")
    return Path(__file__).resolve().parents[2] / "settings.json"


def _read_settings(path):
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return settings if isinstance(settings, dict) else {}


def load_colors(path):
    settings = _read_settings(path)
    colors = []
    for key, default in zip(COLOR_KEYS, DEFAULT_COLORS):
        value = settings.get(key)
        if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            colors.append(value.lower())
        else:
            colors.append(default)
    return tuple(colors)


def save_colors(path, colors):
    settings = _read_settings(path)
    settings.update(zip(COLOR_KEYS, colors))
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def apri_aspetto(parent, colors, path, apply_colors):
    window = tk.Toplevel(parent)
    window.withdraw()
    window.transient(parent)
    window.title("Aspetto")
    window.resizable(False, False)

    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    selected = list(colors)
    swatches = []

    def show_colors():
        for swatch, color in zip(swatches, selected):
            swatch.configure(text=color.upper(), bg=color, fg=testo_leggibile(color))

    def choose_color(index, title):
        _, color = colorchooser.askcolor(parent=window, color=selected[index], title=title)
        if color:
            selected[index] = color.lower()
            show_colors()

    def restore_defaults():
        selected[:] = DEFAULT_COLORS
        show_colors()

    def save():
        try:
            save_colors(path, selected)
        except OSError:
            messagebox.showerror("Aspetto", f"Impossibile salvare settings.json in:\n{path.parent}", parent=window)
            return
        apply_colors(tuple(selected))
        window.destroy()

    for index, title in enumerate(("Colore principale", "Colore secondario")):
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(0, 9))
        ttk.Label(row, text=title).pack(side="left", padx=(0, 12))
        ttk.Button(row, text="Scegli…", command=lambda i=index, label=title: choose_color(i, label)).pack(side="right")
        swatch = tk.Label(row, width=9, padx=4, pady=4)
        swatch.pack(side="right", padx=(0, 8))
        swatches.append(swatch)
    show_colors()

    footer = ttk.Frame(frame)
    footer.pack(fill="x", pady=(7, 0))
    ttk.Button(footer, text="Ripristina predefiniti", command=restore_defaults).pack(side="left", padx=(0, 12))
    ttk.Button(footer, text="Salva", style="Primary.TButton", command=save).pack(side="right")
    ttk.Button(footer, text="Annulla", command=window.destroy).pack(side="right", padx=(0, 6))
    window.bind("<Escape>", lambda event: window.destroy())

    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    left, top, right, bottom = monitor_work_area(parent)
    x = parent.winfo_x() + (parent.winfo_width() - width) // 2
    y = parent.winfo_y() + (parent.winfo_height() - height) // 2
    x = max(left + 8, min(x, right - width - 16))
    y = max(top + 8, min(y, bottom - height - 48))
    window.geometry(f"+{x}+{y}")
    window.deiconify()
    window.wait_visibility()
    window.grab_set()
    window.focus_set()
