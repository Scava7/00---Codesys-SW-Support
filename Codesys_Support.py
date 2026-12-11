import os
import sys
import tkinter as tk
from tkinter import ttk

from Modules.Ash_Calc.table_monitor import TableMonitor
from Modules.DB_Compare.report import confronta_database
from Modules.DB_Excel.from_db_to_excel import esporta_sqlite_in_excel
from Modules.DB_Excel.from_excel_to_db import importa_excel_in_sqlite
from Modules.DB_Selection.database_validation_gui import DatabaseValidationStatus
from Modules.DB_Selection.load_mach_details import load_mach_details
from Modules.DB_Selection.select_DB import crea_selettore_database
from Modules.HMI_Text.replace_HMI_texts import replace_text
from Modules.HMI_Upload.gui import open_hmi_upload
from Modules.IG502_Cloud.gui import IG502CloudView
from Modules.IO_Struct.generate_IO_struct import converti_xml_in_yaml
from Modules.JMobile_Events.JMobile_Event_XML_generator import genera_allarmi_xml
from Modules.Parameters_Import.gui import monitor_work_area
from Modules.Parameters_Import.importer import ParameterImportView
from Modules.TXT_Generator.generate_txt import genera_txt
from Modules.UI.appearance import apri_aspetto, load_colors, settings_path
from Modules.UI.buttons_home import crea_button_generico
from Modules.UI.constants import (
    COLORE_SECONDARIO, COLORE_SUPERFICIE, FONT_PICCOLO, FONT_PULSANTE, FONT_SEZIONE,
)
from Modules.UI.load_DF_logo import carica_logo
from Modules.UI.ui_theme import configura_tema
from Modules.UI.versione import versione_app


def crea_scheda_database(parent, db_path_var, monitor):
    border = ttk.Frame(parent, style="DatabaseBorder.TFrame", padding=1)
    border.pack(fill="x", pady=(0, 17))
    card = ttk.Frame(border, style="Surface.TFrame", padding=(15, 11))
    card.pack(fill="x")
    heading = ttk.Frame(card, style="Surface.TFrame")
    heading.pack(fill="x")
    ttk.Label(heading, text="Database macchina", font=FONT_SEZIONE, style="Surface.TLabel").pack(side="left")
    DatabaseValidationStatus(heading, db_path_var).pack(side="right")

    crea_selettore_database(card, db_path_var, monitor)
    ttk.Separator(card, orient="horizontal").pack(fill="x")

    machine = ttk.Frame(card, style="Surface.TFrame")
    machine.pack(fill="x", pady=(10, 0))
    field_vars = {}
    for column, (key, title) in enumerate((("SERIAL", "Serial number"), ("MODEL", "Machine model"),
                                         ("CUSTOMER", "Customer name"))):
        machine.columnconfigure(column, weight=1, uniform="machine")
        field = ttk.Frame(machine, style="Surface.TFrame")
        field.grid(row=0, column=column, sticky="ew", padx=(10 if column else 0, 5))
        value = tk.StringVar(parent)
        field_vars[key] = value
        ttk.Label(field, text=title, style="Surface.TLabel", foreground=COLORE_SECONDARIO,
                  font=FONT_PICCOLO).pack(anchor="w")
        ttk.Label(field, textvariable=value, style="Surface.TLabel", font=FONT_PULSANTE,
                  width=1).pack(fill="x", pady=(2, 0))

    def aggiorna_database(*_):
        path = db_path_var.get()
        details = load_mach_details(path)
        for key, value in field_vars.items():
            value.set(details.get(key) or "—")

    db_path_var.trace_add("write", aggiorna_database)
    aggiorna_database()


def crea_menu_principale(root, db_path_var, monitor, apri_import_parametri, apri_ig502, cambia_aspetto, versione):
    home = ttk.Frame(root)
    header = ttk.Frame(home, style="Header.TFrame", padding=(22, 13))
    header.pack(fill="x")
    ttk.Label(header, text="CODESYS SW SUPPORT", style="Header.TLabel").pack(side="left")
    logo_card = tk.Frame(header, bg=COLORE_SUPERFICIE, padx=10, pady=5)
    logo_card.pack(side="right")
    carica_logo(larghezza=161, altezza=34, sfondo=COLORE_SUPERFICIE)(logo_card).pack()

    footer = ttk.Frame(home, padding=(22, 0, 22, 11))
    footer.pack(side="bottom", fill="x")
    ttk.Separator(footer, orient="horizontal").pack(fill="x", pady=(0, 8))
    ttk.Button(footer, text="Aspetto…", style="Appearance.TButton", command=cambia_aspetto).pack(side="left")
    ttk.Label(footer, text=f"Versione {versione}", style="Muted.TLabel").pack(side="left", padx=(12, 0))
    ttk.Button(footer, text="Esci", style="Navigation.TButton", command=root.quit).pack(side="right")
    ttk.Button(footer, text="Invia DF_Pack.zip all’HMI", style="Navigation.TButton",
               command=lambda: open_hmi_upload(root)).pack(side="right", padx=(0, 8))

    body = ttk.Frame(home, padding=(22, 16, 22, 8))
    body.pack(fill="both", expand=True)
    crea_scheda_database(body, db_path_var, monitor)

    tools = ttk.Frame(body)
    tools.pack(fill="both", expand=True)
    tools.columnconfigure((0, 1), weight=1, uniform="tools")
    left = ttk.Frame(tools)
    right = ttk.Frame(tools)
    left.grid(row=0, column=0, sticky="new", padx=(0, 7))
    right.grid(row=0, column=1, sticky="new", padx=(7, 0))
    ttk.Label(left, text="PLC e HMI", style="Section.TLabel").pack(anchor="w", pady=(0, 7))
    ttk.Label(right, text="Parametri e database", style="Section.TLabel").pack(anchor="w", pady=(0, 7))

    def database_tool(parent, title, description, function, tables=()):
        crea_button_generico(title, function, parent, description=description,
                             db_path_var=db_path_var, richiede_db=True, tabelle_controllo=tables,
                             monitor=monitor)

    database_tool(left, "Generate TXT", "Genera i file Structured Text per PLC e HMI.", genera_txt,
                  ("PAR_INT", "PAR_BOOL"))
    database_tool(left, "Replace text in HMI project", "Aggiorna i testi nel CSV esportato da CODESYS.", replace_text,
                  ("ALARMS", "WARNINGS", "PAR_INT", "PAR_BOOL"))
    database_tool(left, "Generate JMobile Event XML", "Ricrea l’XML degli allarmi e degli avvisi.", genera_allarmi_xml,
                  ("ALARMS", "WARNINGS"))
    crea_button_generico("Generate IO Struct", converti_xml_in_yaml, left,
                         description="Esporta la struttura IO da XML a YAML.")
    database_tool(left, "Generate InHand IG502 files", "Crea tags.json e config.json per l’invio MQTT al cloud.",
                  apri_ig502)

    database_tool(right, "Import actual parameters", "Confronta i parametri da ricetta o OPC UA.", apri_import_parametri)
    database_tool(right, "Compare Databases", "Confronta dati e regole in un report HTML.", confronta_database)
    database_tool(right, "From Database to Excel", "Esporta dati e schema SQLite in un file Excel.", esporta_sqlite_in_excel,
                  ("ALARMS", "WARNINGS", "PAR_INT", "PAR_BOOL", "HMI_CMD_BOOL", "HMI_CMD_INT",
                   "MACH_DETAILS", "MACH_STS_BOOL", "MACH_STS_DINT", "MACH_STS_INT"))
    crea_button_generico("From Excel to Database", importa_excel_in_sqlite, right,
                         description="Ricrea il database SQLite da un file Excel.")

    return home


LARGHEZZA_PREFERITA = 900


def adatta_finestra(root):
    """Dimensiona la finestra sul contenuto della home: nessuna misura fissa da aggiornare."""
    root.update_idletasks()
    left, top, right, bottom = monitor_work_area(root)
    massima_larghezza, massima_altezza = right - left - 16, bottom - top - 48
    larghezza = min(max(LARGHEZZA_PREFERITA, root.winfo_reqwidth()), massima_larghezza)
    altezza = min(root.winfo_reqheight(), massima_altezza)
    root.minsize(min(root.winfo_reqwidth(), massima_larghezza), altezza)
    x = left + (right - left - larghezza) // 2
    y = top + max(0, (bottom - top - altezza - 48) // 2)
    root.geometry(f"{larghezza}x{altezza}+{x}+{y}")


def main():
    def resource_path(relative_path):
        if getattr(sys, "frozen", False):
            return os.path.join(sys._MEIPASS, relative_path)  # pyright: ignore[reportAttributeAccessIssue]
        return os.path.abspath(relative_path)

    versione = versione_app()
    root = tk.Tk()
    root.title(f"CODESYS SW SUPPORT v{versione}")
    root.iconbitmap(resource_path("logo_codesys_support.ico"))
    preferences = settings_path()
    colors = load_colors(preferences)
    configura_tema(root, *colors)

    def cambia_aspetto():
        def applica_colori(selected):
            nonlocal colors
            colors = selected
            configura_tema(root, *colors)

        apri_aspetto(root, colors, preferences, applica_colori)

    def apri_pagina(view_class, db_path):
        def torna_al_menu():
            page.destroy()
            home.pack(fill="both", expand=True)

        page = view_class(root, db_path, torna_al_menu)
        home.pack_forget()
        page.pack(fill="both", expand=True)

    def apri_import_parametri(db_path):
        apri_pagina(ParameterImportView, db_path)

    def apri_ig502(db_path):
        apri_pagina(IG502CloudView, db_path)

    db_path_var = tk.StringVar(root)
    monitor = TableMonitor(root, db_path_var, refresh_interval_ms=2000)
    home = crea_menu_principale(root, db_path_var, monitor, apri_import_parametri, apri_ig502, cambia_aspetto,
                                versione)
    home.pack(fill="both", expand=True)
    adatta_finestra(root)
    root.mainloop()


if __name__ == "__main__":
    main()
