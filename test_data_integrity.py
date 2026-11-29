import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from data_integrity import backup, check


class DataIntegrityTest(unittest.TestCase):
    def test_backup_includes_committed_wal_data_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.sqlite3'
            destination = Path(directory) / 'backup.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('PRAGMA journal_mode=WAL')
                db.execute('CREATE TABLE sample(value TEXT)')
                db.execute("INSERT INTO sample VALUES ('retained')")
                db.commit()
                self.assertTrue(check(source)['ok'])
                self.assertTrue(backup(source, destination)['ok'])
                with closing(sqlite3.connect(destination)) as copy:
                    self.assertEqual(copy.execute('SELECT value FROM sample').fetchone()[0], 'retained')
                with self.assertRaises(FileExistsError):
                    backup(source, destination)
                self.assertFalse(list(source.parent.glob('.db-backup-*')))

    def test_missing_source_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'missing.sqlite3'
            with self.assertRaises(FileNotFoundError):
                check(path)
            self.assertFalse(path.exists())

    def test_invalid_db_not_backed_up(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.sqlite3'
            destination = Path(directory) / 'backup.sqlite3'
            source.write_bytes(b'not a database')
            with self.assertRaises(sqlite3.DatabaseError):
                backup(source, destination)
            self.assertFalse(destination.exists())
            self.assertFalse(list(source.parent.glob('.db-backup-*')))
