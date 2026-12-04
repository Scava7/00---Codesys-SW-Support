import tkinter as tk
from tkinter import messagebox, ttk

from Modules.UI.constants import (
    COLORE_ACCENTO, COLORE_ACCENTO_CHIARO, COLORE_BORDO, COLORE_BORDO_NON_PREMIBILE,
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
    style = ttk.Style(section_frame)
    card = tk.Frame(section_frame, bg=COLORE_PULSANTE_PREMIBILE,
                    highlightbackground=COLORE_BORDO, highlightthickness=1)
    card.pack(fill="x", pady=(0, 9))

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

    button = _CardButton(card, text=testo, font=FONT_PULSANTE, anchor="w", padx=0, pady=2,
                         relief="flat", borderwidth=0, highlightthickness=0, fg=COLORE_TESTO,
                         disabledforeground=COLORE_TESTO_NON_PREMIBILE, bg=COLORE_PULSANTE_PREMIBILE,
                         activeforeground=COLORE_TESTO, command=on_click)
    button.pack(fill="x", padx=13, pady=(4, 0))
    detail = tk.Label(card, text=description, font=FONT_PICCOLO, justify="left", anchor="w",
                      bg=COLORE_PULSANTE_PREMIBILE, fg=COLORE_SECONDARIO, padx=0, pady=3)
    detail.pack(fill="x", padx=13, pady=(0, 5))

    def repaint(event=None):
        enabled = str(button.cget("state")) == "normal"
        x, y = card.winfo_pointerxy()
        left, top = card.winfo_rootx(), card.winfo_rooty()
        hovered = enabled and left <= x < left + card.winfo_width() and top <= y < top + card.winfo_height()
        focused = enabled and (event and event.type == tk.EventType.FocusIn or card.focus_get() == button)
        if hovered:
            fill = style.lookup("TButton", "background", ("active",), COLORE_ACCENTO_CHIARO)
        elif enabled:
            fill = button.base_fill
        else:
            fill = COLORE_PULSANTE_NON_PREMIBILE
        if hovered or focused:
            border = style.lookup("TButton", "bordercolor", ("active",), COLORE_ACCENTO)
        elif enabled:
            border = style.lookup("TButton", "bordercolor", default=COLORE_BORDO)
        else:
            border = COLORE_BORDO_NON_PREMIBILE
        card.configure(bg=fill, highlightbackground=border, highlightcolor=border)
        button.set_surface(fill)
        detail.configure(bg=fill, fg=COLORE_SECONDARIO if enabled else COLORE_TESTO_NON_PREMIBILE)

    button.repaint = repaint
    card.bind("<<ThemeChanged>>", repaint)
    for widget in (card, button, detail):
        widget.bind("<Enter>", repaint)
        widget.bind("<Leave>", repaint)
    button.bind("<FocusIn>", repaint)
    button.bind("<FocusOut>", repaint)
    for widget in (card, detail):
        widget.bind("<Button-1>", lambda event: button.invoke())

    def aggiorna_stato(*_):
        enabled = not richiede_db or bool(db_path_var.get())
        background = COLORE_PULSANTE_PREMIBILE if enabled else COLORE_PULSANTE_NON_PREMIBILE
        cursor = "hand2" if enabled else "arrow"
        button.configure(state="normal" if enabled else "disabled", bg=background, cursor=cursor)
        for widget in (card, detail):
            widget.configure(cursor=cursor)

    if richiede_db:
        db_path_var.trace_add("write", aggiorna_stato)
    aggiorna_stato()
    if monitor and tabelle_controllo:
        monitor.registra_pulsante(button, tabelle_controllo)
