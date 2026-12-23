# -*- mode: python ; coding: utf-8 -*-
# Build: pyinstaller Codesys_Support.spec  (la versione viene presa dal tag git vX.Y.Z)
import sys

sys.path.insert(0, SPECPATH)
from versione_build import prepara_versione

VERSIONE, FILE_VERSIONE_EXE = prepara_versione(SPECPATH)
print(f"Versione della build: {VERSIONE}")

a = Analysis(
    ['Codesys_Support.py'],
    pathex=[],
    binaries=[],
    datas=[
    ('Modules/UI/logo_dragflow.png', '.'),
    ('logo_codesys_support.ico', '.'),
    ('database_validation.toml', '.'),
    ('Modules/JMobile_Events/JMobile_Event_Template.xml', 'Modules/JMobile_Events'),
    ],
    hiddenimports=['Modules.UI._versione_build'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Codesys Support',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='logo_codesys_support.ico',
    version=FILE_VERSIONE_EXE,
)
