import errno
import ftplib
import os
import posixpath
import stat
from contextlib import suppress
from pathlib import Path
from uuid import uuid4
from zipfile import is_zipfile


PACKAGE_NAME = "DF_Pack.zip"
REMOTE_DIRECTORY = "/home/Dragflow_Package"
REMOTE_PATH = posixpath.join(REMOTE_DIRECTORY, PACKAGE_NAME)
PORTS = {"SFTP": 22, "FTP": 21}
TIMEOUT = 12


def _validate_name(path):
    if path.name != PACKAGE_NAME:
        raise ValueError(f"Seleziona un file chiamato esattamente {PACKAGE_NAME}.")


def select_package(path):
    path = Path(path)
    _validate_name(path)
    with path.open("rb") as package:
        _validate_archive(package)
    return path


def _validate_archive(package):
    if not is_zipfile(package):
        raise ValueError(f"Il file {PACKAGE_NAME} non è un archivio ZIP leggibile.")
    package.seek(0)


def _upload_then_publish(upload, publish, remove, *, directory=""):
    temporary = posixpath.join(directory, f".{PACKAGE_NAME}.{uuid4().hex}.part")
    try:
        upload(temporary)
        publish(temporary)
    except Exception:
        with suppress(Exception):
            remove(temporary)
        raise


def _replace_with_backup(temporary, target, rename, remove):
    backup = temporary + ".previous"
    rename(target, backup)
    try:
        rename(temporary, target)
    except Exception:
        try:
            rename(backup, target)
        except Exception as error:
            location = posixpath.join(REMOTE_DIRECTORY, backup)
            raise OSError(f"Impossibile ripristinare il pacchetto precedente. Copia sull’HMI in {location}.") from error
        raise
    with suppress(Exception):
        remove(backup)


def _send_sftp(package, size, host, port, username, password, known_hosts):
    try:
        import paramiko
    except ModuleNotFoundError as error:
        raise RuntimeError("Per usare SFTP, installa le dipendenze in requirements.txt.") from error

    with paramiko.SSHClient() as ssh:
        ssh.load_system_host_keys()
        if not known_hosts.exists():
            known_hosts.touch(exist_ok=True)
        ssh.load_host_keys(str(known_hosts))
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            ssh.connect(host, port=port, username=username, password=password, timeout=TIMEOUT,
                        banner_timeout=TIMEOUT, auth_timeout=TIMEOUT, channel_timeout=TIMEOUT,
                        look_for_keys=False, allow_agent=False)
        except paramiko.BadHostKeyException as error:
            raise OSError(f"La chiave SSH dell’HMI {host} è diversa da quella registrata. Invio interrotto.") from error
        with ssh.open_sftp() as sftp:
            sftp.get_channel().settimeout(TIMEOUT)

            def upload(name):
                attributes = sftp.putfo(package, name, file_size=size, confirm=True)
                if attributes.st_size != size:
                    raise OSError("La dimensione caricata sull’HMI è diversa da quella del file selezionato.")

            def publish(name):
                try:
                    sftp.posix_rename(name, REMOTE_PATH)
                except OSError as error:
                    unsupported = error.errno in {errno.ENOSYS, errno.EOPNOTSUPP}
                    reason = str(error).lower()
                    if not unsupported and "unsupported" not in reason and "not supported" not in reason:
                        raise
                else:
                    return

                try:
                    current = sftp.lstat(REMOTE_PATH)
                except FileNotFoundError:
                    sftp.rename(name, REMOTE_PATH)
                    return
                if current.st_mode is None or not stat.S_ISREG(current.st_mode):
                    raise OSError(f"La destinazione {REMOTE_PATH} non è un file regolare.")
                _replace_with_backup(name, REMOTE_PATH, sftp.rename, sftp.remove)

            _upload_then_publish(upload, publish, sftp.remove, directory=REMOTE_DIRECTORY)


def _send_ftp(package, size, host, port, username, password):
    with ftplib.FTP(timeout=TIMEOUT) as ftp:
        ftp.connect(host, port)
        ftp.login(username, password)
        ftp.cwd(REMOTE_DIRECTORY)

        def upload(name):
            ftp.storbinary(f"STOR {name}", package)
            if package.tell() != size:
                raise OSError("La dimensione del file è cambiata durante l’invio.")

        def publish(name):
            try:
                ftp.rename(name, PACKAGE_NAME)
            except ftplib.error_perm as error:
                if not str(error).startswith("550"):
                    raise
                try:
                    existing_size = ftp.size(PACKAGE_NAME)
                except ftplib.error_perm:
                    raise error
                if existing_size is None:
                    raise
                _replace_with_backup(name, PACKAGE_NAME, ftp.rename, ftp.delete)

        _upload_then_publish(upload, publish, ftp.delete)


def send_package(path, *, protocol, host, port, username, password, known_hosts):
    path = Path(path)
    _validate_name(path)
    with path.open("rb") as package:
        _validate_archive(package)
        size = os.fstat(package.fileno()).st_size
        if protocol == "SFTP":
            _send_sftp(package, size, host, port, username, password, known_hosts)
        elif protocol == "FTP":
            _send_ftp(package, size, host, port, username, password)
        else:
            raise ValueError("Seleziona SFTP o FTP.")
