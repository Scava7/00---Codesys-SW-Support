"""Prepara la versione prima della build PyInstaller.

Viene eseguito automaticamente da Codesys_Support.spec, quindi basta lanciare:
    pyinstaller Codesys_Support.spec
Si può anche lanciare a mano (python versione_build.py) per vedere quale versione verrà usata.
"""
import os
import sys

from Modules.UI.versione import VERSIONE_SCONOSCIUTA, descrivi_da_git, numeri_versione

NOME_PRODOTTO = "Codesys Support"
AZIENDA = "Dragflow"


def _file_versione_exe(versione):
    numeri = numeri_versione(versione)
    testi = [
        ("CompanyName", AZIENDA),
        ("FileDescription", NOME_PRODOTTO),
        ("FileVersion", versione),
        ("InternalName", NOME_PRODOTTO),
        ("OriginalFilename", f"{NOME_PRODOTTO}.exe"),
        ("ProductName", NOME_PRODOTTO),
        ("ProductVersion", versione),
    ]
    stringhe = ",\n          ".join(f"StringStruct({chiave!r}, {valore!r})" for chiave, valore in testi)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numeri}, prodvers={numeri}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('041004B0', [
          {stringhe}
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [0x0410, 1200])])
  ]
)
"""


def prepara_versione(cartella=os.path.dirname(os.path.abspath(__file__))):
    """Scrive Modules/UI/_versione_build.py e build/versione_exe.txt; restituisce (versione, file per l'exe)."""
    versione = descrivi_da_git(cartella) or VERSIONE_SCONOSCIUTA
    if versione.endswith("-dirty"):
        print(f"ATTENZIONE: modifiche non committate, la build sarà marcata come {versione}", file=sys.stderr)

    with open(os.path.join(cartella, "Modules", "UI", "_versione_build.py"), "w", encoding="utf-8") as file:
        file.write(f'# Generato da versione_build.py: non modificare e non committare.\nVERSIONE = "{versione}"\n')

    cartella_build = os.path.join(cartella, "build")
    os.makedirs(cartella_build, exist_ok=True)
    file_exe = os.path.join(cartella_build, "versione_exe.txt")
    with open(file_exe, "w", encoding="utf-8") as file:
        file.write(_file_versione_exe(versione))
    return versione, file_exe


if __name__ == "__main__":
    print(prepara_versione()[0])
