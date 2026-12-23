# -*- mode: python ; coding: utf-8 -*-
# Build: pyinstaller Pannello_HMI.spec  (programma a parte, indipendente da Codesys Support)
a = Analysis(
    ['Pannello_HMI.py'],
    pathex=[],
    binaries=[],
    datas=[('icona_pannello_hmi.ico', '.')],
    hiddenimports=[],
    excludes=['PIL', 'numpy', 'pandas', 'ssl', '_ssl', '_hashlib', 'bz2', 'lzma', 'unittest', 'pydoc'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Pannello HMI',
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon='icona_pannello_hmi.ico',
)
