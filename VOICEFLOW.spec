# -*- mode: python ; coding: utf-8 -*-

block_cipher = None
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_data_files

vosk_binaries = collect_dynamic_libs('vosk')
vosk_datas = collect_data_files('vosk')

a = Analysis(
    ['voiceflow_desktop.py'],
    pathex=[],
    binaries=vosk_binaries,
    datas=[('templates', 'templates'), ('static', 'static'), ('models/vosk-model-en', 'models/vosk-model-en')] + vosk_datas,
    hiddenimports=['bcrypt', 'clr_loader', 'webview', 'vosk'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['mysql', 'mysql.connector'],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='VoiceFlow',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
