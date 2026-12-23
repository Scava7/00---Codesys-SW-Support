import sqlite3
from html import escape
from pathlib import Path
from tkinter import filedialog, messagebox

from Modules.DB_Excel.sqlite_workbook import temporary_destination

from .compare import MISSING, compare_databases


STYLE = """
body{margin:0;background:#f4f6f7;color:#17262e;font:16px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:2rem 1rem 4rem}
h1{margin-top:0}h2{margin-top:2rem}h3{margin-bottom:.55rem}
a{color:#174c71}nav{display:flex;gap:1rem;flex-wrap:wrap;margin:1.5rem 0}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.45rem 1rem}dd{margin:0;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;background:white}
th,td{text-align:left;vertical-align:top;padding:.45rem .65rem;border-bottom:1px solid #dfe6e8;overflow-wrap:anywhere}
th{background:#e8eff1}tr.changed td{background:#fff4db}
details{background:white;border:1px solid #d4dfe2;border-radius:.35rem;padding:.65rem .85rem;margin:.75rem 0}
summary{cursor:pointer;font-weight:650}summary:focus-visible,a:focus-visible{outline:2px solid #174c71}
pre,code{font:0.9rem/1.5 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
pre{background:#f4f6f7;margin:0;padding:.6rem}caption{text-align:left;font-weight:bold}
.notice{border-left:4px solid #a56012;background:#fff4db;padding:.55rem .85rem}
.sql{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,25rem),1fr));gap:1rem}
@media print{body{background:white}main{padding:0}nav{display:none}}
"""

OBJECT_NAMES = {"table": "Tabella", "index": "Indice", "view": "Vista", "trigger": "Trigger"}


def html_text(value):
    return escape(str(value))


def format_value(value):
    if value is MISSING:
        return "Colonna assente"
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return f"BLOB {value.hex().upper()}"
    types = {str: "TEXT", int: "INTEGER", float: "REAL"}
    return f"{types[type(value)]} {value!r}"


def html_table(headers, rows, highlight=None):
    head = "".join(f"<th scope='col'>{html_text(header)}</th>" for header in headers)
    body = []
    for row in rows:
        attr = " class='changed'" if highlight and highlight(row) else ""
        cells = "".join(f"<td>{html_text(value)}</td>" for value in row)
        body.append(f"<tr{attr}>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def render_schema(comparison):
    output = ["<h2 id='schema'>Tabelle e regole</h2>"]
    if comparison["main_only"] or comparison["other_only"]:
        output.append("<p class='notice'><strong>Attenzione: i database contengono tabelle diverse.</strong></p>")
        table_counts = [(name, "Solo nel principale", count) for name, count in comparison["main_only"]]
        table_counts += [(name, "Solo nel secondo", count) for name, count in comparison["other_only"]]
        output.append(html_table(("Tabella", "Presenza", "Righe"), table_counts))
    else:
        output.append("<p>Gli stessi nomi di tabella sono presenti in entrambi i database.</p>")
    if not comparison["schema"]:
        output.append("<p>Le definizioni di tabelle, indici, viste e trigger coincidono.</p>")
    for kind, name, left, right in comparison["schema"]:
        status = "Aggiunto nel secondo" if left is None else "Assente nel secondo" if right is None else "Definizione diversa"
        summary = f"{OBJECT_NAMES[kind]} {name} · {status}"
        output.append(f"<details><summary>{html_text(summary)}</summary><div class='sql'>")
        for label, item in (("Principale", left), ("Secondo", right)):
            definition = item[1] if item and item[1] else "Oggetto assente"
            output.append(f"<section><h3>{label}</h3><pre>{html_text(definition)}</pre></section>")
        output.append("</div></details>")
    return "".join(output)


def render_rows(tables):
    output = ["<h2 id='dati'>Contenuto delle tabelle comuni</h2>"]
    summary = [(t.name, *t.counts, len(t.added), len(t.removed), len(t.modified),
                ", ".join(t.key) if t.key else "Riga intera") for t in tables]
    if summary:
        output.append(html_table(
            ("Tabella", "Righe principale", "Righe secondo", "Aggiunte", "Rimosse", "Modificate", "Abbinamento"),
            summary, lambda row: any(row[3:6]),
        ))
    if tables and not any(t.key == () for t in tables):
        output.append("<p>Le righe sono abbinate mediante le colonne indicate nella tabella.</p>")
    elif tables:
        output.append("<p>Dove manca una chiave univoca, il confronto usa la riga intera e "
                      "segnala le righe differenti come aggiunte o rimosse.</p>")
    else:
        output.append("<p>Le due basi dati non hanno tabelle in comune.</p>")
    for table in tables:
        if not (table.added or table.removed or table.modified or table.read_order_changed):
            continue
        output.append(f"<details><summary>{html_text(table.name)}</summary>")
        if table.read_order_changed:
            output.append("<p>L'ordine di lettura delle righe comuni è diverso. SQLite garantisce "
                          "l'ordinamento dei risultati quando la query specifica ORDER BY.</p>")
        if table.modified:
            changes = [(", ".join(f"{name} = {format_value(value)}" for name, value in zip(table.key, key)),
                        column, format_value(left), format_value(right))
                       for key, columns in table.modified for column, left, right in columns]
            output.append("<h3>Valori modificati</h3>")
            output.append(html_table(("Chiave", "Colonna", "Prima · principale", "Dopo · secondo"), changes))
        for label, rows in (("Righe aggiunte nel secondo", table.added), ("Righe rimosse dal secondo", table.removed)):
            if rows:
                output.append(f"<h3>{label}</h3>")
                output.append(html_table(rows[0].keys(), ([format_value(v) for v in row.values()] for row in rows)))
        output.append("</details>")
    return "".join(output)


def save_report(comparison, main, other, destination):
    tables = comparison["tables"]
    added, removed, modified = (sum(len(getattr(t, field)) for t in tables)
                                for field in ("added", "removed", "modified"))
    schema_count = len(comparison["schema"])
    if added or removed or modified or schema_count:
        outcome = (f"Nelle tabelle comuni: {added} righe aggiunte, {removed} rimosse e {modified} modificate. "
                   f"Oggetti dello schema differenti: {schema_count}.")
    else:
        outcome = "Nessuna differenza nei dati o nello schema confrontati."
    left, right = comparison["main_metadata"], comparison["other_metadata"]
    metadata = [(field, left.get(field, "—"), right.get(field, "—")) for field in dict.fromkeys((*left, *right))]
    unhealthy = any(snapshot["Integrità SQLite"] != "ok" or snapshot["Violazioni chiavi esterne"]
                    for snapshot in (left, right))
    notice = ("<p class='notice'>Il controllo di integrità o delle chiavi esterne ha rilevato problemi. "
              "Consulta la sezione Integrità e proprietà.</p>" if unhealthy else "")
    document = (
        "<!doctype html><html lang='it'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>Confronto database</title><style>{STYLE}</style></head><body><main>"
        f"<h1>Confronto database</h1><p><strong>{html_text(outcome)}</strong></p>{notice}"
        f"<dl><dt>Principale</dt><dd>{html_text(main)}</dd><dt>Secondo</dt><dd>{html_text(other)}</dd></dl>"
        "<nav aria-label='Sezioni del report'><a href='#schema'>Tabelle e regole</a>"
        "<a href='#dati'>Contenuto</a><a href='#file'>Integrità e proprietà</a></nav>"
        f"{render_schema(comparison)}{render_rows(tables)}<h2 id='file'>Integrità e proprietà dei file</h2>"
        f"{html_table(('Proprietà', 'Principale', 'Secondo'), metadata, lambda row: row[1] != row[2])}"
        "</main></body></html>"
    )
    with temporary_destination(destination) as temporary:
        temporary.write_text(document, encoding="utf-8")


def crea_report_confronto(db_path, other_path, destination):
    """Confronta due database e salva il report HTML. Ritorna il percorso del report."""
    main = Path(db_path).resolve()
    other = Path(other_path).resolve()
    target = Path(destination).resolve()
    if target.suffix.lower() not in {".html", ".htm"}:
        raise ValueError("Il report deve avere estensione .html o .htm.")
    if target in (main, other) or (target.exists() and any(target.samefile(p) for p in (main, other) if p.exists())):
        raise ValueError("Scegli un percorso distinto dai database confrontati.")
    comparison = compare_databases(main, other)
    save_report(comparison, main, other, target)
    return target


def nome_report(db_path, other_path):
    return f"Confronto_{Path(db_path).stem}_{Path(other_path).stem}.html"


def confronta_database(db_path):
    """Versione con finestre di dialogo (vecchia home)."""
    main = Path(db_path).resolve()
    selected = filedialog.askopenfilename(
        title="Seleziona il secondo database SQLite",
        filetypes=[("Database SQLite", "*.db *.sqlite *.sqlite3"), ("Tutti i file", "*.*")],
    )
    if not selected:
        return
    other = Path(selected).resolve()
    destination = filedialog.asksaveasfilename(
        title="Salva il report di confronto",
        initialfile=nome_report(main, other),
        defaultextension=".html",
        filetypes=[("Report HTML", "*.html")],
    )
    if not destination:
        return
    try:
        target = crea_report_confronto(main, other, destination)
    except (OSError, sqlite3.Error, ValueError) as error:
        messagebox.showerror("Errore confronto database", str(error))
        return
    messagebox.showinfo("Confronto completato", f"Report salvato in:\n{target}")
