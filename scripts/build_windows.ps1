$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $RootDir

if (Test-Path ".venv\Scripts\pyinstaller.exe") {
    $PyInstaller = ".venv\Scripts\pyinstaller.exe"
} else {
    $PyInstaller = "pyinstaller"
}

Write-Host "==> Building YT Downloader.exe with PyInstaller..."
& $PyInstaller --noconfirm --clean scripts\yt_downloader.spec

$ExePath = Join-Path $RootDir "dist\YT Downloader\YT Downloader.exe"
if (Test-Path $ExePath) {
    Write-Host "==> Built: $ExePath"
} else {
    Write-Error "Build completed but expected executable was not found at $ExePath"
}

# Optional installer step (Inno Setup):
# 1. Install Inno Setup 6 (https://jrsoftware.org/isinfo.php)
# 2. Point an .iss script at dist\YT Downloader\* with MainBinary="YT Downloader.exe"
# 3. Run: iscc installer\yt_downloader.iss
