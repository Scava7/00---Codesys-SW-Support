"""Costruisce il catalogo tags.json del gateway IG502 dalle regole cloud del database macchina.

Regole lette dal DB (schema 26.03.00):
- tabelle con colonna send_to_cloud: si esportano le righe con send_to_cloud = 1;
- ALARMS e WARNINGS: si esportano sempre, come BOOL a variazione con antispam di 5 s;
- tag_ID: testo di esattamente 5 cifre, univoco in tutto il database;
- thresh_type ABS/PER con thresh_value, PER richiede full_scale_value (numero o nome di una tag);
- anti_spam_filter_s: intervallo minimo in secondi tra due invii della stessa tag.
"""

import json
import math
import re
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, field

from Modules.DB_Excel.sqlite_workbook import identifier, read_only_database

TABELLE_EVENTI = ("ALARMS", "WARNINGS")
ANTISPAM_EVENTI_S = 5
NOMI_SPARE = {"x_spare", "i_spare", "di_spare", "r_spare", "s_spare"}
TAG_ID = re.compile(r"[0-9]{5}")
TIPI_SOGLIA = ("ON_CHANGE", "ABS", "PER")


@dataclass
class RigaDaCorreggere:
    tabella: str
    n: object
    global_variable: str
    problemi: dict

    def testo(self):
        dettagli = " · ".join(f"{campo}: {motivo}" for campo, motivo in self.problemi.items())
        return f"{self.tabella}[{self.n}] · {self.global_variable or '—'} · {dettagli}"


@dataclass
class Catalogo:
    tags: list
    abilitate: int
    da_correggere: list
    fondi_scala: int
    eventi_ignorati: list = field(default_factory=list)

    @property
    def esportabili(self):
        return sum(tag["send_to_cloud"] for tag in self.tags)

    @property
    def valido(self):
        return bool(self.tags) and not self.da_correggere

    def json(self):
        return json.dumps({"tags": self.tags}, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _vuoto(valore):
    return valore is None or isinstance(valore, str) and not valore.strip()


def _testo(valore):
    return valore.strip() if isinstance(valore, str) else valore


def _numero_non_negativo(valore):
    return type(valore) in (int, float) and math.isfinite(valore) and valore >= 0


def _tag_id(valore):
    if isinstance(valore, str) and TAG_ID.fullmatch(valore.strip()):
        return valore.strip()
    return None


def _leggi_righe(db):
    """Ritorna (righe cloud [(tabella, riga)], conteggio tag_ID su tutto il DB)."""
    tabelle = [nome for (nome,) in db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    righe, conteggio_id = [], Counter()
    for tabella in tabelle:
        colonne = {riga[1] for riga in db.execute(f"PRAGMA table_info({identifier(tabella)})")}
        ordine = " ORDER BY n" if "n" in colonne else ""
        evento = tabella.upper() in TABELLE_EVENTI
        if "tag_ID" in colonne:
            conteggio_id.update(
                tag_id for (valore,) in db.execute(f'SELECT "tag_ID" FROM {identifier(tabella)}')
                if (tag_id := _tag_id(valore)) is not None
            )
        if not evento and "send_to_cloud" not in colonne:
            continue
        cursore = db.execute(f"SELECT * FROM {identifier(tabella)}{ordine}")
        nomi = [descrizione[0] for descrizione in cursore.description]
        for valori in cursore:
            riga = dict(zip(nomi, valori))
            if evento:
                riga.update(send_to_cloud=1, anti_spam_filter_s=ANTISPAM_EVENTI_S, data_type="BOOL",
                            thresh_type="ON_CHANGE", thresh_value=None, full_scale_value=None)
            righe.append((tabella, riga))
    if not righe:
        raise ValueError("Il database non contiene tabelle con la colonna send_to_cloud né ALARMS/WARNINGS.")
    return righe, conteggio_id


def _problemi_tag_id(riga, conteggio_id):
    if "tag_ID" not in riga:
        return {"tag_ID": "colonna mancante nel database"}
    if _vuoto(riga["tag_ID"]):
        return {"tag_ID": "identificativo mancante"}
    tag_id = _tag_id(riga["tag_ID"])
    if tag_id is None:
        return {"tag_ID": "deve essere un testo di esattamente 5 cifre (es. 01000)"}
    if conteggio_id[tag_id] > 1:
        return {"tag_ID": f"identificativo duplicato nel database ({tag_id})"}
    return {}


def _fondo_scala(valore):
    """Ritorna (numero, nome_tag): uno dei due è None."""
    if isinstance(valore, str):
        valore = valore.strip()
        try:
            return float(valore), None
        except ValueError:
            return None, valore or None
    return valore, None


def _problemi_riga(riga, nomi_abilitati, conteggio_id):
    problemi = _problemi_tag_id(riga, conteggio_id)
    nome = _testo(riga.get("global_variable"))
    if not isinstance(nome, str) or not nome or nome.lower() in NOMI_SPARE:
        problemi["global_variable"] = "nome della tag mancante o spare"
    elif nomi_abilitati[nome] > 1:
        problemi["global_variable"] = "nome ripetuto tra le tag abilitate"
    for campo in ("measurment_unit", "exchange_variable"):
        if riga.get(campo) is not None and not isinstance(riga[campo], str):
            problemi[campo] = "deve contenere testo"

    antispam = riga.get("anti_spam_filter_s")
    if antispam is not None and (type(antispam) is not int or antispam < 0):
        problemi["anti_spam_filter_s"] = "deve essere un intero maggiore o uguale a zero"

    tipo = _testo(riga.get("thresh_type")) or "ON_CHANGE"
    soglia = riga.get("thresh_value")
    if tipo not in TIPI_SOGLIA:
        problemi["thresh_type"] = "usa ABS, PER o lascia vuoto (a variazione)"
    elif tipo == "ON_CHANGE":
        if soglia is not None:
            problemi["thresh_value"] = "senza thresh_type la soglia va lasciata vuota"
    else:
        if soglia is None:
            problemi["thresh_value"] = f"soglia mancante per {tipo}"
        elif not _numero_non_negativo(soglia):
            problemi["thresh_value"] = "deve essere un numero maggiore o uguale a zero"
    if tipo == "PER":
        numero, nome_scala = _fondo_scala(riga.get("full_scale_value"))
        if numero is None and nome_scala is None:
            problemi["full_scale_value"] = "fondo scala obbligatorio per PER"
        elif nome_scala is None and (not _numero_non_negativo(numero) or numero == 0):
            problemi["full_scale_value"] = "deve essere un numero maggiore di zero o il nome di una tag"
    return problemi


def _crea_tag(riga):
    tag = {"name": riga["global_variable"].strip(), "tag_ID": _tag_id(riga["tag_ID"]), "send_to_cloud": 1}
    if not _vuoto(riga.get("data_type")):
        tag["data_type"] = riga["data_type"].strip()
    if riga.get("measurment_unit"):
        tag["unit"] = riga["measurment_unit"]
    if riga.get("anti_spam_filter_s") is not None:
        tag["anti_spam_filter_s"] = riga["anti_spam_filter_s"]
    if not _vuoto(riga.get("exchange_variable")):
        tag["exchange_variable"] = riga["exchange_variable"]
    tipo = _testo(riga.get("thresh_type")) or "ON_CHANGE"
    tag["thresh_type"] = tipo
    nome_scala = None
    if tipo != "ON_CHANGE":
        tag["thresh_value"] = riga["thresh_value"]
        if tipo == "PER":
            numero, nome_scala = _fondo_scala(riga.get("full_scale_value"))
            tag["full_scale_value"] = numero if nome_scala is None else nome_scala
    return tag, nome_scala


def costruisci_catalogo(db_path):
    with closing(read_only_database(db_path)) as db:
        db.execute("BEGIN")
        righe, conteggio_id = _leggi_righe(db)

    eventi_ignorati = []
    abilitate = []
    for tabella, riga in righe:
        if riga.get("send_to_cloud") != 1:
            if type(riga.get("send_to_cloud")) is not int:
                abilitate.append((tabella, riga))  # Segnalata come errore più sotto.
            continue
        nome = _testo(riga.get("global_variable"))
        if tabella.upper() in TABELLE_EVENTI and (not nome or nome.lower() in NOMI_SPARE):
            eventi_ignorati.append(f"{tabella}[{riga.get('n')}] · global_variable vuota o spare, non inviata")
            continue
        abilitate.append((tabella, riga))

    nomi_abilitati = Counter(
        nome.strip() for _, riga in abilitate if isinstance(nome := riga.get("global_variable"), str)
    )
    tags, scale_richieste, da_correggere = {}, {}, []
    for tabella, riga in abilitate:
        problemi = _problemi_riga(riga, nomi_abilitati, conteggio_id)
        if type(riga.get("send_to_cloud")) is not int:
            problemi["send_to_cloud"] = "deve essere 0 o 1"
        if problemi:
            da_correggere.append(RigaDaCorreggere(tabella, riga.get("n"), _testo(riga.get("global_variable")) or "",
                                                  problemi))
            continue
        tag, nome_scala = _crea_tag(riga)
        tags[tag["name"]] = tag
        if nome_scala is not None:
            scale_richieste.setdefault(nome_scala, []).append((tabella, riga.get("n"), tag["name"]))

    # Le tag di fondo scala non abilitate vengono lette dal gateway ma non inviate.
    fondi_scala = []
    for nome_scala, utenti in scale_richieste.items():
        if nome_scala in tags:
            continue
        trovate = [(tabella, riga) for tabella, riga in righe
                   if _testo(riga.get("global_variable")) == nome_scala]
        if len(trovate) != 1:
            motivo = "riferimento duplicato nel database" if trovate else "nessuna tag con questo nome nel database"
            for tabella_utente, n_utente, utente in utenti:
                da_correggere.append(RigaDaCorreggere(tabella_utente, n_utente, utente,
                                                      {"full_scale_value": f"«{nome_scala}»: {motivo}"}))
            continue
        tabella, riga = trovate[0]
        problemi = _problemi_tag_id(riga, conteggio_id)
        if problemi:
            da_correggere.append(RigaDaCorreggere(tabella, riga.get("n"), nome_scala, problemi))
            continue
        fondi_scala.append({"name": nome_scala, "tag_ID": _tag_id(riga["tag_ID"]), "send_to_cloud": 0})

    return Catalogo(list(tags.values()) + fondi_scala, len(abilitate), da_correggere, len(fondi_scala),
                    eventi_ignorati)
