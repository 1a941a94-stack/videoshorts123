"""Pure helpers for local dashboard request safety and bounded log reporting."""
import json
import os
import re
import secrets
import time

LOCAL_HOST = re.compile(r'(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?', re.ASCII | re.IGNORECASE)


def allowed_host(value):
    if not isinstance(value, str):
        return False
    match = LOCAL_HOST.fullmatch(value)
    return bool(match and (match.group(1) is None or 1 <= int(match.group(1)) <= 65535))


def valid_csrf(supplied, expected):
    if not isinstance(supplied, str) or not isinstance(expected, str):
        return False
    if not supplied or not expected or not supplied.isascii() or not expected.isascii():
        return False
    return secrets.compare_digest(supplied, expected)


def log_tail(path, limit=65536, now=None):
    """Tolerate a log that is truncated or replaced while a worker exits."""
    if not path:
        return '', None
    try:
        with path.open('rb') as handle:
            info = os.fstat(handle.fileno())
            offset = max(0, info.st_size-limit)
            handle.seek(offset)
            payload = handle.read(limit)
        if offset:
            _, separator, successor = payload.partition(b'\n')
            if separator:
                payload = successor
        timestamp = time.time() if now is None else now
        return payload.decode('utf-8', 'replace'), max(0, round(timestamp-info.st_mtime))
    except (OSError, ValueError):
        return '', None


def parse_job_log(log):
    done = total = None
    stage = detail = ''
    lines = []
    for line in log.splitlines():
        if line.startswith('CF_PROGRESS '):
            try:
                completed, target = map(int, line.split()[1:])
                if 0 <= completed <= target:
                    done, total = completed, target
            except ValueError:
                pass
        elif line.startswith('CF_STAGE '):
            try:
                event = json.loads(line[9:])
                if isinstance(event, dict):
                    stage = str(event.get('stage', ''))[:100]
                    detail = str(event.get('detail', ''))[:1000]
            except ValueError:
                pass
        else:
            lines.append(line)
    return dict(done=done, total=total, stage=stage, detail=detail, log='\n'.join(lines)[-18000:])
