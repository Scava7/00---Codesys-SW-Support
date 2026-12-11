"""Versione dell'applicazione, ricavata dai tag git nel formato vMAJOR.MINOR.PATCH.

Per rilasciare una nuova versione basta creare il tag (es. ``git tag v2.2.0``) e ricompilare:
la build scrive la versione in ``_versione_build.py`` (non versionato) e nelle proprietà dell'exe.
Eseguendo da sorgente la versione viene letta direttamente da git.
"""
import os
import re
import subprocess
import sys

CARTELLA_PROGETTO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VERSIONE_SCONOSCIUTA = "sviluppo"


def descrivi_da_git(cartella=CARTELLA_PROGETTO):
    """Restituisce es. '2.1.0', '2.1.0-3-gabc1234' (3 commit dopo il tag) o '2.1.0-dirty'
    (modifiche non committate); None se git o un tag di versione non sono disponibili."""
    try:
        risultato = subprocess.run(
            ["git", "describe", "--tags", "--dirty", "--match", "v[0-9]*"],
            cwd=cartella, capture_output=True, text=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if risultato.returncode != 0:
        return None
    return risultato.stdout.strip().removeprefix("v") or None


def numeri_versione(versione):
    """Quattro interi per le proprietà del file exe: (major, minor, patch, commit dopo il tag)."""
    trovato = re.match(r"(\d+)\.(\d+)\.(\d+)(?:-(\d+)-g[0-9a-f]+)?", versione)
    if not trovato:
        return (0, 0, 0, 0)
    return tuple(int(numero or 0) for numero in trovato.groups())


def versione_app():
    """Versione da mostrare nell'interfaccia."""
    if not getattr(sys, "frozen", False):
        versione = descrivi_da_git()
        if versione:
            return versione
    try:
        from Modules.UI._versione_build import VERSIONE
        return VERSIONE
    except ImportError:
        return VERSIONE_SCONOSCIUTA
