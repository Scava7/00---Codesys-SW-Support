import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, scrolledtext, ttk

from Modules.Parameters_Import.opcua_import import IP_ADDRESS
from Modules.UI.appearance import settings_path
from Modules.UI.constants import COLORE_BORDO, COLORE_SUPERFICIE, COLORE_TESTO, FONT

from .catalogo import costruisci_catalogo
from .configurazione import crea_config, file_da_installare, salva_file
try:
    from .credenziali_gateway import INDIRIZZO_IG502, PASSWORD_IG502, UTENTE_IG502
except ImportError:  # credenziali_gateway.py non è su git: senza, l'invio chiede di crearlo
    from .credenziali_gateway_esempio import INDIRIZZO_IG502, PASSWORD_IG502, UTENTE_IG502
from .invio_gateway import PORTA_SSH, invia_al_gateway
from .pacchetto_dispositivo import leggi_pacchetto
from .verifica_opcua import verifica_nodi


def _testo_sola_lettura(parent, height=8, font=FONT):
    widget = scrolledtext.ScrolledText(parent, wrap="none", height=height, padx=10, pady=8,
                                       bg=COLORE_SUPERFICIE, fg=COLORE_TESTO, font=font, relief="flat",
                                       highlightbackground=COLORE_BORDO, highlightthickness=1)
    widget.configure(state="disabled")
    return widget


def _imposta_testo(widget, testo):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", testo)
    widget.configure(state="disabled")


class IG502CloudView(ttk.Frame):
    def __init__(self, parent, db_path, close=None):
        super().__init__(parent, padding=(26, 20))
        self.db_path = db_path
        self.catalogo = None
        self.pacchetto = None
        self.verifica = None
        self.poll_id = None
        self.occupato = False
        self.zip_var = tk.StringVar(self)
        self.indirizzo_var = tk.StringVar(self, IP_ADDRESS)
        self.gateway_var = tk.StringVar(self, INDIRIZZO_IG502)
        self.indirizzo_var.trace_add("write", lambda *_: setattr(self, "verifica", None))

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 10))
        if close is not None:  # nella finestra con barra laterale non serve tornare a un menu
            ttk.Button(header, text="← Menu principale", style="Navigation.TButton", command=close).pack(anchor="w", pady=(0, 12))
        ttk.Label(header, text="Gateway IG502", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(header, text=f"Database: {Path(db_path).name}", style="Muted.TLabel").pack(anchor="w", pady=(3, 0))
        ttk.Label(header, text="Crea tags.json e config.json per l'invio MQTT al cloud e li salva o li invia al gateway.",
                  wraplength=700, justify="left").pack(anchor="w", pady=(8, 0))
        ttk.Separator(self).pack(fill="x", pady=(0, 12))

        dispositivo = ttk.Frame(self)
        dispositivo.pack(fill="x")
        dispositivo.columnconfigure(1, weight=1)
        ttk.Label(dispositivo, text="1   Dispositivo", style="Section.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Label(dispositivo, text="Pacchetto Scaleway (.zip)").grid(row=1, column=0, sticky="w", padx=(0, 10))
        ttk.Entry(dispositivo, textvariable=self.zip_var, state="readonly").grid(row=1, column=1, sticky="ew", pady=3)
        self.sfoglia = ttk.Button(dispositivo, text="Sfoglia…", command=self.scegli_zip)
        self.sfoglia.grid(row=1, column=2, padx=(8, 0))
        self.info_dispositivo = ttk.Label(dispositivo, text="Seleziona lo ZIP con secrets.conf e i certificati del dispositivo.",
                                          style="Muted.TLabel")
        self.info_dispositivo.grid(row=2, column=1, columnspan=2, sticky="w", pady=(0, 4))
        ttk.Label(dispositivo, text="Indirizzo HMI (OPC UA)").grid(row=3, column=0, sticky="w", padx=(0, 10))
        self.indirizzo = ttk.Entry(dispositivo, textvariable=self.indirizzo_var, width=20)
        self.indirizzo.grid(row=3, column=1, sticky="w", pady=3)
        ttk.Label(dispositivo, text="Indirizzo IG502 (SFTP)").grid(row=4, column=0, sticky="w", padx=(0, 10))
        self.gateway = ttk.Entry(dispositivo, textvariable=self.gateway_var, width=20)
        self.gateway.grid(row=4, column=1, sticky="w", pady=3)

        ttk.Separator(self).pack(fill="x", pady=12)
        intestazione = ttk.Frame(self)
        intestazione.pack(fill="x")
        ttk.Label(intestazione, text="2   Tag dal database", style="Section.TLabel").pack(side="left")
        self.rianalizza = ttk.Button(intestazione, text="Rianalizza", command=self.analizza)
        self.rianalizza.pack(side="right")
        self.riepilogo = ttk.Label(self, style="Summary.TLabel")
        self.riepilogo.pack(fill="x", pady=(8, 8))

        # Pulsanti e avvisi in basso, prima del notebook: restano visibili anche in finestre basse.
        azioni = ttk.Frame(self)
        azioni.pack(side="bottom", fill="x", pady=(8, 0))
        self.salva = ttk.Button(azioni, text="Salva file…", style="Primary.TButton", command=self.salva_file)
        self.salva.pack(side="left", padx=(0, 8))
        self.invia = ttk.Button(azioni, text="Invia al gateway", command=self.apri_invio)
        self.invia.pack(side="left")
        self.avviso = ttk.Label(self, wraplength=700)
        self.avviso.pack(side="bottom", fill="x", pady=(8, 0))
        self.bind("<Configure>", lambda event: self.avviso.configure(wraplength=max(200, event.width - 30)))

        self.schede = ttk.Notebook(self)
        self.schede.pack(fill="both", expand=True)
        scheda_errori = ttk.Frame(self.schede, padding=4)
        scheda_errori.columnconfigure(0, weight=1)
        scheda_errori.rowconfigure(0, weight=1)
        colonne = (("tabella", "Tabella", 120), ("n", "n", 50), ("variabile", "Global variable", 360),
                   ("problema", "Da correggere", 480))
        self.errori = ttk.Treeview(scheda_errori, show="headings", selectmode="browse", height=4,
                                   columns=tuple(colonna[0] for colonna in colonne))
        for chiave, titolo, larghezza in colonne:
            self.errori.heading(chiave, text=titolo, anchor="w")
            self.errori.column(chiave, width=larghezza, stretch=chiave == "problema", anchor="w")
        scorri = ttk.Scrollbar(scheda_errori, orient="vertical", command=self.errori.yview)
        self.errori.configure(yscrollcommand=scorri.set)
        self.errori.grid(row=0, column=0, sticky="nsew")
        scorri.grid(row=0, column=1, sticky="ns")
        self.schede.add(scheda_errori, text="Da correggere")
        self.anteprima = _testo_sola_lettura(self.schede, height=4, font=("Consolas", 10))
        self.schede.add(self.anteprima, text="Anteprima tags.json")
        self.esito_hmi = _testo_sola_lettura(self.schede, height=4)
        self.schede.add(self.esito_hmi, text="Verifica HMI")

        self.analizza()

    # --- stato -------------------------------------------------------------------------------
    def destroy(self):
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None
        super().destroy()

    def _mostra_avviso(self, testo="", *, errore=False):
        self.avviso.configure(text=testo, style="Error.TLabel" if errore else "Success.TLabel")

    def _aggiorna_pulsanti(self):
        pronto = not self.occupato and self.pacchetto is not None and self.catalogo is not None and self.catalogo.valido
        for pulsante in (self.salva, self.invia):
            pulsante.state(["!disabled"] if pronto else ["disabled"])
        for controllo in (self.sfoglia, self.rianalizza, self.indirizzo, self.gateway):
            controllo.state(["disabled"] if self.occupato else ["!disabled"])

    def analizza(self):
        self.verifica = None
        self.errori.delete(*self.errori.get_children())
        try:
            self.catalogo = costruisci_catalogo(self.db_path)
        except Exception as errore:
            self.catalogo = None
            self.riepilogo.configure(text="Analisi non riuscita")
            _imposta_testo(self.anteprima, "")
            self._mostra_avviso(f"Errore durante la lettura del database: {errore}", errore=True)
            self._aggiorna_pulsanti()
            return
        c = self.catalogo
        self.riepilogo.configure(text=(f"Tag abilitate: {c.abilitate}   ·   Da inviare: {c.esportabili}   ·   "
                                       f"Fondi scala letti: {c.fondi_scala}   ·   Da correggere: {len(c.da_correggere)}"))
        for indice, riga in enumerate(c.da_correggere):
            problema = " · ".join(f"{campo}: {motivo}" for campo, motivo in riga.problemi.items())
            self.errori.insert("", "end", values=(riga.tabella, riga.n, riga.global_variable or "—", problema))
        _imposta_testo(self.anteprima, c.json() if c.tags else "")
        if c.da_correggere:
            self.schede.select(0)
            self._mostra_avviso("Correggi le righe elencate nel database, poi premi Rianalizza.", errore=True)
        elif not c.tags:
            self._mostra_avviso("Il database non ha tag da inviare al cloud.", errore=True)
        else:
            self.schede.select(1)
            self._mostra_avviso("")
        self._aggiorna_pulsanti()

    def scegli_zip(self):
        percorso = filedialog.askopenfilename(parent=self.winfo_toplevel(), title="Seleziona il pacchetto del dispositivo",
                                              filetypes=[("Archivio ZIP", "*.zip"), ("Tutti i file", "*.*")])
        if not percorso:
            return
        try:
            self.pacchetto = leggi_pacchetto(percorso)
        except (OSError, ValueError) as errore:
            self.pacchetto = None
            self.zip_var.set("")
            self.info_dispositivo.configure(text=str(errore), style="Error.TLabel")
        else:
            p = self.pacchetto
            self.zip_var.set(percorso)
            self.info_dispositivo.configure(
                text=f"cid {p.cid}   ·   Device ID {p.client_id_abbreviato}   ·   broker {p.host}:{p.port}",
                style="Muted.TLabel")
        self._aggiorna_pulsanti()

    # --- verifica e preparazione dei file -----------------------------------------------------------
    def _in_background(self, lavoro, al_termine, messaggio):
        self.occupato = True
        self._aggiorna_pulsanti()
        self._mostra_avviso(messaggio)
        self.avviso.configure(style="Muted.TLabel")
        risultati = Queue()

        def esegui():
            try:
                risultati.put((lavoro(), None))
            except Exception as errore:
                risultati.put((None, errore))

        def controlla():
            self.poll_id = None
            try:
                risultato, errore = risultati.get_nowait()
            except Empty:
                self.poll_id = self.after(100, controlla)
                return
            self.occupato = False
            self._aggiorna_pulsanti()
            if errore is not None:
                self._mostra_avviso(str(errore) or type(errore).__name__, errore=True)
            else:
                al_termine(risultato)

        Thread(target=esegui, daemon=True).start()
        self.poll_id = self.after(100, controlla)

    def _prepara_file(self, continua):
        """Verifica i nodi se l'HMI è online, poi chiama continua(files)."""
        indirizzo = self.indirizzo_var.get().strip() or IP_ADDRESS

        def con_verifica(esito):
            self.verifica = esito
            righe = [esito.messaggio] + esito.problemi
            _imposta_testo(self.esito_hmi, "\n".join(righe))
            if esito.problemi:
                self.schede.select(2)
                domanda = (f"{len(esito.problemi)} tag non sono leggibili sull'HMI "
                           "(dettagli nella scheda Verifica HMI).\n\nProcedere comunque?")
                if not messagebox.askyesno("Verifica HMI", domanda, parent=self.winfo_toplevel()):
                    self._mostra_avviso("Operazione annullata dopo la verifica dei nodi.", errore=True)
                    return
            namespace = esito.namespace if esito.namespace is not None else 4
            config = crea_config(self.pacchetto, indirizzo_hmi=indirizzo, namespace=namespace)
            self._mostra_avviso(esito.messaggio, errore=False)
            continua(file_da_installare(self.catalogo, config, self.pacchetto))

        if self.verifica is not None:
            con_verifica(self.verifica)
            return
        tags = list(self.catalogo.tags)
        self._in_background(lambda: verifica_nodi(tags, indirizzo), con_verifica,
                            f"Verifica dei nodi su {indirizzo} (saltata se l'HMI non risponde)…")

    def salva_file(self):
        def scrivi(files):
            cartella = filedialog.askdirectory(parent=self.winfo_toplevel(), title="Cartella di destinazione",
                                               mustexist=True)
            if not cartella:
                return
            esistenti = [relativo for relativo, *_ in files if (Path(cartella) / relativo).exists()]
            if esistenti and not messagebox.askyesno(
                    "Sovrascrivere?", "Nella cartella esistono già:\n" + "\n".join(esistenti) + "\n\nSovrascrivere?",
                    parent=self.winfo_toplevel()):
                return
            try:
                salva_file(cartella, files)
            except (OSError, ValueError) as errore:
                self._mostra_avviso(f"Salvataggio non riuscito: {errore}", errore=True)
                return
            self._mostra_avviso(f"{self.avviso.cget('text')}\nSalvati tags.json, config.json e certs/ in {cartella}. "
                                "I certificati contengono la chiave privata del dispositivo: conservali con cura.")

        self._prepara_file(scrivi)

    def apri_invio(self):
        self._prepara_file(self._invia)

    def _invia(self, files):
        indirizzo = self.gateway_var.get().strip()
        if not indirizzo:
            self._mostra_avviso("Inserisci l'indirizzo dell'IG502.", errore=True)
            return
        if not PASSWORD_IG502:
            self._mostra_avviso("Password dell'IG502 non impostata: compila PASSWORD_IG502 in "
                                "Modules/IG502_Cloud/credenziali_gateway.py (modello: "
                                "credenziali_gateway_esempio.py).", errore=True)
            return
        elenco = "\n".join(remoto for _, remoto, _, _ in files)
        if not messagebox.askyesno("Invia al gateway", f"Destinazione {indirizzo}:{PORTA_SSH}\n\n{elenco}\n\n"
                                   "I file già presenti verranno sostituiti. Procedere?", parent=self.winfo_toplevel()):
            return
        known_hosts = settings_path().with_name("ig502_known_hosts")

        def fatto(_):
            self._mostra_avviso(f"File caricati su {indirizzo}. Riavvia l'app ig502_scaleway_opcua da "
                                "Python Edge Computing → App List (togli e rimetti Enable, poi Submit).")

        self._in_background(
            lambda: invia_al_gateway(files, host=indirizzo, username=UTENTE_IG502, password=PASSWORD_IG502,
                                     known_hosts=known_hosts),
            fatto, f"Invio dei file a {indirizzo}:{PORTA_SSH}…")
