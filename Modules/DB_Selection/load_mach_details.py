# Modules/DB_Selection/load_mach_details.py

import sqlite3, os
from contextlib import closing

from Modules.DB_Excel.sqlite_workbook import read_only_database

def load_mach_details(db_path: str) -> dict:
    """
    Ritorna un dict con chiavi fisse: { 'SERIAL', 'MODEL', 'CUSTOMER' }.
    - Se MACH_DETAILS ha schema 'description'/'factory_value', ruota le righe.
    - Se invece è una tabella a singola riga (colonne già pronte), prova a leggerle.
    - In caso di assenza/errore: {} (il chiamante lascerà '-').
    """
    if not db_path or not os.path.exists(db_path):
        return {}

    try:
        with closing(read_only_database(db_path)) as con:
            con.row_factory = sqlite3.Row
            cur = con.cursor()

            # Esiste MACH_DETAILS?
            cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='MACH_DETAILS'")
            if cur.fetchone() is None:
                return {}

            # Schemi possibili
            cur.execute("PRAGMA table_info(MACH_DETAILS)")
            cols = {row["name"] for row in cur.fetchall()}

            # Caso A: tabella "a righe" (description/factory_value)
            if {"description", "factory_value"} <= cols:
                cur.execute("SELECT description, factory_value FROM MACH_DETAILS")
                rows = cur.fetchall()
                by_desc = { (r["description"] or "").strip(): (r["factory_value"] or "").strip()
                            for r in rows }

                # Mappa dai "nomi umani" alle nostre chiavi fisse
                return {
                    "SERIAL":   by_desc.get("Serial number", ""),
                    "MODEL":    by_desc.get("Machine model", ""),
                    "CUSTOMER": by_desc.get("Customer name", ""),
                }

            # Caso B: tabella a singola riga con colonne già pronte
            cur.execute("SELECT * FROM MACH_DETAILS LIMIT 1")
            row = cur.fetchone()
            if row is None:
                return {}

            drow = dict(row)
            # prova varianti comuni dei nomi
            def pick(*names):
                for n in names:
                    if n in drow and drow[n] not in (None, ""):
                        return str(drow[n])
                return ""

            return {
                "SERIAL":   pick("SERIAL", "Serial", "Serial_ID", "SerialNumber"),
                "MODEL":    pick("MODEL", "Model", "Machine_Model"),
                "CUSTOMER": pick("CUSTOMER", "Customer", "Customer_Name"),
            }

    except Exception:
        return {}
