import tkinter as tk
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import scrolledtext, ttk

from Modules.Parameters_Import.gui import monitor_work_area
from Modules.UI.constants import COLORE_SUPERFICIE, COLORE_TESTO, FONT
from Modules.DB_Selection.database_validation import validate_database


class DatabaseValidationStatus(ttk.Frame):
    def __init__(self, parent, path_var):
        super().__init__(parent, style="Surface.TFrame")
        self.path_var = path_var
        self.check_id = None
        self.report = None
        self.status = ttk.Label(self, style="DatabaseStatus.TLabel")
        self.status.pack(side="left")
        self.details = ttk.Button(self, text="Dettagli…", style="Navigation.TButton", command=self._show_details)
        self.trace_id = path_var.trace_add("write", self._schedule)
        self._schedule()

    def _cancel_check(self):
        if self.check_id is not None:
            self.after_cancel(self.check_id)
            self.check_id = None

    def destroy(self):
        self._cancel_check()
        self.path_var.trace_remove("write", self.trace_id)
        super().destroy()

    def _schedule(self, *_):
        self._cancel_check()
        self.report = None
        self.details.pack_forget()
        path = self.path_var.get().strip()
        if path:
            self.status.configure(text="Verifica database…", style="DatabaseStatus.TLabel")
            self.check_id = self.after(250, self._start, path)
        else:
            self.status.configure(text="Nessun database selezionato", style="DatabaseStatus.TLabel")

    def _start(self, path):
        results = SimpleQueue()
        Thread(target=lambda: results.put(validate_database(path)), daemon=True).start()
        self._receive(path, results)

    def _receive(self, path, results):
        self.check_id = None
        try:
            result = results.get_nowait()
        except Empty:
            self.check_id = self.after(80, self._receive, path, results)
            return
        if not result.issues:
            self.status.configure(text="Database conforme", style="DatabaseSelected.TLabel")
            return
        text = f"Anomalie nel DB ({len(result.issues)})" if result.completed else "Verifica DB non completata"
        self.status.configure(text=text, style="DatabaseWarning.TLabel")
        self.report = path, result
        self.details.pack(side="right", padx=(6, 0))

    def _show_details(self):
        if self.report is not None:
            show_details(self.winfo_toplevel(), *self.report)


def show_details(parent, path, result):
    window = tk.Toplevel(parent)
    window.withdraw()
    window.transient(parent)
    window.title("Verifica database")
    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Verifica database", style="PageTitle.TLabel").pack(anchor="w")
    caption = Path(path).name
    if result.profile:
        caption += f" · Profilo {result.profile}"
    ttk.Label(frame, text=caption, style="Muted.TLabel", wraplength=560).pack(anchor="w", pady=(2, 9))
    report = scrolledtext.ScrolledText(frame, wrap="word", bg=COLORE_SUPERFICIE,
                                      fg=COLORE_TESTO, font=FONT, padx=8, pady=8)
    report.insert("1.0", "\n\n".join(f"{number}. {issue}" for number, issue in enumerate(result.issues, 1)))
    report.configure(state="disabled")
    report.pack(fill="both", expand=True)
    ttk.Button(frame, text="Chiudi", style="Navigation.TButton", command=window.destroy).pack(anchor="e", pady=(9, 0))
    window.bind("<Escape>", lambda event: window.destroy())

    left, top, right, bottom = monitor_work_area(parent)
    width, height = min(780, right - left - 32), min(520, bottom - top - 60)
    x = parent.winfo_x() + (parent.winfo_width() - width) // 2
    y = parent.winfo_y() + (parent.winfo_height() - height) // 2
    x = max(left + 8, min(x, right - width - 16))
    y = max(top + 8, min(y, bottom - height - 48))
    window.geometry(f"{width}x{height}+{x}+{y}")
    window.deiconify()
