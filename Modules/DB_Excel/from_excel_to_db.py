import sqlite3
from contextlib import closing
from pathlib import Path
from tkinter import filedialog, messagebox

import pandas as pd
from openpyxl import load_workbook

from Modules.DB_Excel.sqlite_workbook import (
    SCHEMA_SHEET, import_workbook, read_only_database, temporary_destination,
)


def scegli_file(titolo, tipi_file):
    return filedialog.askopenfilename(title=titolo, filetypes=tipi_file)


def scegli_salvataggio(titolo, tipo_file):
    return filedialog.asksaveasfilename(title=titolo, defaultextension=tipo_file[1], filetypes=[tipo_file])


def is_file_locked(filepath):
    try:
        with open(filepath, "rb+"):
            return False
    except OSError:
        return True


def importa_excel_precedente(xlsx_path, db_path):
    with temporary_destination(db_path) as temporary, closing(sqlite3.connect(temporary)) as db:
        if Path(db_path).exists():
            with closing(read_only_database(db_path)) as existing:
                existing.backup(db)
        with pd.ExcelFile(xlsx_path) as excel:
            for sheet_name in excel.sheet_names:
                frame = excel.parse(sheet_name)
                frame = frame.apply(lambda column: column.str.strip() if column.dtype == "object" else column)
                if sheet_name == "PAR_BOOL" and "factory_value" in frame.columns:
                    frame["factory_value"] = frame["factory_value"].apply(
                        lambda value: "TRUE" if str(value).strip().upper() == "TRUE" else "FALSE"
                    )
                frame.to_sql(sheet_name, db, index=False, if_exists="replace")


def crea_database_da_excel(xlsx_path, db_path):
    """Crea il database SQLite dal file Excel. Ritorna True se il file è nel formato precedente (solo dati)."""
    if is_file_locked(xlsx_path):
        raise ValueError("Il file Excel è aperto o bloccato. Chiudilo prima di continuare.")
    with closing(load_workbook(xlsx_path, read_only=True)) as workbook:
        has_schema = SCHEMA_SHEET in workbook.sheetnames
        if has_schema:
            import_workbook(workbook, db_path)
    if not has_schema:
        importa_excel_precedente(xlsx_path, db_path)
    return not has_schema


def importa_excel_in_sqlite():
    """Versione con finestre di dialogo (vecchia home)."""
    xlsx_path = scegli_file("Scegli il file Excel", [("Excel Workbook", "*.xlsx")])
    if not xlsx_path:
        return

    if is_file_locked(xlsx_path):
        messagebox.showerror("Errore", "Il file Excel è aperto o bloccato. Chiudilo prima di continuare.")
        return

    db_path = scegli_salvataggio("Salva il database SQLite", ("Database SQLite", ".db"))
    if not db_path:
        return

    try:
        formato_precedente = crea_database_da_excel(xlsx_path, db_path)
    except Exception as error:
        messagebox.showerror("Errore importazione", str(error))
        return

    message = f"Importazione completata in:\n{db_path}"
    if formato_precedente:
        message += "\n\nFormato Excel precedente. Il file contiene solo i dati delle tabelle."
    messagebox.showinfo("Completato", message)
