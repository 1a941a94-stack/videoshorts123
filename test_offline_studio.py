import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from offline_studio import inspect_local, render_local


class OfflineStudioTest(unittest.TestCase):
    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.mp4'
            target = Path(directory) / 'result.mp4'
            source.write_bytes(b'input')
            target.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):
                render_local(source, target, 0, 1)
            self.assertEqual(target.read_bytes(), b'keep')

    def test_invalid_times_do_not_start_render(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.mp4'
            source.write_bytes(b'input')
            with self.assertRaisesRegex(ValueError, 'границы'):
                render_local(source, Path(directory) / 'out.mp4', 3, 1)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
    def test_real_render_and_verified_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root/'source.mp4', root/'out.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'testsrc2=size=320x180:rate=15', '-f', 'lavfi', '-i',
                            'sine=frequency=440', '-t', '2', '-c:v', 'libx264',
                            '-threads', '2', '-c:a', 'aac', str(source)], check=True)
            info = inspect_local(source)
            self.assertEqual((info['width'], info['height']), (320, 180))
            stages = []
            result = render_local(source, target, .25, 1.75, progress=stages.append)
            self.assertTrue(result['audio'])
            self.assertEqual((result['width'], result['height']), (1080, 1920))
            self.assertTrue(target.is_file())
            self.assertEqual(stages[-1], 'Готово')
            self.assertFalse(list(root.glob('.offline-render-*')))
            with patch('offline_studio.verify', side_effect=ValueError('QC failed')):
                with self.assertRaisesRegex(ValueError, 'QC failed'):
                    render_local(source, root/'bad.mp4', 0, 1)
            self.assertFalse((root/'bad.mp4').exists())
