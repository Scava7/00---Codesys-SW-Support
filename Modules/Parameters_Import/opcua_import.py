import asyncio
import re
import subprocess
from collections import Counter
from contextlib import closing
from dataclasses import dataclass

from Modules.DB_Excel.sqlite_workbook import open_existing_database, read_only_database

from .db_access import ParameterDifference, same_value


IP_ADDRESS = "192.168.10.30"
ENDPOINT = f"opc.tcp://{IP_ADDRESS}:4840"
NAMESPACE_URI = "CODESYSSPV3/3S/IecVarAccess"
NODE_PREFIX = '|var|ecomatDisplay/7"/Basic.Application.'
BATCH_SIZE = 32
SPARE_NAMES = {"x_spare", "i_spare", "di_spare", "r_spare", "s_spare"}
PARAMETER_TABLES = {"PAR_BOOL": "''", "PAR_INT": "measurment_unit", "MACH_DETAILS": "''"}


class OpcUaImportError(Exception):
    pass


@dataclass(frozen=True)
class Parameter:
    table: str
    index: int
    description: str
    unit: str
    stored_value: object
    global_variable: str

    @property
    def key(self):
        return self.table, self.index

    @property
    def label(self):
        return f"{self.table}[{self.index}] · {self.global_variable}"


@dataclass
class Comparison:
    differences: list
    unread: list
    compared: int
    originals: dict


def ping_machine(ip_address):
    try:
        result = subprocess.run(
            ["ping.exe", "-4", "-n", "2", "-w", "1000", ip_address],
            capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return False
    except OSError as error:
        raise OpcUaImportError(f"Impossibile eseguire il ping a {ip_address}: {error}") from error
    # Windows può restituire exit code 0 anche per un ICMP «destinazione irraggiungibile».
    return result.returncode == 0 and bool(re.search(rb"\bTTL\s*=\s*\d+", result.stdout, re.IGNORECASE))


def load_parameters(db_path):
    parameters, unread = [], []
    with closing(read_only_database(db_path)) as db, db:
        db.execute("BEGIN")
        for table, unit_column in PARAMETER_TABLES.items():
            rows = db.execute(
                f"SELECT n, description, {unit_column}, factory_value, global_variable FROM {table} ORDER BY n"
            ).fetchall()
            occurrences = Counter(row[0] for row in rows)
            for index, description, unit, value, variable in rows:
                if not isinstance(variable, str) or not variable.strip():
                    if table == "MACH_DETAILS":
                        unread.append(f"{table}[{index}] · global_variable mancante nel database")
                    continue
                if variable.strip().lower() in SPARE_NAMES:
                    continue
                param = Parameter(table, index, description or "", unit or "", value, variable)
                if index is None or occurrences[index] != 1:
                    unread.append(f"{param.label} · indice n assente o duplicato nel database")
                else:
                    parameters.append(param)
    return parameters, unread


async def read_values(parameters):
    try:
        from asyncua import Client, ua
    except ImportError as error:
        raise OpcUaImportError("La libreria OPC UA non è disponibile. Installa le dipendenze del progetto.") from error

    async def read_batch(client, nodes):
        try:
            return await client.read_attributes(nodes, ua.AttributeIds.Value)
        except ua.uaerrors.BadTooManyOperations:
            if len(nodes) == 1:
                raise
            middle = len(nodes) // 2
            return await read_batch(client, nodes[:middle]) + await read_batch(client, nodes[middle:])

    try:
        async with asyncio.timeout(30), Client(ENDPOINT, timeout=4) as client:
            try:
                namespace = await client.get_namespace_index(NAMESPACE_URI)
            except ValueError as error:
                raise OpcUaImportError(f"Il server non pubblica il namespace {NAMESPACE_URI}.") from error
            nodes = [client.get_node(ua.NodeId(NODE_PREFIX + param.global_variable.strip(), namespace))
                     for param in parameters]
            values = []
            for start in range(0, len(nodes), BATCH_SIZE):
                batch = nodes[start:start + BATCH_SIZE]
                result = await read_batch(client, batch)
                if len(result) != len(batch):
                    raise OpcUaImportError("Il server ha restituito un numero inatteso di valori.")
                values.extend(result)
            return values
    except TimeoutError as error:
        raise OpcUaImportError(f"Risposta OPC UA scaduta per {ENDPOINT}.") from error
    except (OSError, ua.UaError) as error:
        raise OpcUaImportError(f"Errore OPC UA su {ENDPOINT}: {error}") from error


def read_parameter_value(parameter, data_value):
    status = data_value.StatusCode
    if status is not None and not status.is_good():
        if status.name == "BadNodeIdUnknown":
            raise ValueError("tag non trovata sul PLC")
        raise ValueError(f"qualità OPC UA {status.name}")
    value = data_value.Value.Value if data_value.Value is not None else None
    if parameter.table == "PAR_BOOL" and isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if parameter.table == "PAR_INT" and type(value) is int and -(2**63) <= value < 2**63:
        return value
    # MACH_DETAILS: Customer_Name/Model sono STRING, Serial_ID è DINT; nel DB factory_value è TEXT.
    if parameter.table == "MACH_DETAILS" and isinstance(value, str):
        return value
    if parameter.table == "MACH_DETAILS" and type(value) is int:
        return str(value)
    kind = data_value.Value.VariantType.name if data_value.Value is not None else "Null"
    raise ValueError(f"valore OPC UA di tipo {kind} non compatibile con {parameter.table}")


def same_as_database(parameter, value):
    return same_value(parameter.table, parameter.stored_value, value)


def compare_opcua_parameters(db_path):
    if not ping_machine(IP_ADDRESS):
        raise OpcUaImportError(f"{IP_ADDRESS} non risponde al ping. Importazione interrotta.")

    parameters, unread = load_parameters(db_path)
    values = asyncio.run(read_values(parameters)) if parameters else []
    differences, originals = [], {}
    compared = 0
    for parameter, data_value in zip(parameters, values, strict=True):
        try:
            value = read_parameter_value(parameter, data_value)
        except ValueError as error:
            unread.append(f"{parameter.label} · {error}")
            continue
        compared += 1
        if not same_as_database(parameter, value):
            differences.append(ParameterDifference(
                parameter.table, parameter.index, parameter.description, parameter.unit,
                parameter.stored_value, value, parameter.global_variable,
            ))
            originals[parameter.key] = parameter
    return Comparison(differences, unread, compared, originals)


def apply_opcua_changes(db_path, changes, originals):
    with closing(open_existing_database(db_path, read_only=False)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for table, index, value in changes:
            expected = originals[table, index]
            update = db.execute(
                f"UPDATE {expected.table} SET factory_value = ? WHERE n = ? "
                "AND global_variable COLLATE BINARY IS ? AND factory_value COLLATE BINARY IS ? "
                f"AND (SELECT count(*) FROM {expected.table} WHERE n = ?) = 1",
                (value, index, expected.global_variable, expected.stored_value, index),
            )
            if update.rowcount != 1:
                raise OpcUaImportError(f"{expected.label} è cambiato durante il confronto. Ripeti la lettura.")
