# ClipFactory

Python 3.10+, FFmpeg/ffprobe in PATH. Automated discovery of YouTube replay heatmaps, selection of clips, vertical rendering and banner overlays for authorized sources.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -U -r requirements.txt
.venv\Scripts\python.exe clipfactory.py search "подкаст интервью" --limit 20
.venv\Scripts\python.exe -m unittest -v
```

Adaptive framing and optional local captions are available. The code also
contains a publication queue and platform-specific adapters. Adapter presence
is not evidence of a successful real publication; externally connected
features require a separate acceptance test. Keep credentials outside Git.

## Persistent pipeline

Run from the repository directory. Add search terms or YouTube channel/playlist URLs, then scan and process the queue.

```powershell
python pipeline.py add "подкаст интервью"
python pipeline.py scan
python pipeline.py status
python pipeline.py work --limit 10 --banner banner.png
python pipeline.py retry
python -m unittest -v
```

Default filters: 10,000 views, 2–180 minutes, peak score >= 0.7, 45-second clips, three clips per scan per source video, 24-hour metadata cache. Override settings with `python pipeline.py --config settings.json scan`. Failed jobs can be retried up to three total attempts. The production controller and batch worker provide persistent recovery paths; live end-to-end validation remains separate from local tests.

## Local captions

Requires FFmpeg with libass and an installed font (e.g. Arial or DejaVu Sans). First transcription downloads model weights. Subsequent transcriptions run locally.

PowerShell:

```powershell
python -m pip install -r requirements-captions.txt
$env:CLIP_CAPTIONS="1"
$env:CLIP_MODEL="small"
$env:CLIP_DEVICE="cpu"
$env:CLIP_FONT="Arial"
python pipeline.py work --limit 10
```

Optional settings: CLIP_LANGUAGE (e.g. ru), CLIP_COMPUTE, CLIP_FONT_SIZE (default 64), CLIP_CAPTION_MARGIN (480 pixels), CLIP_HIGHLIGHT (ASS BGR hex, default 00D5FF). For CUDA use a compatible CTranslate2/CUDA installation. Caption rendering is not yet validated on real speech. Captions are disabled by default.

## Local dashboard

Install requirements and run `python dashboard.py`, then open http://127.0.0.1:8080/. The dashboard supports source management, search settings, scan and render jobs, retry, logs, video previews, and static banner campaign creation. It binds only to localhost; do not expose it to the public Internet. Do not run separate CLI workers simultaneously during initial testing. For optional captions install requirements-captions.txt. The repository contains browser and route tests; results for a particular checkout must be verified.

## Autonomous production

Run `python supervisor.py --daily 30 --workers 1 --scan-interval 3600 --min-free-gb 5 --max-cpu 85`. Optionally pass `--config settings.json` and `--campaigns campaigns.json`. Set CLIP_CAPTIONS=1 before starting to enable installed local captions. Use `--once` for one scan and one batch. Daily accounting uses UTC and counts completed clips. The CPU/disk checks are admission checks, not hard resource quotas. Do not start another producer against the same database; the CLI and supervisor share a file lock. A restarted supervisor resets interrupted jobs, with a maximum of three attempts. Failed jobs are retried after 15 minutes. Stop with Ctrl+C. External process supervision (systemd or equivalent) is needed for OS reboot autostart. No live end-to-end validation yet.

## Publication queue and accounting

`python publishing.py account channel telegram @your_channel CLIP_TELEGRAM_TOKEN` registers an account (disabled initially). Set the token in the local environment, not Git. `python publishing.py enable 1` enables it. `python publishing.py draft 1 1 "Caption"` creates a draft for a completed clip. Review with `python publishing.py status`, approve with `python publishing.py approve 1`, then run `python publishing.py send` to deliver eligible approved drafts. Default account limit is two posts per rolling 24 hours, one hour apart. The Telegram bot adapter is implemented. Other adapter implementations and their capabilities differ; do not count an upload as public until visibility is confirmed. Ambiguous upload outcomes block further sends for that account until reconciled. Record verified metrics with `python publishing.py measure 1 1000 700 700` (views, accepted views, revenue in kopecks). No live credentials or partner integration included.

## Offline database maintenance

Before an update, create a private SQLite-only backup in an existing backup
directory. This uses SQLite's online backup API (including committed WAL data).
It verifies database integrity and foreign keys and refuses to overwrite existing
files. Keep the resulting file private; it contains user data. The operation
does not copy media, authorization sessions or configuration files, and is not
a replacement for a complete data-directory backup.

```powershell
python data_integrity.py check clipfactory.sqlite3
New-Item -ItemType Directory -Force backups
python data_integrity.py backup clipfactory.sqlite3 backups/clipfactory-before-update.sqlite3
python data_integrity.py check backups/clipfactory-before-update.sqlite3
```

The dashboard also exposes **Резервная копия базы** in the storage and
maintenance area. It creates a verified local SQLite backup without downloading
it to the browser. Settings writes are atomic; malformed settings files are
reported rather than replaced with defaults.

## Windows 11: installation and launch of the main dashboard

Extract the repository to a normal writable folder (not Program Files).
Double-click `Install-ClipFactory.cmd`. It installs missing Python 3.12,
FFmpeg and Tesseract through Windows Package Manager, prepares English/Russian
OCR data, installs the Python packages and verifies the Whisper runtime.
The installer requires internet access for the packages and OCR files.
If Windows Package Manager is unavailable, install the named prerequisites
manually and rerun the setup.

Then use the generated **ClipFactory** desktop shortcut or
`Start-ClipFactory.cmd`. The existing main dashboard opens at
http://127.0.0.1:8080/ after startup. Keep the console open while using it.
The Windows launcher runs in manual-publication mode: use the existing media
library and download finished videos to publish them yourself. The launcher
does not start automatic external publication jobs.

Models, OCR files, database, assets and outputs remain in this folder.
The first speech transcription may download model weights; the setup check
does not download the model. Re-running the installer preserves these files.
Before updating the checkout, make a backup from the dashboard.

## Windows: independent offline editing and acceptance test

The standalone local editor uses Python 3.10+ (with Tkinter) and FFmpeg/ffprobe.
It opens one explicitly selected local video, trims a chosen 0.5–60 second
interval, converts it to 1080×1920, and validates the exported MP4 before saving.
It does not open network sources, account sessions or the publishing queue.

Start from the checkout:

```powershell
python offline_studio.py --gui
```

Alternatively install the local editor and create a desktop shortcut:

```powershell
powershell -ExecutionPolicy Bypass -File .\install-local-windows.ps1
```

Use the optional `-InstallDependencies` switch if you want the script to
request missing Python/FFmpeg packages through Windows Package Manager.
The installer only copies the offline editor files into
`%LOCALAPPDATA%\ClipFactoryStudio`; it does not copy credentials or databases.
Re-running it updates those files without deleting existing user media.

The offline editor never overwrites an existing output. Select another filename
if the chosen destination exists. Atomic no-overwrite export requires a local
filesystem with hard-link support (such as NTFS). The integrated dashboard and
external platform acceptance remain separate.
