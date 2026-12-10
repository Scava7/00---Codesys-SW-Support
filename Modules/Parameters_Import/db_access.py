import sqlite3
from contextlib import closing
from dataclasses import dataclass

from Modules.DB_Excel.sqlite_workbook import read_only_database


PARAMETER_TABLES = ("PAR_BOOL", "PAR_INT", "MACH_DETAILS")


@dataclass(frozen=True)
class ParameterDifference:
    table: str
    index: object
    description: str
    unit: str
    stored_value: object
    actual_value: object
    global_variable: str


def normalize_bool(value):
    text = str(value).strip().upper()
    return {"1": "TRUE", "0": "FALSE"}.get(text, text)


def same_value(table, stored, actual):
    """Confronta il valore del DB con quello letto (ricetta o OPC UA)."""
    if table == "PAR_BOOL":
        return normalize_bool(stored) == normalize_bool(actual)
    if table == "MACH_DETAILS":
        # factory_value è TEXT: confronto come testo (vale anche per Serial_ID DINT).
        return ("" if stored is None else str(stored).strip()) == ("" if actual is None else str(actual).strip())
    return stored == actual


def leggi_valori_db(db_path):
    """{tabella: [(n, factory_value, description, unit, global_variable), ...]}"""
    parameters = {}
    with closing(read_only_database(db_path)) as db, db:
        db.execute("BEGIN")
        for table in PARAMETER_TABLES:
            columns = {row[1].lower() for row in db.execute(f"PRAGMA table_info({table})")}
            if not columns:
                parameters[table] = []
                continue
            global_column = "global_variable" if "global_variable" in columns else "''"
            unit_column = "measurment_unit" if table == "PAR_INT" and "measurment_unit" in columns else "''"
            parameters[table] = db.execute(
                f"SELECT n, factory_value, description, {unit_column}, {global_column} FROM {table} ORDER BY n"
            ).fetchall()
    return parameters


def scrivi_valori(db_path, modifiche):
    with closing(sqlite3.connect(db_path)) as db, db:
        for table, key, value in modifiche:
            db.execute(f"UPDATE {table} SET factory_value = ? WHERE n = ?", (value, key))
