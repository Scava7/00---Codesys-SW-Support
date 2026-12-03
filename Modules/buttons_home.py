import tkinter as tk
from math import cos, radians, sin
from tkinter import messagebox

from Modules.constants import (
    COLORE_ACCENTO, COLORE_ACCENTO_CHIARO, COLORE_BG, COLORE_BORDO, COLORE_BORDO_NON_PREMIBILE,
    COLORE_PULSANTE_NON_PREMIBILE, COLORE_PULSANTE_PREMIBILE, COLORE_SECONDARIO, COLORE_TESTO,
    COLORE_TESTO_NON_PREMIBILE, FONT_PICCOLO, FONT_PULSANTE,
)


class _CardButton(tk.Button):
    def __init__(self, master, **options):
        super().__init__(master, **options)
        self.base_fill = options["bg"]
        self.repaint = None

    def configure(self, cnf=None, **options):
        result = super().configure(cnf, **options)
        if "bg" in options:
            self.base_fill = options["bg"]
        if self.repaint and ("bg" in options or "state" in options):
            self.repaint()
        return result

    config = configure

    def set_surface(self, fill):
        super().configure(bg=fill, activebackground=fill)


def crea_button_generico(testo, funzione, section_frame, *, description, db_path_var=None,
                         richiede_db=False, tabelle_controllo=(), monitor=None):
    card = tk.Canvas(section_frame, bg=COLORE_BG, borderwidth=0, highlightthickness=0, width=1, height=64)
    card.pack(fill="x", pady=(0, 9))
    shape = card.create_polygon(0, 0, 0, 0, 0, 0)
    content = tk.Frame(card, bg=COLORE_PULSANTE_PREMIBILE)
    panel = card.create_window(14, 5, window=content, anchor="nw")

    def on_click():
        if richiede_db:
            path = db_path_var.get()
            if not path:
                messagebox.showerror("Database macchina", "Seleziona prima un file database.", parent=card.winfo_toplevel())
                return
            funzione(path)
        else:
            funzione()
        if monitor and tabelle_controllo:
            monitor.aggiorna_hash_salvati(tabelle_controllo, button)

    button = _CardButton(content, text=testo, font=FONT_PULSANTE, anchor="w", padx=0, pady=2,
                         relief="flat", borderwidth=0, highlightthickness=0, fg=COLORE_TESTO,
                         disabledforeground=COLORE_TESTO_NON_PREMIBILE, bg=COLORE_PULSANTE_PREMIBILE,
                         activeforeground=COLORE_TESTO, command=on_click)
    button.pack(fill="x")
    detail = tk.Label(content, text=description, font=FONT_PICCOLO, justify="left", anchor="w",
                      bg=COLORE_PULSANTE_PREMIBILE, fg=COLORE_SECONDARIO, padx=0, pady=3)
    detail.pack(fill="x")

    def draw_shape(event):
        left, top, right, bottom = 1, 1, event.width - 2, event.height - 2
        if right <= left or bottom <= top:
            return
        radius = min(13, (right - left) // 2, (bottom - top) // 2)
        corners = ((right - radius, top + radius, -90), (right - radius, bottom - radius, 0),
                   (left + radius, bottom - radius, 90), (left + radius, top + radius, 180))
        points = []
        for x, y, start in corners:
            for step in range(0, 91, 15):
                angle = radians(start + step)
                points.extend((x + radius * cos(angle), y + radius * sin(angle)))
        card.coords(shape, *points)
        card.itemconfigure(panel, width=max(1, event.width - 28))

    def fit_content(event):
        requested = event.height + 10
        if int(card.cget("height")) != requested:
            card.configure(height=requested)

    def repaint(event=None):
        enabled = str(button.cget("state")) == "normal"
        x, y = card.winfo_pointerxy()
        left, top = card.winfo_rootx(), card.winfo_rooty()
        hovered = enabled and left <= x < left + card.winfo_width() and top <= y < top + card.winfo_height()
        focused = enabled and (event and event.type == tk.EventType.FocusIn or card.focus_get() == button)
        fill = COLORE_ACCENTO_CHIARO if hovered else button.base_fill
        if not enabled:
            fill = COLORE_PULSANTE_NON_PREMIBILE
        border = COLORE_ACCENTO if hovered or focused else COLORE_BORDO if enabled else COLORE_BORDO_NON_PREMIBILE
        card.itemconfigure(shape, fill=fill, outline=border, width=2 if hovered or focused else 1)
        button.set_surface(fill)
        content.configure(bg=fill)
        detail.configure(bg=fill, fg=COLORE_SECONDARIO if enabled else COLORE_TESTO_NON_PREMIBILE)

    button.repaint = repaint
    card.bind("<Configure>", draw_shape)
    content.bind("<Configure>", fit_content)
    for widget in (card, content, button, detail):
        widget.bind("<Enter>", repaint)
        widget.bind("<Leave>", repaint)
    button.bind("<FocusIn>", repaint)
    button.bind("<FocusOut>", repaint)
    for widget in (card, content, detail):
        widget.bind("<Button-1>", lambda event: button.invoke())

    def aggiorna_stato(*_):
        enabled = not richiede_db or bool(db_path_var.get())
        background = COLORE_PULSANTE_PREMIBILE if enabled else COLORE_PULSANTE_NON_PREMIBILE
        cursor = "hand2" if enabled else "arrow"
        button.configure(state="normal" if enabled else "disabled", bg=background, cursor=cursor)
        for widget in (card, content, detail):
            widget.configure(cursor=cursor)

    if richiede_db:
        db_path_var.trace_add("write", aggiorna_stato)
    aggiorna_stato()
    if monitor and tabelle_controllo:
        monitor.registra_pulsante(button, tabelle_controllo)
