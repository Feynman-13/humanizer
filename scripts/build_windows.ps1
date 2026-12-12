# Build the Windows one-file executable and a distributable zip.
# Requires Python 3.10+ on PATH (or pass -Python "C:\path\to\python.exe").

param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

& $Python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ required'"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10+ required" }

& $Python -m pip install --disable-pip-version-check -e ".[desktop]"
if ($LASTEXITCODE -ne 0) { throw "dependency install failed" }

& $Python -m PyInstaller --noconfirm --clean packaging\humanizer.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

$exe = "dist\Humanizer Studio.exe"
if (-not (Test-Path $exe)) { throw "missing $exe" }

$zip = "dist\Humanizer-Studio-Windows.zip"
if (Test-Path $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path $exe, "README.md", "LICENSE" -DestinationPath $zip

Write-Host "Built $exe"
Write-Host "Packaged $zip"
