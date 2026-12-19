$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python -m PyInstaller --noconfirm --onefile --windowed `
        --name 'h1r0 wave' --icon 'assets/app_icon.ico' `
        --add-data 'assets;assets' --collect-submodules winrt `
        --collect-submodules pycaw main.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
    python package_wave.py
    if ($LASTEXITCODE -ne 0) { throw "Portable packaging failed" }
} finally {
    Pop-Location
}
