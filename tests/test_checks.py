import unittest
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from analyze.checks import MAX_SOURCE_SIZE, check_file


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, 'w', ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


class CheckTests(unittest.TestCase):
    def test_python(self):
        for content in (b'print(1)', b'\xef\xbb\xbf# header\npass'):
            self.assertTrue(check_file('task.py', content)[0])

    def test_invalid_source(self):
        for content in (b'', b'   ', b'# comment', b'\xff', b'x\x00', b'x' * (MAX_SOURCE_SIZE + 1)):
            with self.subTest(content = content[:10]):
                self.assertFalse(check_file('task.py', content)[0])

    def test_entry_points(self):
        for name in ('main.py', '__main__.py', 'homework/main.py', 'homework/__main__.py'):
            archive = make_zip({name: b'pass', '__MACOSX/noise': b'.'})
            with self.subTest(name = name):
                self.assertTrue(check_file('work.zip', archive)[0])

    def test_failed_archives(self):
        for files in ({}, {'README.md': b'OK'}, {'main.py': b'# TODO'}, {'../main.py': b'pass'}, {'a/main.py': b'pass', 'b/info.txt': b'abc'}):
            with self.subTest(files = files):
                self.assertFalse(check_file('work.zip', make_zip(files))[0])
        self.assertFalse(check_file('work.zip', b'broken')[0])
        self.assertFalse(check_file('image.png', b'content')[0])
