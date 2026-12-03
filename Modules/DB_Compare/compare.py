import re
import sqlite3
import struct
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from Modules.DB_Excel.sqlite_workbook import identifier, read_only_database


MISSING = object()
SQL_TOKEN = re.compile(
    r"""--[^\r\n]*|/\*[\s\S]*?\*/|'(?:''|[^'])*'|"(?:""|[^"])*"|`(?:``|[^`])*`|"""
    r"""\[[^\]]*\]|\w+|->>|->|==|!=|<>|<=|>=|\|\||<<|>>|\S"""
)
SCHEMA_QUERY = (
    "SELECT type, name, tbl_name, sql FROM sqlite_schema "
    "WHERE substr(name, 1, 7) <> 'sqlite_' ORDER BY type, name"
)


@dataclass
class TableDifference:
    name: str
    counts: tuple
    key: tuple
    added: list
    removed: list
    modified: list
    read_order_changed: bool


def sql_tokens(sql):
    if sql is None:
        return None
    return tuple(token.lower() if token.isascii() and token.isidentifier() else token
                 for token in SQL_TOKEN.findall(sql) if not token.startswith(("--", "/*")))


def schema_objects(db):
    return {(kind, name): (table, sql) for kind, name, table, sql in db.execute(SCHEMA_QUERY)}


def compare_schema(main, other):
    result = []
    for kind, name in sorted(main.keys() | other.keys()):
        left = main.get((kind, name))
        right = other.get((kind, name))
        if left is None or right is None or left[0] != right[0] or sql_tokens(left[1]) != sql_tokens(right[1]):
            result.append((kind, name, left, right))
    return result


def load_table(db, table):
    definition = db.execute(f"PRAGMA table_xinfo({identifier(table)})").fetchall()
    columns = [column[1] for column in definition if column[6] != 1]
    pk = tuple(column[1] for column in sorted(definition, key=lambda row: row[5]) if column[5])
    fields = ", ".join(map(identifier, columns))
    query = f"SELECT {fields} FROM {identifier(table)} NOT INDEXED"
    return pk, [dict(zip(columns, row)) for row in db.execute(query)]


def index_rows(rows, columns):
    indexed = {}
    for row in rows:
        key = tuple(row.get(column) for column in columns)
        if None in key or key in indexed:
            return None
        indexed[key] = row
    return indexed


def typed(value):
    return type(value), struct.pack(">d", value) if isinstance(value, float) else value


def unmatched_rows(rows, other_rows, columns):
    def row_signature(row):
        return tuple(typed(row.get(column, MISSING)) for column in columns)

    remaining = Counter(map(row_signature, other_rows))
    result = []
    for row in rows:
        signature = row_signature(row)
        if remaining[signature]:
            remaining[signature] -= 1
        else:
            result.append(row)
    return result


def compare_table(main, other, name):
    left_pk, left_rows = load_table(main, name)
    right_pk, right_rows = load_table(other, name)
    counts = len(left_rows), len(right_rows)
    candidates = [left_pk] if left_pk and set(left_pk) == set(right_pk) else []
    candidates.extend([("n",), ("tag_ID",)])
    for key in dict.fromkeys(candidates):
        left, right = index_rows(left_rows, key), index_rows(right_rows, key)
        if left is None or right is None:
            continue
        modified = []
        for row_key, old in left.items():
            if row_key not in right:
                continue
            new = right[row_key]
            changes = []
            for column in dict.fromkeys((*old, *new)):
                before, after = old.get(column, MISSING), new.get(column, MISSING)
                if typed(before) != typed(after):
                    changes.append((column, before, after))
            if changes:
                modified.append((row_key, changes))
        removed = [row for row_key, row in left.items() if row_key not in right]
        added = [row for row_key, row in right.items() if row_key not in left]
        read_order_changed = [k for k in left if k in right] != [k for k in right if k in left]
        return TableDifference(name, counts, key, added, removed, modified, read_order_changed)

    columns = tuple(dict.fromkeys((*next(iter(left_rows), {}), *next(iter(right_rows), {}))))
    return TableDifference(
        name, counts, (), unmatched_rows(right_rows, left_rows, columns),
        unmatched_rows(left_rows, right_rows, columns), [], False,
    )


def metadata(db, path):
    fields = {
        "Dimensione file (byte)": Path(path).stat().st_size,
        "Integrità SQLite": "\n".join(row[0] for row in db.execute("PRAGMA integrity_check")),
    }
    for setting, label in (
        ("page_size", "Dimensione pagina (byte)"), ("page_count", "Pagine totali"),
        ("freelist_count", "Pagine libere"), ("encoding", "Codifica testo"),
        ("user_version", "Versione applicativa (user_version)"), ("application_id", "Application ID"),
    ):
        fields[label] = db.execute(f"PRAGMA {setting}").fetchone()[0]
    fields["Pagine usate"] = fields["Pagine totali"] - fields["Pagine libere"]
    try:
        checks = db.execute("PRAGMA foreign_key_check").fetchall()
        fields["Violazioni chiavi esterne"] = checks or 0
    except sqlite3.DatabaseError as error:
        fields["Violazioni chiavi esterne"] = str(error)
    if db.execute("SELECT 1 FROM sqlite_schema WHERE name = 'sqlite_sequence'").fetchone():
        fields["Sequenze AUTOINCREMENT"] = db.execute("SELECT name, seq FROM sqlite_sequence ORDER BY name").fetchall()
    return fields


def compare_databases(main_path, other_path):
    with closing(read_only_database(main_path)) as main, closing(read_only_database(other_path)) as other:
        for db in (main, other):
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
        main_schema, other_schema = schema_objects(main), schema_objects(other)
        main_tables = {name for kind, name in main_schema if kind == "table"}
        other_tables = {name for kind, name in other_schema if kind == "table"}
        tables = [compare_table(main, other, name) for name in sorted(main_tables & other_tables)]
        main_only = [(name, main.execute(f"SELECT count(*) FROM {identifier(name)}").fetchone()[0])
                     for name in sorted(main_tables - other_tables)]
        other_only = [(name, other.execute(f"SELECT count(*) FROM {identifier(name)}").fetchone()[0])
                      for name in sorted(other_tables - main_tables)]
        return {
            "tables": tables, "main_only": main_only, "other_only": other_only,
            "schema": compare_schema(main_schema, other_schema),
            "main_metadata": metadata(main, main_path), "other_metadata": metadata(other, other_path),
        }
