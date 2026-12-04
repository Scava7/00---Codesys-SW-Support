import base64
import math
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


SCHEMA_SHEET = "_SCHEMA_SQLITE"
SCHEMA_VERSION = ("CODESYS_SQLITE_SCHEMA", 1)
SCHEMA_HEADER = ("type", "name", "table", "sql")
EMPTY_TEXT = "[[TESTO_VUOTO]]"
OBJECT_TYPES = ("table", "index", "view", "trigger")
GROUP_COLORS = (
    "FFCCCC", "FFE5CC", "FFFFCC", "E5FFCC", "CCFFE5",
    "CCFFFF", "CCE5FF", "CCCCFF", "E5CCFF", "FFCCFF",
)


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def open_existing_database(path, *, read_only):
    uri = Path(path).resolve().as_uri()
    if uri.startswith("file://") and not uri.startswith("file:///"):
        # Keep the UNC host in the path so SQLite sees an empty URI authority.
        uri = "file:////" + uri.removeprefix("file://")
    mode = "ro" if read_only else "rw"
    return sqlite3.connect(f"{uri}?mode={mode}", uri=True)


def read_only_database(path):
    return open_existing_database(path, read_only=True)


@contextmanager
def temporary_destination(destination):
    target = Path(destination)
    with NamedTemporaryFile(dir=target.parent, suffix=target.suffix, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        if target.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
            if any(Path(f"{target}{suffix}").exists() for suffix in ("-journal", "-wal", "-shm")):
                raise ValueError(f"Il database di destinazione è in uso: {target.name}.")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def encode_value(value):
    if isinstance(value, str):
        if value == "":
            return EMPTY_TEXT
        return "[" + value if value.startswith("[[") else value
    if isinstance(value, int) and abs(value) >= 10**15:
        return f"[[INT:{value}]]"
    if isinstance(value, float) and (not math.isfinite(value) or float(f"{value:.15g}") != value):
        return f"[[REAL:{value.hex()}]]"
    if isinstance(value, bytes):
        return "[[BLOB:" + base64.b64encode(value).decode("ascii") + "]]"
    return value


def decode_value(value):
    if not isinstance(value, str):
        return value
    if value == EMPTY_TEXT:
        return ""
    if value.startswith("[[["):
        return value[1:]
    if value.endswith("]]"):
        for prefix, parser in (("[[INT:", int), ("[[REAL:", float.fromhex),
                               ("[[BLOB:", base64.b64decode)):
            if value.startswith(prefix):
                return parser(value[len(prefix):-2])
    return value


def write_value(cell, value):
    if isinstance(value, str):
        if len(value.encode("utf-16-le")) > 2 * 32767:
            raise ValueError(f"{cell.parent.title}!{cell.coordinate}: testo troppo lungo per Excel.")
        cell.value = value
        cell.data_type = "s"
    else:
        cell.value = value


def export_workbook(db_path, xlsx_path):
    workbook = Workbook()
    workbook.remove(workbook.active)
    with closing(read_only_database(db_path)) as db:
        db.execute("BEGIN")
        schema = db.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL ORDER BY rowid"
        ).fetchall()
        table_names = [name for kind, name, _, _ in schema if kind == "table"]
        if len({name.casefold() for name in [SCHEMA_SHEET, *table_names]}) != len(table_names) + 1:
            raise ValueError("Il database contiene nomi di tabella incompatibili con i fogli Excel.")
        sequence = []
        if db.execute("SELECT 1 FROM sqlite_schema WHERE name='sqlite_sequence'").fetchone():
            sequence = db.execute("SELECT name, seq FROM sqlite_sequence").fetchall()

        for name in table_names:
            if len(name) > 31:
                raise ValueError(f"Nome di tabella troppo lungo per Excel: {name}.")
            sheet = workbook.create_sheet(name)
            columns = [column for column in db.execute(f"PRAGMA table_xinfo({identifier(name)})")
                       if not column[6]]
            headers = [column[1] for column in columns]
            for position, column in enumerate(columns, 1):
                write_value(sheet.cell(1, position), column[1])
                if any(type_name in column[2].upper() for type_name in ("CHAR", "CLOB", "TEXT")):
                    sheet.column_dimensions[get_column_letter(position)].number_format = "@"
            fields = ", ".join(map(identifier, headers))
            groups = {}
            group_index = headers.index("group") if "group" in headers else None
            for row_number, values in enumerate(db.execute(f"SELECT {fields} FROM {identifier(name)}"), 2):
                fill = None
                if group_index is not None:
                    group = values[group_index]
                    if group not in groups:
                        color = GROUP_COLORS[len(groups) % len(GROUP_COLORS)]
                        groups[group] = PatternFill("solid", fgColor=color)
                    fill = groups[group]
                for position, value in enumerate(values, 1):
                    cell = sheet.cell(row_number, position)
                    write_value(cell, encode_value(value))
                    if fill:
                        cell.fill = fill

    schema_sheet = workbook.create_sheet(SCHEMA_SHEET)
    schema_sheet.append(SCHEMA_VERSION)
    schema_sheet.append(SCHEMA_HEADER)
    sequence_rows = [("sequence", name, name, encode_value(seq)) for name, seq in sequence]
    for row_number, values in enumerate(schema + sequence_rows, 3):
        for position, value in enumerate(values, 1):
            write_value(schema_sheet.cell(row_number, position), value)
    for cell in schema_sheet[2]:
        cell.font = Font(bold=True)
    for column, width in zip("ABCD", (14, 43, 26, 110)):
        schema_sheet.column_dimensions[column].width = width
    schema_sheet.freeze_panes = "A3"
    schema_sheet["F1"] = "Una cella vuota rappresenta NULL. [[TESTO_VUOTO]] rappresenta una stringa vuota."
    with temporary_destination(xlsx_path) as temporary:
        workbook.save(temporary)


def create_object(db, kind, name, table, sql):
    operation = {
        "table": sqlite3.SQLITE_CREATE_TABLE,
        "index": sqlite3.SQLITE_CREATE_INDEX,
        "view": sqlite3.SQLITE_CREATE_VIEW,
        "trigger": sqlite3.SQLITE_CREATE_TRIGGER,
    }[kind]
    seen = False

    def authorize(action, first, second, database, trigger):
        nonlocal seen
        if action == operation and first == name and database == "main":
            if kind not in {"index", "trigger"} or second == table:
                seen = True
                return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and database == "main":
            if first == "sqlite_master" or (kind in {"table", "index"} and first == table):
                return sqlite3.SQLITE_OK
        if action in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE}:
            if database == "main" and first == "sqlite_master":
                return sqlite3.SQLITE_OK
        if kind == "table" and action == sqlite3.SQLITE_CREATE_TABLE and first == "sqlite_sequence":
            return sqlite3.SQLITE_OK
        if kind == "table" and action == sqlite3.SQLITE_CREATE_INDEX and second == table:
            if first.startswith("sqlite_autoindex_"):
                return sqlite3.SQLITE_OK
        if kind == "index" and action == sqlite3.SQLITE_REINDEX and first == name:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and kind in {"table", "index"} and second != "load_extension":
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    db.set_authorizer(authorize)
    try:
        db.execute(sql)
    except sqlite3.Error as error:
        raise ValueError(f"{SCHEMA_SHEET}, {name}: {error}") from error
    finally:
        db.set_authorizer(None)
    if not seen or db.execute(
        "SELECT 1 FROM sqlite_schema WHERE type=? AND name=? AND tbl_name=?",
        (kind, name, table),
    ).fetchone() is None:
        raise ValueError(f"Definizione SQLite incoerente per {name}.")


def import_table(db, sheet):
    name = sheet.title
    columns = {column[1]: column for column in db.execute(f"PRAGMA table_xinfo({identifier(name)})")
               if not column[6]}
    rows = sheet.iter_rows()
    header = tuple(cell.value for cell in next(rows, ()))
    while header and header[-1] is None:
        header = header[:-1]
    if len(header) != len(columns) or set(header) != columns.keys():
        raise ValueError(f"{name}: le intestazioni non corrispondono allo schema SQLite.")
    for row_number, row in enumerate(rows, 2):
        if all(cell.value is None for cell in row):
            continue
        if any(cell.value is not None for cell in row[len(header):]):
            raise ValueError(f"{name}, riga {row_number}: valori oltre le colonne dello schema.")
        values = {}
        try:
            for column, cell in zip(header, row):
                if cell.data_type in {"e", "f"}:
                    raise ValueError(f"{column}: inserisci un valore al posto della formula o dell'errore Excel.")
                value = decode_value(cell.value)
                _, _, declared_type, required, default, _, _ = columns[column]
                if value is None and required:
                    if default is not None:
                        continue
                    raise ValueError(f"{column}: valore obbligatorio.")
                if name == "PAR_BOOL" and column == "factory_value" and isinstance(value, bool):
                    value = "TRUE" if value else "FALSE"
                if any(type_name in declared_type.upper() for type_name in ("CHAR", "CLOB", "TEXT")):
                    if value is not None and not isinstance(value, (str, bytes)):
                        value = str(value)
                values[column] = value
            if values:
                fields = ", ".join(map(identifier, values))
                placeholders = ", ".join("?" for _ in values)
                db.execute(f"INSERT INTO {identifier(name)} ({fields}) VALUES ({placeholders})", tuple(values.values()))
            else:
                db.execute(f"INSERT INTO {identifier(name)} DEFAULT VALUES")
        except (sqlite3.Error, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"{name}, riga {row_number}: {error}") from error


def import_workbook(workbook, db_path):
    rows = iter(workbook[SCHEMA_SHEET].iter_rows(max_col=4, values_only=True))
    if next(rows, ())[:2] != SCHEMA_VERSION or next(rows, ()) != SCHEMA_HEADER:
        raise ValueError(f"Formato del foglio {SCHEMA_SHEET} non riconosciuto.")
    objects = {kind: [] for kind in (*OBJECT_TYPES, "sequence")}
    for row_number, (kind, name, table, sql) in enumerate(rows, 3):
        if (kind, name, table, sql) == (None, None, None, None):
            continue
        if kind not in objects or not all(isinstance(value, str) and value for value in (name, table)):
            raise ValueError(f"{SCHEMA_SHEET}, riga {row_number}: definizione non valida.")
        if kind != "sequence" and (not isinstance(sql, str) or not sql.strip()):
            raise ValueError(f"{SCHEMA_SHEET}, riga {row_number}: istruzione SQL mancante.")
        objects[kind].append((name, table, sql))
    table_names = [name for name, _, _ in objects["table"]]
    sheets = set(workbook.sheetnames) - {SCHEMA_SHEET}
    if len(table_names) != len(sheets) or set(table_names) != sheets:
        raise ValueError(f"I fogli dati non corrispondono alle tabelle in {SCHEMA_SHEET}.")

    with temporary_destination(db_path) as temporary, closing(sqlite3.connect(temporary)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        with db:
            db.execute("BEGIN")
            db.execute("PRAGMA defer_foreign_keys=ON")
            for kind in ("table", "index"):
                for name, table, sql in objects[kind]:
                    create_object(db, kind, name, table, sql)
            for name in table_names:
                import_table(db, workbook[name])
            for name, _, encoded_seq in objects["sequence"]:
                seq = decode_value(encoded_seq)
                if name not in table_names or not isinstance(seq, int):
                    raise ValueError(f"Sequenza SQLite non valida per {name}.")
                updated = db.execute("UPDATE sqlite_sequence SET seq=max(seq, ?) WHERE name=?",
                                     (seq, name))
                if updated.rowcount == 0:
                    db.execute("INSERT INTO sqlite_sequence(name, seq) VALUES (?, ?)", (name, seq))
            for kind in ("view", "trigger"):
                for name, table, sql in objects[kind]:
                    create_object(db, kind, name, table, sql)
            violation = db.execute("PRAGMA foreign_key_check").fetchone()
            if violation:
                table, rowid, parent, _ = violation
                raise ValueError(f"{table}, riga SQLite {rowid}: riferimento mancante in {parent}.")
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Il database ricreato non supera il controllo di integrità SQLite.")
