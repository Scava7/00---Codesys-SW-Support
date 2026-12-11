"""config.json del gateway e salvataggio dei file da installare sull'IG502."""

import json
import os
import posixpath
from pathlib import Path
from tempfile import NamedTemporaryFile

from Modules.Parameters_Import.opcua_import import IP_ADDRESS, NODE_PREFIX

APP_GATEWAY = "ig502_scaleway_opcua"
CARTELLA_CONFIG = f"/var/user/app/config/{APP_GATEWAY}"
# I certificati stanno nella cartella di configurazione: reimportare l'app cancella /var/user/app/<app>/.
CARTELLA_CERTIFICATI = f"{CARTELLA_CONFIG}/certs"
NAMESPACE_PREDEFINITO = 4
PORTA_OPCUA = 4840


def endpoint_opcua(indirizzo):
    return f"opc.tcp://{indirizzo.strip() or IP_ADDRESS}:{PORTA_OPCUA}"


def crea_config(pacchetto, *, indirizzo_hmi=IP_ADDRESS, namespace=NAMESPACE_PREDEFINITO):
    tls = {ruolo: posixpath.join(CARTELLA_CERTIFICATI, nome) for ruolo, (nome, _) in pacchetto.certificati.items()}
    return {
        "opcua": {
            "endpoint": endpoint_opcua(indirizzo_hmi),
            "node_id_prefix": f"ns={namespace};s={NODE_PREFIX}",
            "tag_catalog": "tags.json",
            "sample_interval_s": 1,
            "timeout_seconds": 3,
            "batch_size": 32,
        },
        "gnss": {
            "nmea_host": "127.0.0.1",
            "nmea_port": 10001,
            "interval_seconds": 60,
            "max_nmea_age_seconds": 5,
        },
        "modem": {
            "sample_interval_s": 5,
            "traffic_interval_s": 60,
        },
        "mqtt": {
            "batch_interval_s": 10,
            "refresh_min_interval_s": 86400,
            "spool_max_bytes": 1024 ** 3,
            "spool_min_free_bytes": 512 * 1024 ** 2,
            "host": pacchetto.host,
            "port": pacchetto.port,
            "client_id": pacchetto.client_id,
            "kind": "retrofit",
            "cid": pacchetto.cid,
            "topic": "data",
            "qos": 1,
            "keepalive_seconds": 30,
            "queue_size": 4,
            "reconnect_min_seconds": 1,
            "reconnect_max_seconds": 30,
            "tls": {ruolo: tls[ruolo] for ruolo in ("ca_cert", "client_cert", "client_key")},
        },
    }


def config_json(config):
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def file_da_installare(catalogo, config, pacchetto):
    """Ritorna [(percorso relativo locale, percorso remoto, contenuto bytes, privato)]."""
    files = [
        ("tags.json", posixpath.join(CARTELLA_CONFIG, "tags.json"), catalogo.json().encode("utf-8"), False),
        ("config.json", posixpath.join(CARTELLA_CONFIG, "config.json"), config_json(config).encode("utf-8"), False),
    ]
    for nome, contenuto in pacchetto.certificati.values():
        files.append((f"certs/{nome}", posixpath.join(CARTELLA_CERTIFICATI, nome), contenuto, True))
    return files


def _scrivi_atomico(destinazione, contenuto):
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    temporaneo = None
    try:
        with NamedTemporaryFile(dir=destinazione.parent, delete=False) as stream:
            temporaneo = Path(stream.name)
            stream.write(contenuto)
        os.replace(temporaneo, destinazione)
    finally:
        if temporaneo is not None:
            temporaneo.unlink(missing_ok=True)


def salva_file(cartella, files):
    cartella = Path(cartella)
    if not cartella.is_dir():
        raise ValueError(f"La cartella {cartella} non esiste.")
    scritti = []
    for relativo, _, contenuto, _ in files:
        destinazione = cartella / relativo
        _scrivi_atomico(destinazione, contenuto)
        scritti.append(destinazione)
    return scritti
