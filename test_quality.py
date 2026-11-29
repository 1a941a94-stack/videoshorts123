import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from quality import verify


class QualityTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'video.mp4'
        self.path.write_bytes(b'x' * 2048)
        self.info = {'streams': [{'codec_type': 'video', 'width': 1080, 'height': 1920,
                                  'codec_name': 'h264', 'pix_fmt': 'yuv420p', 'avg_frame_rate': '30/1'}],
                     'format': {'duration': '10'}}

    def test_rejects_nonfinite_expected_duration(self):
        for value in (0, -1, float('nan'), float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify(self.path, value)

    def test_rejects_invalid_rate(self):
        for value in ('0/0', 'invalid', None):
            self.info['streams'][0]['avg_frame_rate'] = value
            with self.subTest(value=value), patch('quality.inspect', return_value=self.info):
                with self.assertRaisesRegex(ValueError, 'Invalid frame rate'):
                    verify(self.path, 10)

    def test_rejects_invalid_duration(self):
        for duration in ('NaN', 'n/a', None):
            self.info['format']['duration'] = duration
            with self.subTest(duration=duration), patch('quality.inspect', return_value=self.info):
                with self.assertRaises(ValueError):
                    verify(self.path, 10)

    def test_valid_metadata_requires_audio_when_expected(self):
        with patch('quality.inspect', return_value=self.info), patch('quality.subprocess.run') as decode:
            with self.assertRaisesRegex(ValueError, 'Original audio missing'):
                verify(self.path, 10, True)
            decode.assert_not_called()
            self.assertEqual(verify(self.path, 10)['fps'], 30)
            decode.assert_called_once()
