# Build from repository root: python -m PyInstaller --clean --noconfirm NewtonLab.spec
from PyInstaller.utils.hooks import collect_data_files

a = Analysis(
    ['backend/main.py'], pathex=['.'],
    binaries=[],
    datas=[('frontend/dist', 'frontend/dist')] + collect_data_files('webview'),
    hiddenimports=['backend._native', 'webview.platforms.edgechromium', 'webview.platforms.winforms'],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['pytest', 'tkinter'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name='NewtonLab', debug=False, bootloader_ignore_signals=False,
          strip=False, upx=False, console=False, disable_windowed_traceback=False)
