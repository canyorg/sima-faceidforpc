# Builds dist\Sima.exe. Needs Python 3.12 or newer.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install -q --require-hashes -r requirements.txt
$env:PYTHONPATH = ".."
python -c "from pathlib import Path; from sima.models import fetch; fetch('yunet', Path('build/models'))"
python -c "from sima_windows.drawing import mark; mark(256).save('build/sima.ico', sizes=[(16,16),(32,32),(48,48),(256,256)])"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Sima --icon (Resolve-Path build/sima.ico) `
    --paths .. --add-data "$((Resolve-Path build/models).Path);models" --collect-submodules pystray --specpath build launcher.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
