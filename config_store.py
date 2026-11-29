"""Atomic local JSON settings storage; malformed settings are never reset silently."""
from pathlib import Path
import json
import os
import tempfile


MAX_CONFIG_BYTES = 4 * 1024 * 1024


class ConfigError(ValueError):
    pass


def reject_constant(_):
    raise ValueError('Non-finite JSON number')


def read_json(path, default):
    path = Path(path)
    try:
        if path.is_symlink():
            raise ValueError('Settings path must not be a symbolic link')
        if not path.exists():
            return default
        if not path.is_file():
            raise ValueError('Settings path is not a file')
        with path.open('rb') as handle:
            payload = handle.read(MAX_CONFIG_BYTES + 1)
        if len(payload) > MAX_CONFIG_BYTES:
            raise ValueError('Settings file is too large')
        value = json.loads(payload.decode('utf-8'), parse_constant=reject_constant)
        if not isinstance(value, type(default)):
            raise ValueError('Unexpected settings data type')
        return value
    except (OSError, UnicodeError, ValueError) as exc:
        raise ConfigError(f'Не удалось прочитать настройки: {path.name}. Исходный файл сохранён.') from exc


def write_json(path, value):
    path = Path(path)
    temp = None
    try:
        if path.is_symlink():
            raise ValueError('Settings path must not be a symbolic link')
        payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8')
        if len(payload) > MAX_CONFIG_BYTES:
            raise ValueError('Settings file is too large')
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f'.{path.name}-', suffix='.tmp',
                                         delete=False) as handle:
            temp = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except (OSError, ValueError, TypeError) as exc:
        raise ConfigError(f'Не удалось сохранить настройки: {path.name}.') from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
