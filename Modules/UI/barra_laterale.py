"""Barra laterale della finestra principale: macchina selezionata, strumenti per gruppo, Aspetto ed Esci."""
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, ttk

from Modules.DB_Selection.database_validation_gui import DatabaseValidationStatus
from Modules.DB_Selection.load_mach_details import load_mach_details
from Modules.UI.constants import (
    COLORE_PULSANTE_OK, COLORE_SECONDARIO, FONT_PICCOLO, FONT_PULSANTE,
)
from Modules.UI.load_DF_logo import colore_logo, immagine_logo
from Modules.UI.tooltip import Tooltip


@dataclass(eq=False)
class Strumento:
    """Una voce della barra laterale.

    ``azione`` riceve il percorso del DB se ``richiede_db``, altrimenti nessun argomento.
    ``pagina`` è una vista esistente con firma ``(parent, db_path, close)`` (es. IG502CloudView).
    ``crea_pagina`` costruisce la pagina standard dello strumento: ``(parent, contesto)``.
    """
    titolo: str
    descrizione: str
    azione: object = None
    testo_azione: str = "Avvia…"
    pagina: object = None
    crea_pagina: object = None
    richiede_db: bool = False
    tabelle: tuple = ()
    nota: str = ""


class VoceBarra:
    """Pulsante della barra con lo stato "aggiornato".

    Il TableMonitor la registra al posto dei vecchi pulsanti della home e la aggiorna con
    ``config(state=…, bg=…)``: il colore COLORE_PULSANTE_OK diventa la scritta "● aggiornato".
    """

    def __init__(self, parent, strumento, seleziona):
        self.strumento = strumento
        self.selezionata = False
        self.aggiornata = False
        self.riga = ttk.Frame(parent, style="SidebarRow.TFrame")
        self.riga.pack(fill="x")
        self.pulsante = ttk.Button(self.riga, text=strumento.titolo, style="SidebarItem.TButton",
                                   command=lambda: seleziona(strumento))
        self.pulsante.pack(side="left", fill="x", expand=True)
        self.stato = ttk.Label(self.riga, style="SidebarStatus.TLabel")
        self.stato.pack(side="right", padx=(0, 8))
        if strumento.nota:
            Tooltip(self.pulsante, strumento.nota)

    def configure(self, cnf=None, **options):
        options.update(cnf or {})
        if "state" in options:
            self.abilita(options["state"] == "normal")
        if "bg" in options:
            self.aggiornata = options["bg"] == COLORE_PULSANTE_OK
            self._ridisegna()

    config = configure

    def abilita(self, abilitata):
        self.pulsante.state(["!disabled"] if abilitata else ["disabled"])

    def seleziona(self, selezionata):
        self.selezionata = selezionata
        self._ridisegna()

    def _ridisegna(self):
        suffisso = "Selected" if self.selezionata else ""
        self.riga.configure(style=f"SidebarRow{suffisso}.TFrame")
        self.pulsante.configure(style="SidebarSelected.TButton" if self.selezionata else "SidebarItem.TButton")
        self.stato.configure(text="● aggiornato" if self.aggiornata else "",
                             style="SidebarStatusSelected.TLabel" if self.selezionata else "SidebarStatus.TLabel")


class BarraLaterale(ttk.Frame):
    def __init__(self, parent, db_path_var, monitor, gruppi, apri_strumento, cambia_aspetto, esci, versione):
        super().__init__(parent, style="Sidebar.TFrame", padding=(14, 12, 14, 10), width=290)
        self.db_path_var = db_path_var
        self.voci = {}

        # Logo direttamente sul colore della barra; il colore del logo segue Aspetto (blu, oppure bianco/scuro).
        self.logo = ttk.Label(self, style="SidebarLogo.TLabel")
        self.logo.pack(anchor="w", pady=(4, 0))
        self.logo.bind("<<ThemeChanged>>", lambda event: self._colora_logo())
        self._colora_logo()
        ttk.Label(self, text="CODESYS SW SUPPORT", style="SidebarTitle.TLabel").pack(anchor="w", pady=(8, 8))

        # Piè della barra impaccato per primo: resta visibile anche se la finestra è bassa.
        footer = ttk.Frame(self, style="Sidebar.TFrame")
        footer.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(footer, text="Esci", style="Navigation.TButton", command=esci).pack(side="right")
        ttk.Button(footer, text="Aspetto…", style="Navigation.TButton", command=cambia_aspetto).pack(side="left")
        ttk.Label(self, text=f"Versione {versione}", style="SidebarMuted.TLabel").pack(side="bottom", anchor="w", pady=(8, 0))

        self._crea_scheda_macchina(monitor)

        for nome_gruppo, strumenti in gruppi:
            ttk.Label(self, text=nome_gruppo, style="SidebarGroup.TLabel").pack(anchor="w", pady=(8, 2))
            for strumento in strumenti:
                voce = VoceBarra(self, strumento, apri_strumento)
                self.voci[strumento] = voce
                if monitor and strumento.tabelle:
                    monitor.registra_pulsante(voce, strumento.tabelle)


        db_path_var.trace_add("write", self._aggiorna_abilitazione)
        self._aggiorna_abilitazione()

    def _crea_scheda_macchina(self, monitor):
        card = ttk.Frame(self, style="Surface.TFrame", padding=(10, 8))
        card.pack(fill="x")
        ttk.Label(card, text="Database macchina", style="Surface.TLabel", font=FONT_PICCOLO,
                  foreground=COLORE_SECONDARIO).pack(anchor="w")

        riga = ttk.Frame(card, style="Surface.TFrame")
        riga.pack(fill="x", pady=(4, 6))
        entry = ttk.Entry(riga, textvariable=self.db_path_var, width=28)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 4))
        tooltip = Tooltip(entry, "")

        def sfoglia_db():
            path = filedialog.askopenfilename(
                parent=self.winfo_toplevel(), title="Seleziona il database macchina",
                filetypes=[("Database SQLite", "*.db *.sqlite")],
            )
            if path:
                self.db_path_var.set(path)
                entry.icursor("end")
                entry.xview_moveto(1)

        sfoglia = ttk.Button(riga, text="…", width=3, style="Browse.TButton", command=sfoglia_db)
        sfoglia.pack(side="right", fill="y")
        Tooltip(sfoglia, "Seleziona il database macchina")

        seriale = tk.StringVar(self)
        dettagli = tk.StringVar(self)
        ttk.Label(card, textvariable=seriale, style="Surface.TLabel", font=FONT_PULSANTE).pack(anchor="w")
        ttk.Label(card, textvariable=dettagli, style="Surface.TLabel", font=FONT_PICCOLO,
                  foreground=COLORE_SECONDARIO, wraplength=240, justify="left").pack(anchor="w")
        DatabaseValidationStatus(card, self.db_path_var).pack(anchor="w", pady=(6, 0))

        def aggiorna_macchina(*_):
            path = self.db_path_var.get()
            tooltip.text = path
            if not path:
                seriale.set("Nessuna macchina")
                dettagli.set("Seleziona il database con il pulsante …")
                return
            info = load_mach_details(path)
            seriale.set(info.get("SERIAL") or "—")
            dettagli.set(" · ".join((info.get("MODEL") or "—", info.get("CUSTOMER") or "—", Path(path).name)))

        self.db_path_var.trace_add("write", aggiorna_macchina)
        aggiorna_macchina()

        if monitor:
            def resetta_monitor(*_):
                monitor.tabelle_salvate = {}
                monitor._salva_hash()

            self.db_path_var.trace_add("write", resetta_monitor)

    def _colora_logo(self):
        sfondo = ttk.Style(self).lookup("Sidebar.TFrame", "background") or "#cbb7ea"
        immagine = immagine_logo(colore_logo(sfondo), larghezza=236, master=self)
        if immagine is not None:
            self.logo.configure(image=immagine)
            self.logo.immagine = immagine  # riferimento: senza, Tk perde l'immagine
        else:
            self.logo.configure(text="DRAGFLOW")

    def _aggiorna_abilitazione(self, *_):
        presente = bool(self.db_path_var.get())
        for strumento, voce in self.voci.items():
            if strumento.richiede_db:
                voce.abilita(presente)

    def evidenzia(self, strumento):
        for chiave, voce in self.voci.items():
            voce.seleziona(chiave is strumento)
