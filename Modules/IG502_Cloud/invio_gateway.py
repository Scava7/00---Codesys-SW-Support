"""Invio via SFTP dei file di configurazione all'IG502 (modalità sviluppatore, porta 222).

Da provare sul campo: richiede «Enable Developer mode» in System → Access Tools.
Dopo l'invio l'app del gateway va riavviata dalla pagina Python Edge Computing → App List.
"""

import errno
import posixpath
import stat
from contextlib import suppress
from uuid import uuid4

PORTA_SSH = 222
TEMPO_MASSIMO_S = 12


def _crea_cartelle(sftp, cartella, permessi=None):
    attuale = "/"
    for parte in cartella.strip("/").split("/"):
        attuale = posixpath.join(attuale, parte)
        try:
            info = sftp.stat(attuale)
        except FileNotFoundError:
            sftp.mkdir(attuale)
        else:
            if not stat.S_ISDIR(info.st_mode):
                raise OSError(f"{attuale} sul gateway non è una cartella.")
    if permessi is not None:
        sftp.chmod(cartella, permessi)


def _carica(sftp, remoto, contenuto, privato):
    temporaneo = f"{remoto}.{uuid4().hex}.part"
    try:
        with sftp.open(temporaneo, "wb") as stream:
            if privato:
                stream.chmod(0o600)
            stream.write(contenuto)
        if sftp.stat(temporaneo).st_size != len(contenuto):
            raise OSError(f"Dimensione diversa dopo il caricamento di {remoto}.")
        try:
            sftp.posix_rename(temporaneo, remoto)
        except OSError as errore:
            testo = str(errore).lower()
            if errore.errno not in {errno.ENOSYS, errno.EOPNOTSUPP} and "support" not in testo:
                raise
            # Server senza estensione posix-rename: sostituzione in due passi.
            with suppress(FileNotFoundError):
                sftp.remove(remoto)
            sftp.rename(temporaneo, remoto)
    except Exception:
        with suppress(Exception):
            sftp.remove(temporaneo)
        raise


def invia_al_gateway(files, *, host, password, username, port=PORTA_SSH, known_hosts):
    """files: [(relativo, remoto, contenuto, privato)] come da configurazione.file_da_installare."""
    try:
        import paramiko
    except ModuleNotFoundError as errore:
        raise RuntimeError("Per usare SFTP, installa le dipendenze in requirements.txt.") from errore

    with paramiko.SSHClient() as ssh:
        ssh.load_system_host_keys()
        known_hosts.touch(exist_ok=True)
        ssh.load_host_keys(str(known_hosts))
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            ssh.connect(host, port=port, username=username, password=password, timeout=TEMPO_MASSIMO_S,
                        banner_timeout=TEMPO_MASSIMO_S, auth_timeout=TEMPO_MASSIMO_S,
                        channel_timeout=TEMPO_MASSIMO_S, look_for_keys=False, allow_agent=False)
        except paramiko.AuthenticationException as errore:
            raise OSError(f"Password rifiutata da {host}. Se hai riattivato Developer mode la password è cambiata: "
                          "aggiornala in Modules/IG502_Cloud/credenziali_gateway.py.") from errore
        except paramiko.BadHostKeyException as errore:
            raise OSError(f"La chiave SSH del gateway {host} è diversa da quella registrata. Invio interrotto.") from errore
        except OSError as errore:
            raise OSError(f"Impossibile collegarsi a {host}:{port}. Controlla l'indirizzo dell'IG502 e che "
                          "Developer mode sia attivo.") from errore
        with ssh.open_sftp() as sftp:
            sftp.get_channel().settimeout(TEMPO_MASSIMO_S)
            cartelle = {}
            for _, remoto, _, privato in files:
                cartella = posixpath.dirname(remoto)
                cartelle[cartella] = cartelle.get(cartella, False) or privato
            for cartella, privata in cartelle.items():
                _crea_cartelle(sftp, cartella, 0o700 if privata else None)
            for _, remoto, contenuto, privato in files:
                _carica(sftp, remoto, contenuto, privato)
