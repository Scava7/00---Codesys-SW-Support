import sqlite3
from contextlib import closing
from dataclasses import dataclass

from Modules.DB_Excel.sqlite_workbook import read_only_database


@dataclass(frozen=True)
class ParameterDifference:
    table: str
    index: object
    description: str
    unit: str
    stored_value: object
    actual_value: object
    global_variable: str


def leggi_valori_db(db_path):
    parameters = {}
    with closing(read_only_database(db_path)) as db, db:
        db.execute("BEGIN")
        for table in ("PAR_BOOL", "PAR_INT", "MACH_DETAILS"):
            columns = {row[1].lower() for row in db.execute(f"PRAGMA table_info({table})")}
            global_column = "global_variable" if "global_variable" in columns else "''"
            unit_column = "measurment_unit" if table == "PAR_INT" else "''"
            rows = db.execute(f"SELECT n, factory_value, description, {unit_column}, {global_column} FROM {table}")
            parameters[table] = {key: (value, description, unit, variable)
                                 for key, value, description, unit, variable in rows}
    return parameters


def scrivi_valori(db_path, modifiche):
    with closing(sqlite3.connect(db_path)) as db, db:
        for table, key, value in modifiche:
            db.execute(f"UPDATE {table} SET factory_value = ? WHERE n = ?", (value, key))
