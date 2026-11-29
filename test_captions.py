import unittest
from captions import ass,stamp,clean
class CaptionTest(unittest.TestCase):
    def test_timing(self):
        self.assertEqual(stamp(61.25),'0:01:01.25')
    def test_highlight(self):
        s=ass([(0,.5,'Привет'),(.5,1,'мир')])
        self.assertIn(r'{\c&H00D5FF&}Привет',s)
        self.assertEqual(s.count('Dialogue:'),2)
    def test_escape(self):
        self.assertEqual(clean(r'{\pos(0,0)}'),'(／pos(0,0))')
    def test_empty(self):
        self.assertNotIn('Dialogue:',ass([]))
    def test_invalid_color(self):
        with self.assertRaises(ValueError): ass([],highlight='invalid')
    def test_invalid_and_zero_length_timestamps(self):
        s=ass([(float('nan'),1,'invalid'),(0,.001,'too short'),(-.2,.5,'valid'),(.5,1,'next')])
        self.assertNotIn('invalid',s)
        self.assertNotIn('too short',s)
        self.assertIn('valid',s)
        self.assertEqual(s.count('Dialogue:'),2)

    def test_control_whitespace_cleaned(self):
        self.assertEqual(clean('one\r\n\ttwo'),'one two')
