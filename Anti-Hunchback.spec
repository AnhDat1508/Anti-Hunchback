# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs


mediapipe_datas = collect_data_files('mediapipe', includes=['tasks/c/*'])
# collect_data_files skips .so files, so the Linux library must be added as a binary.
mediapipe_binaries = collect_dynamic_libs('mediapipe.tasks.c')

a = Analysis(
    ['app/gui_main.py'],
    pathex=[],
    binaries=mediapipe_binaries,
    datas=[
        ('app/ui/main_window.ui', 'app/ui'),
        ('app/pose_landmarker.task', 'app'),
        *mediapipe_datas,
    ],
    hiddenimports=['mediapipe.tasks.c'],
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
    [],
    exclude_binaries=True,
    name='Anti-Hunchback',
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
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Anti-Hunchback',
)
app = BUNDLE(
    coll,
    name='Anti-Hunchback.app',
    icon=None,
    bundle_identifier=None,
    info_plist={
        'NSCameraUsageDescription': 'Anti-Hunchback uses the camera to analyze your posture.',
    },
)
