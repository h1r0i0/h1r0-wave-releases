from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
import os

from package_wave import package


class PortableTests(TestCase):
    def test_roundtrip_hashes_and_timestamp_independence(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            exe = folder / 'h1r0 wave.exe'
            exe.write_bytes(b'fixture')
            package(folder)
            archive = next(folder.glob('*.zip'))
            original = archive.read_bytes()
            with ZipFile(archive) as bundle:
                self.assertEqual(bundle.namelist(), [exe.name])
                self.assertEqual(bundle.read(exe.name), exe.read_bytes())
            expected = ''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
                               for p in (exe, archive))
            self.assertEqual((folder / 'SHA256.txt').read_text(), expected)
            os.utime(exe, (1000000000, 1000000000))
            package(folder)
            self.assertEqual(archive.read_bytes(), original)

    def test_reject_incomplete_build(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                package(folder)
            (folder / 'h1r0 wave.exe').touch()
            with self.assertRaises(ValueError):
                package(folder)
            self.assertFalse(list(folder.glob('*.zip')))
