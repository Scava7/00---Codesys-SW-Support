import os
import re
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime

import pandas as pd

from Modules.TXT_Generator.Text_blocks.fb_actual_parameters import actual_par_block_new
from Modules.TXT_Generator.Text_blocks.fb_default_parameters import default_parameters_block
from Modules.TXT_Generator.Text_blocks.fb_hmi_cmd_blocks import hmi_cmd_blocks
from Modules.TXT_Generator.Text_blocks.fb_sts_block import sts_blocks
from Modules.TXT_Generator.constants import EXPORT_HEADER, PLC


def to_st_string(val: str) -> str:
    """Rende sicura una stringa per Structured Text (apici raddoppiati).
    'N/D' o None → stringa vuota ''.
    """
    if val is None:
        return "''"
    s = str(val)
    if s.strip().upper() == "N/D":
        return "''"
    return "'" + s.replace("'", "''") + "'"


def read_machine_id(conn):
    fields = (("Customer name", "str"), ("Machine model", "str"), ("Serial number", "dint"))
    try:
        rows = conn.execute(
            "SELECT description, factory_value, global_variable FROM MACH_DETAILS WHERE description IN (?, ?, ?)",
            tuple(description for description, _ in fields),
        ).fetchall()
    except sqlite3.Error as error:
        raise ValueError(f"Impossibile leggere i dati macchina da MACH_DETAILS. {error}") from error

    details = {}
    for description, value, tag in rows:
        if description in details:
            raise ValueError(f"MACH_DETAILS contiene più righe per «{description}».")
        details[description] = (value, tag)

    for description, kind in fields:
        if description not in details:
            raise ValueError(f"Manca la riga «{description}» in MACH_DETAILS.")
        value, raw_tag = details[description]
        tag = raw_tag.strip() if isinstance(raw_tag, str) else ""
        if not tag:
            raise ValueError(f"Manca global_variable in MACH_DETAILS per «{description}».")
        if any(character in tag for character in "\r\n;:/'\"()"):
            raise ValueError(f"global_variable non valida in MACH_DETAILS per «{description}».")

        if kind == "str":
            literal = to_st_string(value)
        else:
            literal = str(value).strip()
            if not re.fullmatch(r"[+-]?[0-9]+", literal):
                raise ValueError(f"Il factory_value di «{description}» in MACH_DETAILS deve essere un numero intero.")
        yield description, value, tag, kind, literal



def path_to_file(path_db, device):
    # nome_file = os.path.splitext(os.path.basename(path_db))[0] + f"_{device}.txt"

    # === ESTRAGGO NOME FILE BASE ===
    base_name = os.path.splitext(os.path.basename(path_db))[0]

    # === DATA E ORA ATTUALI ===
    now = datetime.now()
    timestamp = now.strftime("%y%m%d_%H%M")  # es: "250617_0930"

    # === MODIFICA DEGLI ULTIMI 11 CARATTERI ===
    if len(base_name) >= 11:
        new_base = base_name[:-11] + timestamp
    else:
        new_base = base_name + "_" + timestamp  # fallback in caso sia troppo corto

    # === COSTRUZIONE NOME FILE ===
    file_name = f"{new_base}_{device}.txt"

    return file_name


def genera_file_txt(db_path, sts_tables, par_tables, hmi_cmd_tables, device, path_db, output_dir=None, mach_details=None):
    # === INTESTAZIONE FILE ===
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    nome_db = os.path.basename(db_path)

    with closing(sqlite3.connect(db_path)) as conn:
        details = list(read_machine_id(conn))
        contenuto = [
            EXPORT_HEADER,
            f"//Generated: {now}",
            f"//Source database: {nome_db}",
            *(f"//{description}: {value if value is not None else 'N/D'}"
              for description, value, _, _, _ in details),
            f"//Device: {device}",
            "//" * 50,
        ]
        tag_width = max(len(tag) for _, _, tag, _, _ in details)
        literal_width = max(len(literal) for _, _, _, _, literal in details)
        contenuto.extend(
            f"(*Machine ID details*)    {tag:<{tag_width}} := "
            f"{literal + ';':<{literal_width + 1}}    // [{kind}] {description}"
            for description, _, tag, kind, literal in details
        )

        # write the default parameters block only on PLC file
        if device == PLC:
            for nome_tabella, header_label in par_tables:
                df_par_bool = pd.read_sql_query(f"SELECT * FROM {nome_tabella}", conn)
                blocco_default_par_bool = default_parameters_block(df_par_bool, header_label)
                contenuto.extend(blocco_default_par_bool)

        # write the actual parameters block on both file (PLC and HMI)
        for nome_tabella, header_label in par_tables:
            df = pd.read_sql_query(f"SELECT * FROM {nome_tabella}", conn)
            act_par_block = actual_par_block_new(df, header_label)
            contenuto.extend(act_par_block)

        # write the status block on both file (PLC and HMI)
        for nome_tabella, header_label in sts_tables:
            df = pd.read_sql_query(f"SELECT * FROM {nome_tabella}", conn)
            blocco_status = sts_blocks(df, header_label, device)
            contenuto.extend(blocco_status)

        # write the hmi cmd block on both file (PLC and HMI)
        for nome_tabella, header_label in hmi_cmd_tables:
            df = pd.read_sql_query(f"SELECT * FROM {nome_tabella}", conn)
            blocco_status = hmi_cmd_blocks(df, header_label, device)
            contenuto.extend(blocco_status)

    # insert HERE the function to generate the file name
    if output_dir:
        output_path = os.path.join(output_dir, path_to_file(path_db, device))
    else:
        output_path = path_to_file(path_db, device)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(contenuto))

    print(f"[OK] File generato: {output_path}")
    # messagebox.showinfo("Successo", f"File generato:\n{output_path}")

    return output_path


def open_generated_files(file_paths):
    file_paths = [file_path.replace("/", "\\") for file_path in file_paths]  # <-- forza backslash
    npp_path = r"C:\Program Files\Notepad++\notepad++.exe"

    for file_path in file_paths:
        # Prima prova con Notepad++
        if os.path.exists(npp_path):
            subprocess.Popen([npp_path, file_path])
        else:
            print("Notepad++ non trovato, uso Notepad.")
            subprocess.Popen(["notepad.exe", file_path])
