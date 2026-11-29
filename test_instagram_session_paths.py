import tempfile
import unittest
from pathlib import Path
from instagram_browser import username,session_folder

class InstagramSessionPathTest(unittest.TestCase):
    def test_invalid_and_windows_reserved_names(self):
        for name in ('.','..','foo.','CON','nul.txt','com1','lpt9.test','../other'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                username(name)
        self.assertEqual(username('@Example.User'),'example.user')

    def test_distinct_paths(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertNotEqual(session_folder(root,'first'),session_folder(root,'second'))
            self.assertEqual(session_folder(root,'first').parent,Path(root).resolve()/'instagram-sessions')

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)/'instagram-sessions'
            base.mkdir()
            target=Path(root)/'outside'
            target.mkdir()
            try: (base/'first').symlink_to(target,target_is_directory=True)
            except (OSError,NotImplementedError): self.skipTest('symlinks unavailable')
            with self.assertRaises(ValueError):
                session_folder(root,'first')
