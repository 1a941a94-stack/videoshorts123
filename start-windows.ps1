$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot 'windows-tools.ps1')
Refresh-ClipPath
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Run Install-ClipFactory.cmd first' }
if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) { throw 'FFmpeg / FFprobe not found; run setup again' }
Set-ClipOCR
$env:CLIP_DEVICE = 'cpu'
$env:CLIP_COMPUTE = 'int8'
$env:HF_HOME = Join-Path $PSScriptRoot 'models'
$env:CLIP_DATA_ROOT = $PSScriptRoot
$env:CLIP_BIND_HOST = '127.0.0.1'
$env:CLIP_MANUAL_PUBLICATION = '1'
& $python -u (Join-Path $PSScriptRoot 'desktop_launch.py')
if ($LASTEXITCODE -ne 0) { throw "ClipFactory exited with $LASTEXITCODE" }
