import sys
import tkinter as tk
from tkinter import scrolledtext, ttk

from PIL import Image, ImageDraw, ImageTk

from Modules.UI.constants import COLORE_BG, COLORE_BORDO, COLORE_SUPERFICIE, COLORE_TESTO, FONT


def checkbox_icon(parent, checked):
    size, scale = 18, 3
    image = Image.new("RGBA", (size * scale, size * scale))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3, 3, 50, 50), radius=12, width=4,
                           fill="#107347" if checked else "#ffffff",
                           outline="#107347" if checked else "#687983")
    if checked:
        draw.line(((14, 27), (23, 36), (40, 17)), fill="#ffffff", width=6, joint="curve")
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=parent)


def monitor_work_area(parent):
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                        ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

        nearest = ctypes.windll.user32.MonitorFromWindow
        nearest.argtypes = (wintypes.HWND, wintypes.DWORD)
        nearest.restype = wintypes.HANDLE
        get_info = ctypes.windll.user32.GetMonitorInfoW
        get_info.argtypes = (wintypes.HANDLE, ctypes.POINTER(MonitorInfo))
        get_info.restype = wintypes.BOOL
        info = MonitorInfo(ctypes.sizeof(MonitorInfo))
        if get_info(nearest(parent.winfo_id(), 2), ctypes.byref(info)):
            work = info.work
            return work.left, work.top, work.right, work.bottom
    return 0, 0, parent.winfo_screenwidth(), parent.winfo_screenheight()


def open_parameter_results(parent, differences, apply_selection, *, database_name=None, **options):
    window = tk.Toplevel(parent)
    window.withdraw()
    window.transient(parent)
    window.title("Confronto parametri")
    window.configure(bg=ttk.Style(window).lookup("TFrame", "background", default=COLORE_BG))

    frame = ttk.Frame(window, padding=(18, 14))
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Confronto parametri", style="PageTitle.TLabel").pack(anchor="w")
    if database_name:
        ttk.Label(frame, text=database_name, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
    ttk.Separator(frame).pack(fill="x", pady=(10, 10))
    error_label = ttk.Label(frame, style="Error.TLabel", wraplength=800)

    def apply(changes):
        try:
            apply_selection(changes)
        except Exception as error:
            error_label.configure(text=f"Errore aggiornamento database: {error}")
            error_label.pack(fill="x", pady=(0, 8), before=results)
            return
        window.destroy()

    results = ParameterResults(frame, differences, apply, **options)
    results.pack(fill="both", expand=True)
    ttk.Button(frame, text="Chiudi", style="Navigation.TButton", command=window.destroy).pack(anchor="e", pady=(8, 0))
    window.bind("<Escape>", lambda event: window.destroy())
    window.protocol("WM_DELETE_WINDOW", window.destroy)

    left, top, right, bottom = monitor_work_area(parent)
    width = min(1180, right - left - 24)
    height = min(650, bottom - top - 56)
    x = parent.winfo_x() + (parent.winfo_width() - width) // 2
    y = parent.winfo_y() + (parent.winfo_height() - height) // 2
    x = max(left + 8, min(x, right - width - 16))
    y = max(top + 8, min(y, bottom - height - 48))
    window.geometry(f"{width}x{height}+{x}+{y}")

    def on_map(event):
        if event.widget is window:
            window.grab_set()

    window.bind("<Map>", on_map)
    window.deiconify()


class ParameterResults(ttk.Frame):
    def __init__(self, parent, differences, apply_selection, *, source_label, unread=(), compared=None):
        super().__init__(parent)

        status = ttk.Frame(self)
        status.pack(fill="x", pady=(0, 8))
        summary = f"Differenze: {len(differences)}"
        if compared is not None:
            summary += f"   ·   Parametri confrontati: {compared}"
        if unread:
            summary += f"   ·   Tag non trovate o non lette: {len(unread)}"
        ttk.Label(status, text=summary, style="Summary.TLabel").pack(side="left")

        if not differences:
            text = "Nessuna differenza nei parametri confrontati."
            if compared == 0:
                text = "Nessun parametro confrontato." if unread else "Il database non contiene tag da leggere."
            ttk.Label(self, text=text).pack(anchor="w", pady=(10, 4))
            if unread:
                self._unread_details(self, unread).pack(fill="both", expand=True, pady=8)
            return

        if unread:
            details = self._unread_details(self, unread)

            def toggle_details():
                if details.winfo_manager():
                    details.pack_forget()
                else:
                    details.pack(fill="x", pady=(0, 8), after=status)

            ttk.Button(status, text=f"Mostra tag non trovate ({len(unread)})", command=toggle_details).pack(side="right")

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        columns = (
            ("table", "Tabella", 94, "w"),
            ("index", "Parametro", 82, "center"), ("db", "Valore DB", 78, "center"),
            ("source", source_label, 101, "center"), ("variable", "Global variable", 415, "w"),
            ("description", "Descrizione", 205, "w"), ("unit", "Unità", 65, "center"),
        )
        tree = ttk.Treeview(table_frame, show="tree headings", selectmode="browse",
                            columns=tuple(column[0] for column in columns))
        tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(table_frame, orient="horizontal", command=tree.xview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.heading("#0", text="Importa", anchor="w")
        tree.column("#0", width=85, minwidth=75, stretch=False, anchor="w")
        for column, title, width, align in columns:
            tree.heading(column, text=title, anchor=align)
            tree.column(column, width=width, minwidth=40, stretch=False, anchor=align)
        style = ttk.Style(self)
        tree.tag_configure("alternate", background=style.lookup("Treeview", "stripebackground", default="#edf6ef"))

        self.checkbox_icons = {checked: checkbox_icon(self, checked) for checked in (False, True)}

        def display_checkbox(item, checked):
            tree.item(item, image=self.checkbox_icons[checked], text="Sì" if checked else "No")

        items = []
        for index, row in enumerate(differences):
            items.append(tree.insert("", "end", values=(
                row.table, row.index, str(row.stored_value), str(row.actual_value),
                row.global_variable or "—", row.description or "", row.unit or "",
            ), tags=("alternate",) if index % 2 else ()))
            display_checkbox(items[-1], True)

        detail = ttk.Frame(self)
        detail.pack(fill="x", pady=(8, 2))
        ttk.Label(detail, text="Global variable").pack(side="left", padx=(0, 8))
        current_variable = tk.StringVar(self)
        ttk.Entry(detail, textvariable=current_variable, state="readonly").pack(side="left", fill="x", expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(8, 0))
        actions = ttk.Frame(controls)
        actions.pack(fill="x")
        selection_count = ttk.Label(controls, style="Muted.TLabel")
        selection_count.pack(anchor="w", pady=(5, 0))
        selected = set(items)

        def display_count():
            selection_count.configure(text=f"Righe selezionate: {len(selected)} / {len(items)}")
            apply_button.state(["!disabled"] if selected else ["disabled"])

        def toggle(item):
            if item in selected:
                selected.remove(item)
            else:
                selected.add(item)
            display_checkbox(item, item in selected)
            display_count()

        def toggle_from_click(event):
            if tree.identify_region(event.x, event.y) == "tree" and tree.identify_column(event.x) == "#0":
                item = tree.identify_row(event.y)
                if item:
                    toggle(item)

        def toggle_from_key(event):
            if tree.selection():
                toggle(tree.selection()[0])
            return "break"

        def show_variable(event=None):
            selection = tree.selection()
            current_variable.set(tree.set(selection[0], "variable") if selection else "")

        def select_all(include):
            selected.clear()
            if include:
                selected.update(items)
            for item in items:
                display_checkbox(item, include)
            display_count()

        def apply():
            changes = [(row.table, row.index, row.actual_value)
                       for item, row in zip(items, differences) if item in selected]
            if changes:
                apply_selection(changes)

        apply_button = ttk.Button(actions, text="Applica selezione", style="Primary.TButton", command=apply)
        apply_button.pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Seleziona tutti", command=lambda: select_all(True)).pack(side="left", padx=(0, 4))
        ttk.Button(actions, text="Deseleziona tutti", command=lambda: select_all(False)).pack(side="left")
        tree.bind("<Button-1>", toggle_from_click)
        tree.bind("<space>", toggle_from_key)
        tree.bind("<<TreeviewSelect>>", show_variable)
        tree.selection_set(items[0])
        tree.focus(items[0])
        show_variable()
        display_count()

    @staticmethod
    def _unread_details(parent, unread):
        details = scrolledtext.ScrolledText(parent, wrap="word", height=7, padx=10, pady=8,
                                             bg=COLORE_SUPERFICIE, fg=COLORE_TESTO, font=FONT,
                                             relief="flat", highlightbackground=COLORE_BORDO, highlightthickness=1)
        details.insert("1.0", "\n".join(unread))
        details.configure(state="disabled")
        return details
