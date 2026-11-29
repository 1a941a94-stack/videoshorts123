"""Offline verification and consistent SQLite-only backups.

Only the specified database is opened; media, session files, environment files
and remote services are not accessed.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time


def open_readonly(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('Database must be a file')
    return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=10)


def check_connection(db):
    integrity = [row[0] for row in db.execute('PRAGMA integrity_check')]
    foreign_keys = sum(1 for _ in db.execute('PRAGMA foreign_key_check'))
    return {
        'ok': integrity == ['ok'] and foreign_keys == 0,
        'integrity_ok': integrity == ['ok'],
        'foreign_key_violations': foreign_keys,
        'schema_version': db.execute('PRAGMA schema_version').fetchone()[0],
    }


def check(path):
    with closing(open_readonly(path)) as db:
        return check_connection(db)


def backup(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if not destination.parent.is_dir():
        raise ValueError('Destination directory must already exist')
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Refusing to overwrite an existing destination')
    if destination.resolve() == source:
        raise ValueError('Source and destination must differ')
    temp = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.db-backup-', suffix='.sqlite3',
                                         dir=destination.parent, delete=False) as fp:
            temp = Path(fp.name)
        with closing(open_readonly(source)) as original, closing(sqlite3.connect(temp)) as copy:
            deadline = time.monotonic() + 120

            def progress(status, remaining, total):
                if time.monotonic() > deadline:
                    raise TimeoutError('SQLite backup exceeded 120 seconds')
                if status not in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE,
                                  sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    raise sqlite3.DatabaseError('SQLite backup failed')

            original.backup(copy, pages=256, progress=progress, sleep=.1)
            copy.commit()
            result = check_connection(copy)
            if not result['ok']:
                raise ValueError('Backup failed database integrity checks')
        # Publish atomically without overwriting another file, even if it was
        # created while the backup was running.
        os.link(temp, destination)
        return result
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    verify = commands.add_parser('check')
    verify.add_argument('database', type=Path)
    create = commands.add_parser('backup')
    create.add_argument('database', type=Path)
    create.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        result = (check(args.database) if args.command == 'check'
                  else backup(args.database, args.destination))
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f'Database operation failed: {exc}\n')
    print(json.dumps(result, indent=2))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
