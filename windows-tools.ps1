# Shared dependency discovery for setup and launch. No credentials are read.
function Refresh-ClipPath {
    $env:PATH = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:PATH
    foreach ($folder in @(
        (Join-Path $env:ProgramFiles 'Tesseract-OCR'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Tesseract-OCR'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links')
    )) {
        if (Test-Path -LiteralPath $folder -PathType Container) {
            $env:PATH = "$folder;$env:PATH"
        }
    }
}
function Install-ClipPackage([string]$Id) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "Missing dependency: $Id. Install Windows Package Manager or install the package manually."
    }
    & winget.exe install --exact --id $Id --source winget --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Installation failed: $Id (exit $LASTEXITCODE)" }
    Refresh-ClipPath
}
function Find-ClipPython {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $candidate = & py.exe -3.12 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    if (Get-Command python.exe -ErrorAction SilentlyContinue) {
        $candidate = & python.exe -c 'import sys; assert sys.version_info[:2]==(3,12); print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    return $null
}
function Set-ClipOCR {
    $ocr = Get-Command tesseract.exe -ErrorAction SilentlyContinue
    if (-not $ocr) { throw 'Tesseract OCR not found' }
    $env:CLIP_TESSERACT = $ocr.Source
    $data = Join-Path $PSScriptRoot 'ocr-data'
    if (Test-Path -LiteralPath $data -PathType Container) { $env:TESSDATA_PREFIX = $data }
}
