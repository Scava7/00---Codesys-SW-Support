"""Le pagine degli strumenti costruite con PaginaStrumento (tappa 2 della riorganizzazione)."""
import tkinter as tk
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox, ttk

from Modules.DB_Compare.report import crea_report_confronto, nome_report
from Modules.DB_Excel.from_excel_to_db import crea_database_da_excel
from Modules.DB_Excel.sqlite_workbook import export_workbook
from Modules.HMI_Text.replace_HMI_texts import aggiorna_testi_hmi
from Modules.HMI_Upload.connection_defaults import DEFAULT_HMI_ADDRESS, HMI_PASSWORD, HMI_USERNAME
from Modules.HMI_Upload.transfer import PACKAGE_NAME, PORTS, REMOTE_PATH, select_package, send_package
from Modules.IO_Struct.generate_IO_struct import genera_struttura_io
from Modules.JMobile_Events.JMobile_Event_XML_generator import genera_eventi_jmobile
from Modules.Pannello_Web.controllo import (
    INDIRIZZO_PREDEFINITO, PAGINA, PAGINA_PACKAGE_LOADER, PORTA, ErrorePannello, apri_nel_browser, controlla_pannello,
    indirizzo_valido,
)
from Modules.TXT_Generator.generate_txt import genera_codice_st
from Modules.UI.appearance import settings_path
from Modules.UI.pagina_strumento import Campo, Esito, Opzione, PaginaStrumento

DATABASE_SQLITE = (("Database SQLite", "*.db *.sqlite *.sqlite3"), ("Tutti i file", "*.*"))


@dataclass
class Contesto:
    """Quello che una pagina può usare della finestra principale."""
    db_path_var: tk.StringVar
    monitor: object
    voce: object
    tabelle: tuple

    @property
    def db(self):
        return self.db_path_var.get()

    def segna_eseguito(self, *_):
        """Come i vecchi pulsanti: dopo l'esecuzione salva gli hash delle tabelle usate."""
        if self.monitor and self.tabelle:
            self.monitor.aggiorna_hash_salvati(self.tabelle, self.voce)


def _nome_db(ctx):
    return f"Database: {Path(ctx.db).name}"


def _cartella_db(ctx):
    return str(Path(ctx.db).parent)


def _verifica_file(*chiavi):
    def valida(valori):
        for chiave in chiavi:
            if not Path(valori[chiave]).is_file():
                return f"File non trovato: {Path(valori[chiave]).name}"
        return None
    return valida


# --- CODESYS -------------------------------------------------------------------------------------
def pagina_codice_st(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        files, avvisi = genera_codice_st(ctx.db, chiudi_export=scelte["chiudi"], apri_file=scelte["apri"])
        for avviso in avvisi:
            esito.avviso(avviso)
        for path in files:
            esito.info(f"Scritto {Path(path).name}")
        esito.ok("File TXT generati correttamente." + (" Aperti in Notepad++." if scelte["apri"] else ""))
        esito.file.extend(files)
        return esito

    return PaginaStrumento(
        parent, "Genera codice ST", "Genera i file Structured Text per PLC e HMI dalle tabelle del database.",
        sottotitolo=_nome_db(ctx), esegui=esegui, testo_azione="Genera", al_termine=ctx.segna_eseguito,
        campi=(Campo("uscita", "Cartella di uscita", "fisso", iniziale=lambda: _cartella_db(ctx), ricorda=False,
                     suggerimento="I file vengono scritti accanto al database."),),
        opzioni=(Opzione("chiudi", "Chiudi in Notepad++ i vecchi export prima di riscriverli"),
                 Opzione("apri", "Apri i file generati in Notepad++")),
    )


def pagina_testi_hmi(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        uscita, resoconto, avvisi = aggiorna_testi_hmi(ctx.db, valori["csv"])
        for riga in resoconto:
            esito.avviso(riga) if "Totale righe" in riga or riga.startswith(" - ") else esito.info(riga)
        for avviso in avvisi:
            esito.ok(avviso) if avviso.startswith("SUCCESSO") else esito.avviso(avviso)
        esito.ok(f"File aggiornato salvato: {uscita}")
        esito.file.append(uscita)
        return esito

    return PaginaStrumento(
        parent, "Testi HMI CODESYS",
        "Copia nel CSV esportato da CODESYS le descrizioni dei parametri, le unità di misura e i testi di "
        "allarmi e warning presi dal database. Il CSV originale non viene modificato: il risultato è "
        "<nome>_modificato.csv nella stessa cartella.",
        sottotitolo=_nome_db(ctx), esegui=esegui, testo_azione="Aggiorna testi", al_termine=ctx.segna_eseguito,
        campi=(Campo("csv", "CSV dei testi", tipi_file=(("File CSV", "*.csv"), ("Tutti i file", "*.*")),
                     titolo_dialogo="Seleziona il file CSV"),),
        valida=_verifica_file("csv"),
    )


def pagina_struttura_io(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        uscita = genera_struttura_io(valori["xml"])
        esito.ok(f"File generato: {uscita}")
        esito.file.append(uscita)
        return esito

    return PaginaStrumento(
        parent, "Struttura IO",
        "Converte l'XML di configurazione dei simboli di CODESYS nella struttura IO in formato YAML. "
        "Il file IO_Struct.yaml viene scritto nella cartella dell'XML. Non usa il database.",
        esegui=esegui, testo_azione="Converti",
        campi=(Campo("xml", "XML configurazione simboli", tipi_file=(("File XML", "*.xml"), ("Tutti i file", "*.*")),
                     titolo_dialogo="Scegli un file XML"),),
        valida=_verifica_file("xml"),
    )


def pagina_invio_dfpack(parent, ctx):
    protocollo = tk.StringVar(parent, "SFTP")

    def valida(valori):
        try:
            select_package(valori["pacchetto"])
        except (OSError, ValueError) as errore:
            return str(errore)
        return None

    def conferma(valori, scelte):
        mode = protocollo.get()
        prompt = (f"File selezionato\n{valori['pacchetto']}\n\n"
                  f"Destinazione\n{valori['indirizzo']} · {mode}\n{REMOTE_PATH}\n\n"
                  "Un pacchetto già presente può essere sostituito. Procedere?")
        if mode == "FTP":
            prompt += "\n\nFTP invia le credenziali in chiaro."
        return messagebox.askyesno("Conferma invio", prompt, parent=parent.winfo_toplevel())

    def esegui(valori, scelte):
        mode = protocollo.get()
        package = select_package(valori["pacchetto"])
        send_package(package, protocol=mode, host=valori["indirizzo"], port=PORTS[mode], username=HMI_USERNAME,
                     password=HMI_PASSWORD, known_hosts=settings_path().with_name("hmi_known_hosts"))
        esito = Esito()
        esito.ok(f"Pacchetto caricato in {REMOTE_PATH} su {valori['indirizzo']} ({mode}).")
        return esito

    pagina = PaginaStrumento(
        parent, "Invia DF_Pack all'HMI",
        f"Carica {PACKAGE_NAME} sull'HMI in {REMOTE_PATH}. Un pacchetto già presente viene sostituito.",
        esegui=esegui, testo_azione="Invia", conferma=conferma, valida=valida,
        campi=(Campo("pacchetto", "Pacchetto", tipi_file=(("Archivio ZIP", "*.zip"), ("Tutti i file", "*.*")),
                     titolo_dialogo=f"Seleziona {PACKAGE_NAME}"),
               Campo("indirizzo", "Indirizzo HMI", "testo", iniziale=DEFAULT_HMI_ADDRESS)),
    )
    # Protocollo sotto gli ingressi, prima delle opzioni/azione.
    riga = ttk.Frame(pagina)
    riga.pack(anchor="w", pady=(8, 0), before=pagina.pulsante.master)
    ttk.Label(riga, text="Protocollo").pack(side="left", padx=(0, 12))
    for mode in PORTS:
        radio = ttk.Radiobutton(riga, text=mode, variable=protocollo, value=mode)
        radio.pack(side="left", padx=(0, 10))
        pagina.controlli.append(radio)
    return pagina


def pagina_apri_pannello(parent, ctx):
    def valida(valori):
        return None if indirizzo_valido(valori["indirizzo"]) else "Scrivi un indirizzo IP valido."

    def esegui(valori, scelte, pagina_web=PAGINA):
        esito = Esito()
        esito.url = controlla_pannello(valori["indirizzo"], pagina_web)
        esito.ok(f"Il pannello risponde: {esito.url}")
        return esito

    def esegui_package_loader(valori, scelte):
        return esegui(valori, scelte, PAGINA_PACKAGE_LOADER)

    def al_termine(esito):
        try:
            apri_nel_browser(esito.url)
        except ErrorePannello as errore:
            pagina.scrivi(str(errore), "errore")

    pagina = PaginaStrumento(
        parent, "Apri pannello HMI",
        f"Apre nel browser la WebVisu del pannello (porta {PORTA}, {PAGINA}) dopo aver controllato che risponda. "
        f"Se l'HMI è in modalità package_loader usa Apri Package Loader ({PAGINA_PACKAGE_LOADER}). "
        "Non usa il database.",
        esegui=esegui, testo_azione="Apri pannello", valida=valida, al_termine=al_termine,
        azione_secondaria=("Apri Package Loader", esegui_package_loader),
        campi=(Campo("indirizzo", "Indirizzo IP", "testo", iniziale=INDIRIZZO_PREDEFINITO, ricorda=False,
                     suggerimento="In VPN scrivi l'IP virtuale del pannello."),),
    )
    return pagina


# --- CLOUD ---------------------------------------------------------------------------------------
def pagina_eventi_jmobile(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        uscita = genera_eventi_jmobile(ctx.db, valori["xml"])
        esito.ok(f"File aggiornato salvato come: {uscita}")
        esito.file.append(uscita)
        return esito

    return PaginaStrumento(
        parent, "Eventi JMobile",
        "Ricrea gli eventi di allarmi e warning per JMobile partendo da ExportedAlarms.xml e dai testi inglesi "
        "delle tabelle ALARMS e WARNINGS. Il risultato è UpdatedAlarms.xml nella cartella dell'XML.",
        sottotitolo=_nome_db(ctx), nota="Funzione in dismissione.", esegui=esegui, testo_azione="Genera XML",
        al_termine=ctx.segna_eseguito,
        campi=(Campo("xml", "ExportedAlarms.xml", tipi_file=(("XML files", "*.xml"),),
                     titolo_dialogo="Seleziona il file ExportedAlarms.xml"),),
        valida=_verifica_file("xml"),
    )


# --- DATABASE ------------------------------------------------------------------------------------
def pagina_confronta(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        target = crea_report_confronto(ctx.db, valori["altro"], valori["report"])
        esito.ok(f"Report salvato in: {target}")
        esito.file.append(str(target))
        return esito

    def al_termine(esito):
        if pagina.scelte()["apri"] and esito.file:
            webbrowser.open(Path(esito.file[-1]).as_uri())

    def proponi_report(*_):
        altro = pagina.campi["altro"].get().strip()
        report = pagina.campi["report"]
        if altro and (not report.get().strip() or report.get().strip() == proponi_report.ultimo):
            proposta = str(Path(ctx.db).parent / nome_report(ctx.db, altro))
            proponi_report.ultimo = proposta
            report.set(proposta)
    proponi_report.ultimo = ""

    pagina = PaginaStrumento(
        parent, "Confronta database",
        "Confronta il database corrente con un secondo database e salva un report HTML con dati e regole.",
        sottotitolo=_nome_db(ctx), esegui=esegui, testo_azione="Confronta", al_termine=al_termine,
        campi=(Campo("altro", "Secondo database", tipi_file=DATABASE_SQLITE,
                     titolo_dialogo="Seleziona il secondo database SQLite"),
               Campo("report", "Report HTML", "salva", tipi_file=(("Report HTML", "*.html"),), estensione=".html",
                     titolo_dialogo="Salva il report di confronto", ricorda=False)),
        opzioni=(Opzione("apri", "Apri il report appena creato"),),
        valida=_verifica_file("altro"),
    )
    pagina.campi["altro"].trace_add("write", proponi_report)
    proponi_report()
    return pagina


def pagina_esporta_excel(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        export_workbook(ctx.db, valori["xlsx"])
        esito.ok(f"Esportazione completata in: {valori['xlsx']}")
        esito.file.append(valori["xlsx"])
        return esito

    return PaginaStrumento(
        parent, "Esporta in Excel", "Esporta dati e schema del database in un file Excel.",
        sottotitolo=_nome_db(ctx), esegui=esegui, testo_azione="Esporta", al_termine=ctx.segna_eseguito,
        campi=(Campo("xlsx", "File Excel", "salva", tipi_file=(("Excel Workbook", "*.xlsx"),), estensione=".xlsx",
                     titolo_dialogo="Salva il file Excel", ricorda=False,
                     iniziale=lambda: str(Path(ctx.db).with_suffix(".xlsx"))),),
    )


def pagina_crea_db(parent, ctx):
    def esegui(valori, scelte):
        esito = Esito()
        formato_precedente = crea_database_da_excel(valori["xlsx"], valori["db"])
        esito.ok(f"Importazione completata in: {valori['db']}")
        if formato_precedente:
            esito.avviso("Formato Excel precedente. Il file contiene solo i dati delle tabelle.")
        esito.file.append(valori["db"])
        esito.azioni.append(("Usa questo DB", lambda: ctx.db_path_var.set(valori["db"])))
        return esito

    return PaginaStrumento(
        parent, "Crea DB da Excel",
        "Ricrea un database SQLite da un file Excel esportato con questo programma (anche nel formato "
        "precedente). Non usa il database selezionato.",
        esegui=esegui, testo_azione="Crea database",
        campi=(Campo("xlsx", "File Excel", tipi_file=(("Excel Workbook", "*.xlsx"),), titolo_dialogo="Scegli il file Excel"),
               Campo("db", "Nuovo database", "salva", tipi_file=(("Database SQLite", "*.db"),), estensione=".db",
                     titolo_dialogo="Salva il database SQLite", ricorda=False)),
        valida=_verifica_file("xlsx"),
    )
