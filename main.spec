# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['run_main.py'],
    pathex=[],  # 这里添加 src 路径
    binaries=[],
    datas=[
        ('src', 'src'),  # src 整个目录打包
    ],
    hiddenimports=[
        'fastapi',
        'fastapi.staticfiles', 
        'fastapi.responses',
        'fastapi.middleware.cors',
        'uvicorn',
        'uvicorn.loop',
        'uvicorn.logging',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.websockets',
        'uvicorn.transports',
        'websockets',
        'websockets.asyncio',
        'webview',
        'multipart',
        'asyncio',
        'asyncio.events',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='file_sender_bypy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='file_sender_bypy',
)