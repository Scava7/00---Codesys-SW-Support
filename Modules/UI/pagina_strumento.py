"""Pagina standard di uno strumento: Ingressi e uscite, Opzioni, pulsante principale, Esito.

Il lavoro (``esegui``) gira in un thread; tutto ciò che tocca l'interfaccia resta nel thread di Tk.
"""
import os
import subprocess
import sys
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, scrolledtext, ttk

from Modules.UI.constants import COLORE_BORDO, COLORE_SUPERFICIE, COLORE_TESTO, FONT
from Modules.UI.tooltip import Tooltip

# Valori dei campi ricordati finché il programma resta aperto (le pagine vengono ricreate a ogni apertura).
_RICORDATI = {}


@dataclass
class Campo:
    """Un file o una cartella che lo strumento legge o scrive."""
    chiave: str
    etichetta: str
    tipo: str = "apri"              # "apri" | "salva" | "cartella" | "testo" | "fisso"
    tipi_file: tuple = ()
    titolo_dialogo: str = ""
    estensione: str = ""
    iniziale: object = None         # stringa o funzione senza argomenti che propone un valore
    suggerimento: str = ""           # riga grigia sotto il campo
    ricorda: bool = True


@dataclass
class Opzione:
    chiave: str
    etichetta: str
    predefinita: bool = True


@dataclass
class Esito:
    """Quello che ``esegui`` restituisce."""
    righe: list = field(default_factory=list)      # [(testo, "info"|"ok"|"avviso"|"errore")]
    file: list = field(default_factory=list)       # percorsi scritti
    azioni: list = field(default_factory=list)     # [(etichetta, funzione)] eseguite nel thread di Tk

    def info(self, testo):
        self.righe.append((testo, "info"))

    def ok(self, testo):
        self.righe.append((testo, "ok"))

    def avviso(self, testo):
        self.righe.append((testo, "avviso"))


def apri_percorso(path):
    """Apre un file o una cartella con l'applicazione predefinita di Windows."""
    if sys.platform == "win32":
        os.startfile(path)  # pyright: ignore[reportAttributeAccessIssue]
    else:
        subprocess.Popen(["xdg-open", str(path)])


class PaginaStrumento(ttk.Frame):
    def __init__(self, parent, titolo, descrizione, *, esegui, testo_azione, sottotitolo="", campi=(),
                 opzioni=(), nota="", conferma=None, al_termine=None, chiave_memoria=None, valida=None,
                 azione_secondaria=None):
        super().__init__(parent, padding=(26, 20))
        self.esegui = esegui
        self.conferma = conferma
        self.al_termine = al_termine
        self.valida = valida
        self.chiave_memoria = chiave_memoria or titolo
        self.campi = {}
        self.opzioni = {}
        self.poll_id = None
        self.occupato = False
        self.controlli = []

        ttk.Label(self, text=titolo, style="PageTitle.TLabel").pack(anchor="w")
        if sottotitolo:
            ttk.Label(self, text=sottotitolo, style="Muted.TLabel").pack(anchor="w", pady=(3, 0))
        descrizione_label = ttk.Label(self, text=descrizione, wraplength=600, justify="left")
        descrizione_label.pack(anchor="w", fill="x", pady=(8, 0))
        if nota:
            ttk.Label(self, text=nota, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Separator(self).pack(fill="x", pady=(12, 12))
        self.bind("<Configure>", lambda event: descrizione_label.configure(wraplength=max(260, event.width - 60)))

        if campi:
            self._crea_campi(campi)
        if opzioni:
            ttk.Label(self, text="Opzioni", style="Section.TLabel").pack(anchor="w", pady=(10, 4))
            for opzione in opzioni:
                variabile = tk.BooleanVar(self, _RICORDATI.get((self.chiave_memoria, opzione.chiave), opzione.predefinita))
                self.opzioni[opzione.chiave] = variabile
                check = ttk.Checkbutton(self, text=opzione.etichetta, variable=variabile)
                check.pack(anchor="w", pady=1)
                self.controlli.append(check)

        riga_azione = ttk.Frame(self)
        riga_azione.pack(fill="x", pady=(14, 10))
        self.pulsante = ttk.Button(riga_azione, text=testo_azione, style="Primary.TButton", command=self.avvia)
        self.pulsante.pack(side="left")
        self.pulsanti = [self.pulsante]
        if azione_secondaria:  # (testo, esegui): secondo pulsante, stessi campi e stesso Esito
            testo_secondario, esegui_secondario = azione_secondaria
            secondario = ttk.Button(riga_azione, text=testo_secondario,
                                    command=lambda: self.avvia(esegui_secondario))
            secondario.pack(side="left", fill="y", padx=(8, 0))
            self.pulsanti.append(secondario)
        self.stato = ttk.Label(riga_azione, style="Muted.TLabel")
        self.stato.pack(side="left", padx=(12, 0))

        intestazione_esito = ttk.Frame(self)
        intestazione_esito.pack(fill="x")
        ttk.Label(intestazione_esito, text="Esito", style="Section.TLabel").pack(side="left")
        self.azioni_esito = ttk.Frame(intestazione_esito)
        self.azioni_esito.pack(side="right")
        self.log = scrolledtext.ScrolledText(self, wrap="word", height=8, padx=10, pady=8, bg=COLORE_SUPERFICIE,
                                             fg=COLORE_TESTO, font=FONT, relief="flat",
                                             highlightbackground=COLORE_BORDO, highlightthickness=1)
        self.log.pack(fill="both", expand=True, pady=(6, 0))
        self.log.tag_configure("ok", foreground="#17613e")
        self.log.tag_configure("avviso", foreground="#8a5300")
        self.log.tag_configure("errore", foreground="#a12922")
        self.log.tag_configure("ora", foreground="#5f6f65")
        self.log.configure(state="disabled")

        self.bind_all_safe()
        self._aggiorna_pulsante()

    # --- costruzione ------------------------------------------------------------------------------
    def _crea_campi(self, campi):
        griglia = ttk.Frame(self)
        griglia.pack(fill="x")
        griglia.columnconfigure(1, weight=1)
        riga = 0
        for campo in campi:
            ttk.Label(griglia, text=campo.etichetta).grid(row=riga, column=0, sticky="w", padx=(0, 12), pady=3)
            iniziale = _RICORDATI.get((self.chiave_memoria, campo.chiave)) if campo.ricorda else None
            if not iniziale:
                iniziale = campo.iniziale() if callable(campo.iniziale) else (campo.iniziale or "")
            variabile = tk.StringVar(self, iniziale)
            self.campi[campo.chiave] = variabile
            stato = "readonly" if campo.tipo == "fisso" else "normal"
            entry = ttk.Entry(griglia, textvariable=variabile, state=stato)
            entry.grid(row=riga, column=1, sticky="ew", pady=3)
            entry.xview_moveto(1)
            if campo.tipo != "fisso":
                self.controlli.append(entry)
            if campo.tipo in ("apri", "salva", "cartella"):
                sfoglia = ttk.Button(griglia, text="…", width=3, style="Browse.TButton",
                                     command=lambda c=campo, v=variabile, e=entry: self._sfoglia(c, v, e))
                sfoglia.grid(row=riga, column=2, sticky="ns", padx=(4, 0), pady=3)
                Tooltip(sfoglia, campo.titolo_dialogo or campo.etichetta)
                self.controlli.append(sfoglia)
            variabile.trace_add("write", lambda *_: self._aggiorna_pulsante())
            riga += 1
            if campo.suggerimento:
                ttk.Label(griglia, text=campo.suggerimento, style="Muted.TLabel").grid(row=riga, column=1, sticky="w")
                riga += 1

    def _sfoglia(self, campo, variabile, entry):
        attuale = variabile.get().strip()
        cartella = str(Path(attuale).parent) if attuale else ""
        opzioni = {"parent": self.winfo_toplevel(), "title": campo.titolo_dialogo or campo.etichetta}
        if cartella and Path(cartella).is_dir():
            opzioni["initialdir"] = cartella
        if campo.tipo == "apri":
            scelto = filedialog.askopenfilename(filetypes=list(campo.tipi_file) or [("Tutti i file", "*.*")], **opzioni)
        elif campo.tipo == "salva":
            scelto = filedialog.asksaveasfilename(filetypes=list(campo.tipi_file), defaultextension=campo.estensione,
                                                  initialfile=Path(attuale).name if attuale else "", **opzioni)
        else:
            if attuale and Path(attuale).is_dir():
                opzioni["initialdir"] = attuale
            scelto = filedialog.askdirectory(mustexist=True, **opzioni)
        if scelto:
            variabile.set(str(Path(scelto)))
            entry.icursor("end")
            entry.xview_moveto(1)

    def bind_all_safe(self):
        self.bind("<Destroy>", self._alla_chiusura, add="+")

    # --- stato -----------------------------------------------------------------------------------
    def valori(self):
        return {chiave: variabile.get().strip() for chiave, variabile in self.campi.items()}

    def scelte(self):
        return {chiave: variabile.get() for chiave, variabile in self.opzioni.items()}

    def _motivo_blocco(self):
        for chiave, valore in self.valori().items():
            if not valore:
                return "Compila tutti i campi."
        if self.valida:
            return self.valida(self.valori())
        return None

    def _aggiorna_pulsante(self):
        motivo = None if self.occupato else self._motivo_blocco()
        for pulsante in self.pulsanti:
            pulsante.state(["disabled"] if self.occupato or motivo else ["!disabled"])
        if not self.occupato:
            self.stato.configure(text=motivo or "", style="Muted.TLabel")

    def _imposta_occupato(self, occupato):
        self.occupato = occupato
        for controllo in self.controlli:
            controllo.state(["disabled"] if occupato else ["!disabled"])
        self._aggiorna_pulsante()

    def _alla_chiusura(self, event):
        if event.widget is self and self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None

    # --- esito -----------------------------------------------------------------------------------
    def scrivi(self, testo, livello="info"):
        self.log.configure(state="normal")
        self.log.insert("end", datetime.now().strftime("%H:%M:%S  "), "ora")
        self.log.insert("end", testo + "\n", () if livello == "info" else (livello,))
        self.log.configure(state="disabled")
        self.log.see("end")

    def _mostra_azioni(self, esito):
        for figlio in self.azioni_esito.winfo_children():
            figlio.destroy()
        pulsanti = list(esito.azioni)
        if esito.file:
            ultimo = Path(esito.file[-1])
            if len(esito.file) == 1:
                pulsanti.append(("Apri file", lambda p=ultimo: apri_percorso(p)))
            pulsanti.append(("Apri cartella", lambda p=ultimo.parent: apri_percorso(p)))
        for etichetta, funzione in reversed(pulsanti):
            ttk.Button(self.azioni_esito, text=etichetta, command=funzione).pack(side="right", padx=(6, 0))

    # --- esecuzione ------------------------------------------------------------------------------
    def avvia(self, esegui=None):
        esegui = esegui or self.esegui
        if self.occupato or self._motivo_blocco():
            return
        valori, scelte = self.valori(), self.scelte()
        for chiave, valore in valori.items():
            _RICORDATI[(self.chiave_memoria, chiave)] = valore
        for chiave, valore in scelte.items():
            _RICORDATI[(self.chiave_memoria, chiave)] = valore
        if self.conferma and not self.conferma(valori, scelte):
            return
        risultati = Queue()

        def lavoro():
            try:
                risultati.put((esegui(valori, scelte), None))
            except Exception as errore:  # noqa: BLE001 - qualsiasi errore va mostrato nell'Esito
                risultati.put((None, errore))

        self._imposta_occupato(True)
        self.stato.configure(text="In corso…", style="Muted.TLabel")
        Thread(target=lavoro, daemon=True).start()
        self.poll_id = self.after(80, self._attendi, risultati)

    def _attendi(self, risultati):
        self.poll_id = None
        try:
            esito, errore = risultati.get_nowait()
        except Empty:
            self.poll_id = self.after(80, self._attendi, risultati)
            return
        self._imposta_occupato(False)
        if errore is not None:
            self.scrivi(str(errore) or type(errore).__name__, "errore")
            self.stato.configure(text="Non completato.", style="Error.TLabel")
            return
        esito = esito or Esito()
        for testo, livello in esito.righe:
            self.scrivi(testo, livello)
        self._mostra_azioni(esito)
        self.stato.configure(text="Completato.", style="Success.TLabel")
        if self.al_termine:
            self.al_termine(esito)
