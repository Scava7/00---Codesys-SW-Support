import sqlite3
import sys
import tomllib
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from Modules.DB_Compare.compare import compare_schema, schema_objects, sql_tokens
from Modules.DB_Excel.sqlite_workbook import identifier, read_only_database


PROFILE_FILENAME = "database_validation.toml"
OBJECT_TYPES = {"table": "Tabella", "index": "Indice", "view": "Vista", "trigger": "Trigger"}


@dataclass(frozen=True)
class ValidationResult:
    profile: str
    issues: tuple[str, ...]
    completed: bool = True


def _read_configuration(path):
    with path.open("rb") as file:
        return tomllib.load(file)


def _load_configuration():
    bundled = Path(__file__).resolve().parents[2] / PROFILE_FILENAME
    if getattr(sys, "frozen", False):
        override = Path(sys.executable).resolve().with_name(PROFILE_FILENAME)
        try:
            return _read_configuration(override)
        except FileNotFoundError:
            pass
    return _read_configuration(bundled)


def _strings(value):
    return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)


def _schema_from_configuration(configuration):
    if type(configuration.get("format_version")) is not int or configuration["format_version"] != 1:
        raise ValueError("Format_version deve essere 1.")
    profile = configuration.get("profile")
    if not isinstance(profile, str) or not profile.strip():
        raise ValueError("Inserire il nome del profilo in 'profile'.")
    global_variables = configuration.get("global_variables")
    if not isinstance(global_variables, dict) or not _strings(global_variables.get("spare_names")):
        raise ValueError("Specificare 'spare_names' nella sezione [global_variables].")
    spare_names = [name.strip().lower() for name in global_variables["spare_names"]]
    spare_sql = ", ".join("'" + name.replace("'", "''") + "'" for name in dict.fromkeys(spare_names))
    spare_filter = f" AND LOWER(TRIM(global_variable)) NOT IN ({spare_sql})" if spare_sql else ""

    predicates = configuration.get("unique_indexes")
    if not isinstance(predicates, dict) or any(
        not isinstance(predicate, str) or not predicate.strip() for predicate in predicates.values()
    ):
        raise ValueError("Specificare le condizioni degli indici nella sezione [unique_indexes].")
    tables = configuration.get("tables")
    if not isinstance(tables, dict) or not tables:
        raise ValueError("Specificare almeno una tabella nella sezione [tables].")

    expected = {}
    for table, entry in tables.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{table}: la tabella deve avere una sezione dedicata.")
        columns, unique = entry.get("columns"), entry.get("unique")
        if not isinstance(columns, str) or not columns.strip() or not _strings(unique):
            raise ValueError(f"{table}: specificare 'columns' e 'unique'.")
        expected["table", table] = (table, f"CREATE TABLE {identifier(table)} ({columns.strip()})")
        for column in unique:
            if column not in predicates:
                raise ValueError(f"{table}: manca la condizione [unique_indexes] per {column}.")
            index = f"ux_{table}_{column}"
            where = predicates[column].replace("{spare_filter}", spare_filter)
            sql = (f"CREATE UNIQUE INDEX {identifier(index)} ON {identifier(table)}"
                   f"({identifier(column)}) WHERE {where}")
            expected["index", index] = (table, sql)
    return profile, expected, {name.casefold() for name in spare_names}


def _definition_tokens(sql):
    def unquote(token):
        if token.startswith(('"', "`", "[")) and token[1:-1].isascii() and token[1:-1].isidentifier():
            return token[1:-1].lower()
        return token

    return tuple(map(unquote, sql_tokens(sql) or ()))


def _schema_issues(expected, actual):
    for kind, name, reference, found in compare_schema(expected, actual):
        label = f"{OBJECT_TYPES.get(kind, kind)} {name}"
        if found is None:
            table, sql = reference
            if kind != "index" or ("table", table) in actual:
                yield f"{label} mancante.\nAtteso: {sql}"
        elif reference is None:
            attribute = "prevista" if kind in {"table", "view"} else "previsto"
            yield f"{label} non {attribute} dal profilo."
        elif reference[0] != found[0] or _definition_tokens(reference[1]) != _definition_tokens(found[1]):
            yield f"{label} con definizione diversa.\nAttesa: {reference[1]}\nTrovata: {found[1]}"


def _global_variable_issues(db, schema, spare_names):
    occurrences = defaultdict(list)
    for kind, table in schema:
        if kind != "table":
            continue
        columns = {row[1].casefold(): row[1] for row in db.execute(f"PRAGMA table_xinfo({identifier(table)})")}
        column = columns.get("global_variable")
        if column is None:
            continue
        key = columns.get("n")
        row_key = identifier(key) if key else "NULL"
        query = f"SELECT {row_key}, {identifier(column)} FROM {identifier(table)}"
        for position, (number, value) in enumerate(db.execute(query), start=1):
            if not isinstance(value, str):
                continue
            normalized = value.strip().casefold()
            if normalized and normalized not in spare_names:
                row = f"n={number}" if number is not None else f"riga {position}"
                occurrences[normalized].append((table, row, value))
    for rows in occurrences.values():
        if len(rows) > 1:
            positions = ", ".join(f"{table} ({row}, {value!r})" for table, row, value in rows)
            yield f"Global variable duplicata.\n{positions}"


def validate_database(path):
    try:
        profile, expected, spare_names = _schema_from_configuration(_load_configuration())
    except (OSError, ValueError) as error:
        return ValidationResult("", (f"Errore nel profilo {PROFILE_FILENAME}.\n{error}",), completed=False)

    issues = []
    try:
        with closing(read_only_database(path)) as db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("BEGIN")
            actual = schema_objects(db)
            issues.extend(_schema_issues(expected, actual))
            issues.extend(_global_variable_issues(db, actual, spare_names))
    except (OSError, ValueError, sqlite3.Error) as error:
        issues.append(f"Impossibile completare la lettura del database.\n{error}")
        return ValidationResult(profile, tuple(issues), completed=False)
    return ValidationResult(profile, tuple(issues))
