import pandas as pd
import sqlite3
import re
from tkinter import filedialog, messagebox
from Modules.HMI_Text.copy_values import process_csv_same_lang, process_csv_events  # emoji-free version

def scegli_file_csv():
    return filedialog.askopenfilename(
        title="Seleziona il file CSV",
        filetypes=[("File CSV", "*.csv"), ("Tutti i file", "*.*")]
    )


def analizza_caratteri_a_capo(db_path):
    """Righe di PAR_BOOL/PAR_INT con "a capo" in global_variable: ritorna le righe del resoconto."""
    righe = ["Verifica caratteri a capo nel database:"]
    totali = 0
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        for tabella in ["PAR_BOOL", "PAR_INT"]:
            for rowid, gv in cursor.execute(f"SELECT rowid, global_variable FROM {tabella}"):
                if not isinstance(gv, str):
                    continue
                cleaned = gv.replace('\n', '').replace('\r', '')
                if gv != cleaned:
                    totali += 1
                    righe.append(f" - {tabella} [row {rowid}] {gv!r} → {cleaned!r}")
    finally:
        conn.close()
    if totali == 0:
        righe.append("Nessun carattere a capo trovato nelle tabelle.")
    else:
        righe.append(f"Totale righe da correggere: {totali}")
    return righe


def aggiorna_testi_hmi(db_path, csv_file):
    """Copia i testi dal database nel CSV esportato da CODESYS e salva <nome>_modificato.csv.

    Ritorna (percorso del file scritto, resoconto della verifica "a capo", avvisi).
    """
    # Analizza il database prima di proseguire
    resoconto = analizza_caratteri_a_capo(db_path)
    avvisi = []

    # Carica il CSV
    df_csv = pd.read_csv(csv_file, encoding="utf-16", sep="\t", dtype=str)
    conn = sqlite3.connect(db_path)
    try:
        process_csv_same_lang(df_csv, conn, "PAR_BOOL",    "description",      "TextParamDescriptionBool", avvisi)
        process_csv_same_lang(df_csv, conn, "PAR_INT",     "description",      "TextParamDescriptionInt", avvisi)
        process_csv_same_lang(df_csv, conn, "PAR_INT",     "measurment_unit",  "TextParamUniMeasureInt", avvisi)
        process_csv_events( df_csv, conn, "ALARMS",         "eng", "ita",       "TextAlarm", avvisi)
        process_csv_events( df_csv, conn, "WARNINGS",       "eng", "ita",       "TextWarning", avvisi)
    finally:
        conn.close()

    output_file_name = csv_file.replace(".csv", "_modificato.csv")

    # Rimuove \n e \r da tutte le stringhe del DataFrame
    df_csv = df_csv.applymap(lambda x: re.sub(r'[\r\n]+', '', x) if isinstance(x, str) else x)

    # Scrive il file con escapechar per evitare errori futuri
    df_csv.to_csv(
        output_file_name,
        index=False,
        encoding="utf-16",
        sep="\t",
        quoting=3,           # csv.QUOTE_NONE
        lineterminator="\r\n",
        escapechar="\\"
    )
    return output_file_name, resoconto, avvisi


def replace_text(db_path):
    """Versione con finestre di dialogo (vecchia home)."""
    csv_file = scegli_file_csv()
    if not csv_file:
        messagebox.showwarning("Attenzione", "Nessun file CSV selezionato.")
        return
    output_file_name, resoconto, avvisi = aggiorna_testi_hmi(db_path, csv_file)
    print("\n".join(resoconto + avvisi))
    messagebox.showinfo("Completato", f"File aggiornato salvato:\n{output_file_name}")
