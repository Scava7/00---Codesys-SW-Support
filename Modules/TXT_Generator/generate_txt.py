import os
from tkinter import messagebox
from Modules.TXT_Generator.fb_generate_file import genera_file_txt, open_generated_files
from Modules.TXT_Generator.constants import PLC, HMI
from Modules.TXT_Generator.npp_tabs import close_exported_tabs

STS_TABLES = [
    ("mach_sts_bool", "STS BOOL"),
    ("mach_sts_int", "STS INT"),
    ("mach_sts_dint", "STS DINT"),
]

PAR_TABLES = [
    ("par_bool", "PAR BOOL"),
    ("par_int", "PAR INT"),
]

HMI_CMD_TABLES = [
    ("hmi_cmd_bool", "HMI COMMANDS BOOL"),
    ("hmi_cmd_int", "HMI COMMANDS INT"),
]


def genera_codice_st(path_db, *, chiudi_export=True, apri_file=True):
    """Scrive i file ST per PLC e HMI nella cartella del database.

    Ritorna (percorsi dei file scritti, avvisi). Solleva un'eccezione se la generazione non riesce.
    """
    if not os.path.exists(path_db):
        raise FileNotFoundError(f"File non trovato: {path_db}")
    base_dir = os.path.dirname(path_db)
    avvisi = []

    # Chiude in Notepad++ gli export aperti in precedenza, prima di riscriverli:
    # così Notepad++ non chiede di ricaricare un file cambiato su disco.
    if chiudi_export:
        try:
            close_exported_tabs()
        except OSError as e:
            avvisi.append(f"Impossibile chiudere i vecchi export in Notepad++: {e}")

    file_paths = [
        genera_file_txt(path_db, sts_tables=STS_TABLES, par_tables=PAR_TABLES, hmi_cmd_tables=HMI_CMD_TABLES,
                        device=device, path_db=path_db, output_dir=base_dir)
        for device in (PLC, HMI)
    ]
    if apri_file:
        open_generated_files(file_paths)
    return file_paths, avvisi


def genera_txt(path_db):
    """Versione con finestre di dialogo (vecchia home)."""
    if not path_db:
        messagebox.showwarning("Attenzione", "Nessun file selezionato.")
        return
    if not os.path.exists(path_db):
        messagebox.showerror("Errore", "File non trovato.")
        return
    try:
        _, avvisi = genera_codice_st(path_db)
    except Exception as e:
        messagebox.showerror("Errore", str(e))
        return
    for avviso in avvisi:
        print(f"[WARN] {avviso}")
    messagebox.showinfo("Successo", "File TXT generati correttamente.")
