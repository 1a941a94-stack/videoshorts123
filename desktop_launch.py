"""Run the existing local dashboard in manual-publication mode."""
import json
import os
from pathlib import Path
import runpy
import sys
import threading
import time
from urllib.request import urlopen
import webbrowser

URL = 'http://127.0.0.1:8080/'


def ready():
    try:
        with urlopen(URL + 'healthz', timeout=1) as response:
            data = json.load(response)
            return isinstance(data, dict) and data.get('ok') is True and data.get('app') == 'clipfactory'
    except (OSError, ValueError):
        return False


def open_when_ready():
    for _ in range(60):
        if ready():
            webbrowser.open(URL)
            return
        time.sleep(1)
    print('Dashboard did not become ready. Review the console.', file=sys.stderr)


def main():
    from filelock import FileLock, Timeout
    code_root = Path(__file__).resolve().parent
    data_root = Path(os.environ.get('CLIP_DATA_ROOT', str(code_root))).resolve()
    data_root.mkdir(parents=True, exist_ok=True)
    os.environ.update(CLIP_DATA_ROOT=str(data_root), CLIP_BIND_HOST='127.0.0.1',
                      CLIP_MANUAL_PUBLICATION='1')
    lock = FileLock(str(data_root / 'desktop.lock'), timeout=0)
    try:
        lock.acquire()
    except Timeout:
        if ready():
            webbrowser.open(URL)
            return 0
        print('ClipFactory is already starting or busy.', file=sys.stderr)
        return 1
    try:
        if ready():
            print('A different ClipFactory instance is already using port 8080. Close it first.', file=sys.stderr)
            return 1
        threading.Thread(target=open_when_ready, daemon=True).start()
        runpy.run_path(str(code_root / 'dashboard.py'), run_name='__main__')
        return 0
    finally:
        lock.release()


if __name__ == '__main__':
    raise SystemExit(main())
