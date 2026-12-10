"""Legge lo ZIP del dispositivo Scaleway (secrets.conf e certificati PEM).

Struttura attesa:
    secrets.conf            mqtt_host, mqtt_port, mqtt_client_id, mqtt_*_path
    certs/<CA>.pem          CA del broker
    certs/cidNN-crt.pem     certificato del dispositivo
    certs/cidNN-key.pem     chiave privata del dispositivo

Il cid è il numero che segue «cid» nei nomi dei file indicati da
mqtt_client_cert_path e mqtt_client_key_path.
"""

import posixpath
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

CHIAVI_OBBLIGATORIE = ("mqtt_client_id", "mqtt_ca_cert_path", "mqtt_client_cert_path", "mqtt_client_key_path")
CID = re.compile(r"cid0*([0-9]+)", re.IGNORECASE)
CLIENT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
DIMENSIONE_MASSIMA = 1024 * 1024


@dataclass(frozen=True)
class PacchettoDispositivo:
    percorso: Path
    client_id: str
    cid: int
    host: str
    port: int
    certificati: dict  # ruolo ("ca_cert", "client_cert", "client_key") -> (nome file, contenuto bytes)

    @property
    def client_id_abbreviato(self):
        return f"{self.client_id[:8]}…{self.client_id[-4:]}"


def _leggi_conf(testo):
    valori = {}
    for numero, riga in enumerate(testo.splitlines(), start=1):
        riga = riga.strip()
        if not riga or riga.startswith(("#", ";", "[")):
            continue
        if "=" not in riga:
            raise ValueError(f"secrets.conf, riga {numero}: manca il segno =")
        chiave, valore = riga.split("=", 1)
        valori[chiave.strip()] = valore.strip().strip('"').strip("'")
    return valori


def _membro(archivio, nome):
    """Trova un file nello ZIP per nome, anche se lo ZIP ha una cartella di primo livello."""
    nome = nome.replace("\\", "/").lstrip("/")
    candidati = [info for info in archivio.infolist() if not info.is_dir()
                 and (info.filename == nome or info.filename.endswith("/" + nome))]
    if len(candidati) != 1:
        motivo = "non trovato" if not candidati else "presente più volte"
        raise ValueError(f"Nello ZIP il file {nome} è {motivo}.")
    if candidati[0].file_size > DIMENSIONE_MASSIMA:
        raise ValueError(f"Il file {nome} nello ZIP è troppo grande.")
    return archivio.read(candidati[0])


def _cid_da_percorso(percorso, chiave):
    trovato = CID.search(posixpath.basename(percorso))
    if trovato is None:
        raise ValueError(f"secrets.conf: {chiave} non contiene «cid» seguito dal numero ({percorso}).")
    return int(trovato.group(1))


def leggi_pacchetto(percorso):
    percorso = Path(percorso)
    try:
        with zipfile.ZipFile(percorso) as archivio:
            conf = _leggi_conf(_membro(archivio, "secrets.conf").decode("utf-8-sig"))
            mancanti = [chiave for chiave in CHIAVI_OBBLIGATORIE if not conf.get(chiave)]
            if mancanti:
                raise ValueError("secrets.conf non contiene: " + ", ".join(mancanti))
            if conf.get("mqtt_use_tls", "true").lower() not in ("true", "1", "yes", "on"):
                raise ValueError("secrets.conf: mqtt_use_tls deve essere true, il gateway usa solo TLS.")

            client_id = conf["mqtt_client_id"]
            if not CLIENT_ID.fullmatch(client_id):
                raise ValueError("secrets.conf: mqtt_client_id non è un Device ID Scaleway (UUID).")
            cid_cert = _cid_da_percorso(conf["mqtt_client_cert_path"], "mqtt_client_cert_path")
            cid_key = _cid_da_percorso(conf["mqtt_client_key_path"], "mqtt_client_key_path")
            if cid_cert != cid_key:
                raise ValueError(f"Il cid del certificato ({cid_cert}) è diverso da quello della chiave ({cid_key}).")

            certificati = {}
            for ruolo, chiave in (("ca_cert", "mqtt_ca_cert_path"), ("client_cert", "mqtt_client_cert_path"),
                                  ("client_key", "mqtt_client_key_path")):
                nome = posixpath.basename(conf[chiave].replace("\\", "/"))
                contenuto = _membro(archivio, f"certs/{nome}")
                if b"-----BEGIN " not in contenuto:
                    raise ValueError(f"Il file certs/{nome} non è un PEM valido.")
                certificati[ruolo] = nome, contenuto
    except zipfile.BadZipFile as errore:
        raise ValueError(f"{percorso.name} non è un archivio ZIP leggibile.") from errore

    try:
        port = int(conf.get("mqtt_port", "8883"))
    except ValueError as errore:
        raise ValueError("secrets.conf: mqtt_port deve essere un numero.") from errore
    return PacchettoDispositivo(percorso, client_id, cid_cert, conf.get("mqtt_host") or "iot.fr-par.scw.cloud",
                                port, certificati)
