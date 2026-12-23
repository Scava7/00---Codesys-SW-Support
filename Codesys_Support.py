import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from Modules.Ash_Calc.table_monitor import TableMonitor
from Modules.IG502_Cloud.gui import IG502CloudView
from Modules.Parameters_Import.gui import monitor_work_area
from Modules.Parameters_Import.importer import ParameterImportView
from Modules.UI.appearance import apri_aspetto, load_colors, settings_path
from Modules.UI.barra_laterale import BarraLaterale, Strumento
from Modules.UI.pagine_strumenti import (
    Contesto, pagina_apri_pannello, pagina_codice_st, pagina_confronta, pagina_crea_db, pagina_esporta_excel,
    pagina_eventi_jmobile, pagina_invio_dfpack, pagina_struttura_io, pagina_testi_hmi,
)
from Modules.UI.ui_theme import configura_tema
from Modules.UI.versione import versione_app


def gruppi_strumenti():
    """Voci della barra laterale, nell'ordine in cui compaiono."""
    codesys = (
        Strumento("Genera codice ST", "", crea_pagina=pagina_codice_st, richiede_db=True,
                  tabelle=("PAR_INT", "PAR_BOOL")),
        Strumento("Testi HMI CODESYS", "", crea_pagina=pagina_testi_hmi, richiede_db=True,
                  tabelle=("ALARMS", "WARNINGS", "PAR_INT", "PAR_BOOL")),
        Strumento("Struttura IO", "", crea_pagina=pagina_struttura_io),
        Strumento("Invia DF_Pack all'HMI", "", crea_pagina=pagina_invio_dfpack),
        Strumento("Apri pannello HMI", "", crea_pagina=pagina_apri_pannello),
    )
    cloud = (
        Strumento("Gateway IG502", "Crea tags.json e config.json per l'invio MQTT al cloud.",
                  pagina=IG502CloudView, richiede_db=True),
        Strumento("Eventi JMobile", "", crea_pagina=pagina_eventi_jmobile, richiede_db=True,
                  tabelle=("ALARMS", "WARNINGS"), nota="Funzione in dismissione."),
    )
    database = (
        Strumento("Importa parametri", "Confronta i parametri da ricetta o OPC UA.",
                  pagina=ParameterImportView, richiede_db=True),
        Strumento("Confronta database", "", crea_pagina=pagina_confronta, richiede_db=True),
        Strumento("Esporta in Excel", "", crea_pagina=pagina_esporta_excel, richiede_db=True,
                  tabelle=("ALARMS", "WARNINGS", "PAR_INT", "PAR_BOOL", "HMI_CMD_BOOL", "HMI_CMD_INT",
                           "MACH_DETAILS", "MACH_STS_BOOL", "MACH_STS_DINT", "MACH_STS_INT")),
        Strumento("Crea DB da Excel", "", crea_pagina=pagina_crea_db),
    )
    return (("CODESYS", codesys), ("CLOUD", cloud), ("DATABASE", database))


def crea_benvenuto(parent):
    page = ttk.Frame(parent, padding=(26, 22))
    ttk.Label(page, text="Scegli uno strumento", style="PageTitle.TLabel").pack(anchor="w")
    ttk.Label(page, text="Seleziona il database macchina e uno strumento nella barra a sinistra.",
              style="Muted.TLabel").pack(anchor="w", pady=(4, 14))
    ttk.Label(page, text="● aggiornato: le tabelle usate dallo strumento non sono cambiate dall'ultima esecuzione.",
              style="Muted.TLabel").pack(anchor="w")
    return page


def crea_pagina_strumento(parent, strumento, db_path_var, monitor, voce):
    """Pagina provvisoria (tappa 1): descrizione e un pulsante che avvia la funzione di sempre."""
    page = ttk.Frame(parent, padding=(26, 22))
    ttk.Label(page, text=strumento.titolo, style="PageTitle.TLabel").pack(anchor="w")
    if strumento.richiede_db:
        ttk.Label(page, text=Path(db_path_var.get()).name, style="Muted.TLabel").pack(anchor="w", pady=(3, 0))
    ttk.Separator(page).pack(fill="x", pady=(12, 14))
    descrizione = ttk.Label(page, text=strumento.descrizione, wraplength=560, justify="left")
    descrizione.pack(anchor="w", fill="x")
    page.bind("<Configure>", lambda event: descrizione.configure(wraplength=max(240, event.width - 60)))
    if strumento.nota:
        ttk.Label(page, text=strumento.nota, style="Muted.TLabel").pack(anchor="w", pady=(6, 0))

    def avvia():
        # Stesso comportamento dei pulsanti della vecchia home (crea_button_generico).
        if strumento.richiede_db:
            path = db_path_var.get()
            if not path:
                messagebox.showerror("Database macchina", "Seleziona prima un file database.",
                                     parent=page.winfo_toplevel())
                return
            strumento.azione(path)
        else:
            strumento.azione()
        if monitor and strumento.tabelle:
            monitor.aggiorna_hash_salvati(strumento.tabelle, voce)

    ttk.Button(page, text=strumento.testo_azione, style="Primary.TButton", command=avvia).pack(anchor="w", pady=(18, 0))
    return page


def crea_finestra_principale(root, db_path_var, monitor, cambia_aspetto, versione):
    principale = ttk.Frame(root)
    contenuto = ttk.Frame(principale)
    stato = {"pagina": None, "strumento": None}

    def mostra(pagina, strumento=None):
        if stato["pagina"] is not None:
            stato["pagina"].destroy()
        stato["pagina"], stato["strumento"] = pagina, strumento
        barra.evidenzia(strumento)
        pagina.pack(fill="both", expand=True)

    def torna_al_benvenuto():
        mostra(crea_benvenuto(contenuto))

    def apri(strumento):
        if strumento.pagina is not None:
            mostra(strumento.pagina(contenuto, db_path_var.get()), strumento)
        elif strumento.crea_pagina is not None:
            contesto = Contesto(db_path_var, monitor, barra.voci[strumento], strumento.tabelle)
            mostra(strumento.crea_pagina(contenuto, contesto), strumento)
        else:
            mostra(crea_pagina_strumento(contenuto, strumento, db_path_var, monitor, barra.voci[strumento]), strumento)

    def database_cambiato(*_):
        strumento = stato["strumento"]
        if strumento is None or not strumento.richiede_db:
            return  # le pagine che non usano il database restano come sono
        if strumento.richiede_db and not db_path_var.get():
            torna_al_benvenuto()
        else:
            apri(strumento)  # ricrea la pagina sul nuovo database

    barra = BarraLaterale(principale, db_path_var, monitor, gruppi_strumenti(), apri, cambia_aspetto,
                          root.quit, versione)
    barra.pack(side="left", fill="y")
    contenuto.pack(side="left", fill="both", expand=True)
    db_path_var.trace_add("write", database_cambiato)

    def invio(event):
        # Invio avvia l'azione principale della pagina aperta (solo nelle pagine standard).
        pagina = stato["pagina"]
        if hasattr(pagina, "avvia") and str(pagina.pulsante.cget("state")) != "disabled":
            pagina.avvia()

    root.bind("<Return>", invio)
    root.bind("<KP_Enter>", invio)
    torna_al_benvenuto()
    return principale


LARGHEZZA_PREFERITA = 1280  # serve alla tabella di Importa parametri
ALTEZZA_PREFERITA = 800


def adatta_finestra(root):
    """Dimensiona la finestra: almeno la misura preferita, mai oltre l'area di lavoro del monitor."""
    root.update_idletasks()
    left, top, right, bottom = monitor_work_area(root)
    massima_larghezza, massima_altezza = right - left - 16, bottom - top - 48
    larghezza = min(max(LARGHEZZA_PREFERITA, root.winfo_reqwidth()), massima_larghezza)
    altezza = min(max(ALTEZZA_PREFERITA, root.winfo_reqheight()), massima_altezza)
    root.minsize(min(root.winfo_reqwidth(), massima_larghezza), min(root.winfo_reqheight(), massima_altezza))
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

    db_path_var = tk.StringVar(root)
    monitor = TableMonitor(root, db_path_var, refresh_interval_ms=2000)
    principale = crea_finestra_principale(root, db_path_var, monitor, cambia_aspetto, versione)
    principale.pack(fill="both", expand=True)
    adatta_finestra(root)
    root.mainloop()


if __name__ == "__main__":
    main()
