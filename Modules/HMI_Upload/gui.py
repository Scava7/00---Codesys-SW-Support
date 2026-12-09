import tkinter as tk
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from Modules.Parameters_Import.gui import monitor_work_area
from Modules.UI.appearance import settings_path

from .connection_defaults import DEFAULT_HMI_ADDRESS, HMI_PASSWORD, HMI_USERNAME
from .transfer import PACKAGE_NAME, PORTS, REMOTE_PATH, select_package, send_package


def open_hmi_upload(parent):
    selected = filedialog.askopenfilename(parent=parent, title=f"Seleziona {PACKAGE_NAME}",
                                         filetypes=[("Archivio ZIP", "*.zip"), ("Tutti i file", "*.*")])
    if not selected:
        return
    try:
        package = select_package(selected)
    except (OSError, ValueError) as error:
        messagebox.showerror("Invia pacchetto HMI", str(error), parent=parent)
        return

    window = tk.Toplevel(parent)
    window.withdraw()
    window.transient(parent)
    window.title("Invia pacchetto HMI")
    window.resizable(False, False)
    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    protocol = tk.StringVar(window, "SFTP")
    host = tk.StringVar(window, DEFAULT_HMI_ADDRESS)
    controls = []
    events = Queue()
    active = False

    ttk.Label(frame, text=REMOTE_PATH, style="Summary.TLabel").grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
    ttk.Label(frame, text="Protocollo").grid(row=1, column=0, sticky="w", padx=(0, 10))
    options = ttk.Frame(frame)
    options.grid(row=1, column=1, sticky="w")
    for mode in PORTS:
        radio = ttk.Radiobutton(options, text=mode, variable=protocol, value=mode)
        radio.pack(side="left", padx=(0, 10))
        controls.append(radio)
    ttk.Label(frame, text="Indirizzo HMI").grid(row=2, column=0, sticky="w", padx=(0, 10))
    address_entry = ttk.Entry(frame, textvariable=host, width=33)
    address_entry.grid(row=2, column=1, sticky="ew", pady=4)
    controls.append(address_entry)
    status = ttk.Label(frame, wraplength=410)
    status.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))

    def close():
        if not active:
            window.destroy()

    def set_active(value):
        nonlocal active
        active = value
        for control in controls:
            control.state(["disabled"] if active else ["!disabled"])

    def poll():
        try:
            kind, payload = events.get_nowait()
        except Empty:
            window.after(70, poll)
            return
        set_active(False)
        if kind == "error":
            status.configure(text=payload, style="Error.TLabel")
        else:
            messagebox.showinfo("Invio completato", f"Pacchetto caricato in\n{REMOTE_PATH}", parent=window)
            close()

    def start():
        address = host.get().strip()
        if not address:
            status.configure(text="Inserisci l’indirizzo HMI.", style="Error.TLabel")
            return
        mode = protocol.get()
        endpoint = f"{address} · {mode}"
        prompt = (f"File selezionato\n{package}\n\n"
                  f"Destinazione\n{endpoint}\n{REMOTE_PATH}\n\n"
                  "Un pacchetto già presente può essere sostituito. Procedere?")
        if mode == "FTP":
            prompt += "\n\nFTP invia le credenziali in chiaro."
        if not messagebox.askyesno("Conferma invio", prompt, parent=window):
            return
        known_hosts = settings_path().with_name("hmi_known_hosts")

        def transfer():
            try:
                send_package(package, protocol=mode, host=address, port=PORTS[mode], username=HMI_USERNAME,
                             password=HMI_PASSWORD, known_hosts=known_hosts)
            except Exception as error:
                events.put(("error", str(error) or "Connessione interrotta o tempo di attesa esaurito."))
            else:
                events.put(("done", None))

        set_active(True)
        status.configure(text="Trasferimento in corso…", style="Muted.TLabel")
        Thread(target=transfer, daemon=True).start()
        window.after(70, poll)

    footer = ttk.Frame(frame)
    footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))
    cancel = ttk.Button(footer, text="Annulla", command=close)
    cancel.pack(side="left", padx=(0, 8))
    send = ttk.Button(footer, text="Invia", style="Primary.TButton", command=start)
    send.pack(side="left")
    controls.extend((cancel, send))
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda event: close())

    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    left, top, right, bottom = monitor_work_area(parent)
    x = max(left + 8, min(parent.winfo_x() + (parent.winfo_width() - width) // 2, right - width - 16))
    y = max(top + 8, min(parent.winfo_y() + (parent.winfo_height() - height) // 2, bottom - height - 48))
    window.geometry(f"+{x}+{y}")
    window.deiconify()
    window.grab_set()
    address_entry.focus_set()
    address_entry.selection_range(0, tk.END)
