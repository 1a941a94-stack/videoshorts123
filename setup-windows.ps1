[CmdletBinding()]
param([switch]$InstallDependencies, [switch]$NoShortcut)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot 'windows-tools.ps1')
Refresh-ClipPath

if (!(Test-Path '.venv\Scripts\python.exe')) {
    $base = Find-ClipPython
    if (-not $base -and $InstallDependencies) {
        Install-ClipPackage 'Python.Python.3.12'
        $base = Find-ClipPython
    }
    if (-not $base) { throw 'Python 3.12 is required. Use Install-ClipFactory.cmd to install missing dependencies.' }
    & $base -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed' }
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -c 'import sys; assert sys.version_info[:2]==(3,12)'
if ($LASTEXITCODE -ne 0) { throw 'Existing .venv must use Python 3.12; preserve your data and recreate only the virtual environment.' }

if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) {
    if ($InstallDependencies) { Install-ClipPackage 'Gyan.FFmpeg' }
}
if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) {
    throw 'FFmpeg and FFprobe are required'
}
if (-not (Get-Command tesseract.exe -ErrorAction SilentlyContinue) -and $InstallDependencies) {
    Install-ClipPackage 'UB-Mannheim.TesseractOCR'
}

# Use an isolated OCR language directory so system-wide Tesseract is untouched.
Set-ClipOCR
$ocrData = Join-Path $PSScriptRoot 'ocr-data'
New-Item -ItemType Directory -Force -Path $ocrData | Out-Null
foreach ($language in @('eng','rus','osd')) {
    $target = Join-Path $ocrData "$language.traineddata"
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        $systemFile = Join-Path (Split-Path -Parent $env:CLIP_TESSERACT) "tessdata\$language.traineddata"
        if (Test-Path -LiteralPath $systemFile -PathType Leaf) {
            Copy-Item -LiteralPath $systemFile -Destination $target
        } else {
            $temp = "$target.partial"
            try {
                Invoke-WebRequest -UseBasicParsing -TimeoutSec 120 -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$language.traineddata" -OutFile $temp
                if ((Get-Item -LiteralPath $temp).Length -lt 1024) { throw "Incomplete OCR language: $language" }
                Move-Item -LiteralPath $temp -Destination $target
            } finally {
                if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
            }
        }
    }
}
$env:TESSDATA_PREFIX = $ocrData
$langs = & $env:CLIP_TESSERACT --list-langs
if ($LASTEXITCODE -ne 0 -or 'rus' -notin $langs -or 'eng' -notin $langs) { throw 'Required OCR languages are unavailable' }

# Bypass the shared per-user wheel cache: a locked cache must not block setup.
& $python -m pip install --no-cache-dir --disable-pip-version-check -r requirements-captions.txt -r requirements-telegram.txt -r requirements-youtube.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed' }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Python dependency conflict' }
$env:CLIP_DEVICE = 'cpu'
$env:CLIP_COMPUTE = 'int8'
$env:HF_HOME = Join-Path $PSScriptRoot 'models'
& $python whisper_runtime_check.py
if ($LASTEXITCODE -ne 0) { throw 'Whisper runtime verification failed' }
& $python -m compileall -q -x '[\\/]\.venv[\\/]' .
if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed' }
if (-not $NoShortcut) {
    $desktop = [Environment]::GetFolderPath('Desktop')
    if ($desktop) {
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut((Join-Path $desktop 'ClipFactory.lnk'))
        $shortcut.TargetPath = Join-Path $PSScriptRoot 'Start-ClipFactory.cmd'
        $shortcut.WorkingDirectory = $PSScriptRoot
        $shortcut.Description = 'ClipFactory local dashboard'
        $shortcut.Save()
    }
}
Write-Host 'Setup complete. Start ClipFactory from the desktop or Start-ClipFactory.cmd.'
