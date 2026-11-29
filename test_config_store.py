import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config_store import ConfigError, read_json, write_json
from run_configs import load


class ConfigStoreTest(unittest.TestCase):
    def test_roundtrip_and_missing_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'settings.json'
            self.assertEqual(read_json(file,{}),{})
            write_json(file,{'name':'Настройки','amount':3})
            self.assertEqual(read_json(file,{}),{'name':'Настройки','amount':3})

    def test_malformed_content_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'settings.json'
            for text in ('{','[]','{"v":NaN}'):
                file.write_text(text)
                with self.assertRaises(ConfigError):
                    read_json(file,{})
                self.assertEqual(file.read_text(),text)

    def test_failed_replace_keeps_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'settings.json'
            write_json(file,{'version':1})
            with patch('config_store.os.replace',side_effect=OSError('disk error')):
                with self.assertRaises(ConfigError):
                    write_json(file,{'version':2})
            self.assertEqual(json.loads(file.read_text()),{'version':1})
            self.assertEqual(list(Path(directory).iterdir()),[file])

    def test_nested_invalid_config_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'run-configs.json'
            write_json(file,{'last':'x','items':[]})
            with self.assertRaises(ConfigError):
                load(directory)
