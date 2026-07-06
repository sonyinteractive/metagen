# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    [
        os.path.join(SPECPATH, '..', 'metagen.py'),
    ],
    pathex=[os.path.abspath(os.path.join(SPECPATH, '..'))],
    binaries=[],
    datas=[
        (os.path.join(SPECPATH, '..', 'Data', 'template.metagen'), 'Data'),
        (os.path.join(SPECPATH, '..', 'Data', 'ContextMappings.json'), 'Data'),
        (os.path.join(SPECPATH, '..', 'UIContent'), 'UIContent'),
    ],
    hiddenimports=[],
    hookspath=[SPECPATH],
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
    [],
    exclude_binaries=True,
    name='metagen',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='metagen',
)
