from tkinter import filedialog, ttk


def crea_selettore_database(parent, db_path_var, monitor=None):
    row = ttk.Frame(parent, style="Surface.TFrame")
    row.pack(fill="x", pady=(8, 14))
    entry = ttk.Entry(row, textvariable=db_path_var, width=30)
    entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

    def sfoglia_db():
        path = filedialog.askopenfilename(
            parent=parent.winfo_toplevel(), title="Seleziona il database macchina",
            filetypes=[("Database SQLite", "*.db *.sqlite")],
        )
        if path:
            db_path_var.set(path)
            entry.icursor("end")
            entry.xview_moveto(1)

    ttk.Button(row, text="Sfoglia…", style="Surface.Primary.TButton", command=sfoglia_db).pack(side="right")

    if monitor:
        def resetta_monitor(*args):
            monitor.tabelle_salvate = {}
            monitor._salva_hash()

        db_path_var.trace_add("write", resetta_monitor)
