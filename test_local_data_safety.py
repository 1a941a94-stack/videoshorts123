import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_import import import_file, resolve_source
from pipeline import connect
from storage_control import clear_cache, size


class LocalDataSafetyTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.db = connect(self.root / 'test.sqlite3')
        self.addCleanup(self.db.close)
        self.source = self.root / 'original.mp4'
        self.source.write_bytes(b'fixture')
        self.info = {'format': {'duration': '6'},
                     'streams': [{'codec_type': 'video', 'width': 320, 'height': 240}]}

    def link(self, path, target):
        try:
            path.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('Directory symbolic links unavailable')

    def test_duplicate_restores_missing_local_copy(self):
        with patch('local_import.inspect', return_value=self.info):
            self.assertEqual(import_file(self.db, self.root, self.source), 'ready')
            vid, url = self.db.execute('SELECT id,url FROM videos').fetchone()
            stored = resolve_source(self.root, vid, url)
            stored.unlink()
            self.assertEqual(import_file(self.db, self.root, self.source), 'duplicate')
            self.assertEqual(stored.read_bytes(), self.source.read_bytes())
            self.assertEqual(self.db.execute('SELECT count(*) FROM clips').fetchone()[0], 1)

    def test_rejects_redirected_source_directory(self):
        outside = self.root / 'other'
        outside.mkdir()
        self.link(self.root / 'local-sources', outside)
        with self.assertRaisesRegex(ValueError, 'symbolic link'):
            import_file(self.db, self.root, self.source)
        self.assertEqual(list(outside.iterdir()), [])

    def test_cache_clear_cannot_follow_redirected_output(self):
        outside = self.root / 'other'
        cache = outside / 'source-cache'
        cache.mkdir(parents=True)
        protected = cache / 'keep.txt'
        protected.write_text('preserve')
        self.link(self.root / 'output', outside)
        with self.assertRaises(ValueError):
            clear_cache(self.root)
        self.assertEqual(protected.read_text(), 'preserve')
        self.assertEqual(size(self.root / 'output'), 0)
