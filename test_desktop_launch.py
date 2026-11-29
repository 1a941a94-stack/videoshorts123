import io
import unittest
from unittest.mock import patch
from desktop_launch import ready


class DesktopLaunchTest(unittest.TestCase):
    def test_distinguishes_dashboard_from_other_service(self):
        for body, expected in ((b'{"ok":true,"app":"clipfactory"}', True),
                               (b'{"ok":true}', False), (b'[]', False), (b'null', False), (b'not json', False)):
            with self.subTest(body=body), patch('desktop_launch.urlopen', return_value=io.BytesIO(body)):
                self.assertEqual(ready(), expected)

    def test_connection_error(self):
        with patch('desktop_launch.urlopen', side_effect=OSError('unavailable')):
            self.assertFalse(ready())
