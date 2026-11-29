# Installs only the offline editor, not the integrated account/publishing dashboard.
[CmdletBinding()]
param([switch]$InstallDependencies)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Refresh-Path {
    $env:PATH = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:PATH
}
function Ensure-Package([string]$id) {
    if (-not $InstallDependencies) {
        throw "Missing dependency $id. Install it or rerun with -InstallDependencies."
    }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw 'Windows Package Manager (winget) is unavailable; install the dependency manually.'
    }
    & winget install --exact --id $id --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Installation failed: $id" }
    Refresh-Path
}
function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidate = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $candidate = & python -c "import sys; assert sys.version_info >= (3,10); print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    return $null
}

$python = Find-Python
if (-not $python) {
    Ensure-Package 'Python.Python.3.12'
    $python = Find-Python
}
if (-not $python) { throw 'Python 3.10+ is still unavailable' }
& $python -c "import tkinter; print('Tkinter available')"
if ($LASTEXITCODE -ne 0) { throw 'Python installation must include Tcl/Tk' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Ensure-Package 'Gyan.FFmpeg'
}
$ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
$ffprobe = Get-Command ffprobe -ErrorAction SilentlyContinue
if (-not $ffmpeg -or -not $ffprobe) { throw 'FFmpeg/ffprobe are still unavailable on PATH' }
& $ffmpeg.Source -version | Select-Object -First 1
if ($LASTEXITCODE -ne 0) { throw 'FFmpeg failed its startup check' }

$installDir = Join-Path $env:LOCALAPPDATA 'ClipFactoryStudio'
$appDir = Join-Path $installDir 'app'
New-Item -ItemType Directory -Force -Path $appDir | Out-Null
foreach ($file in @('offline_studio.py','quality.py')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination (Join-Path $appDir $file) -Force
}
& $python -m compileall -q $appDir
if ($LASTEXITCODE -ne 0) { throw 'Application syntax verification failed' }

# Store resolved tool directories so the shortcut does not rely on an old Explorer PATH.
$launcher = Join-Path $installDir 'start-studio.cmd'
$ffmpegDir = Split-Path -Parent $ffmpeg.Source
$ffprobeDir = Split-Path -Parent $ffprobe.Source
@"
@echo off
set "PATH=$ffmpegDir;$ffprobeDir;%PATH%"
"$python" "$appDir\offline_studio.py" --gui
if errorlevel 1 pause
"@ | Set-Content -LiteralPath $launcher -Encoding Default

$desktop = [Environment]::GetFolderPath('Desktop')
if ($desktop) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut((Join-Path $desktop 'ClipFactory Studio.lnk'))
    $shortcut.TargetPath = $launcher
    $shortcut.WorkingDirectory = $installDir
    $shortcut.Description = 'ClipFactory local video editor'
    $shortcut.Save()
}
Write-Host "Installed offline editor: $installDir"
Write-Host 'Run ClipFactory Studio from the desktop. Re-run this script to update application files.'
