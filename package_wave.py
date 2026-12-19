"""Create and verify the portable ZIP from the existing one-file build."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo
import shutil


def digest(path):
    with path.open('rb') as stream:
        return sha256_file(stream)


def sha256_file(stream):
    checksum = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        checksum.update(block)
    return checksum.hexdigest()


def package(folder):
    exe = folder / 'h1r0 wave.exe'
    archive = folder / 'H1R0-Wave-Windows-x64.zip'
    if not exe.stat().st_size:
        raise ValueError('empty executable')
    exe_hash = digest(exe)
    # Store already compressed PyInstaller bytes with fixed metadata.
    entry = ZipInfo(exe.name)
    entry.create_system = 0
    with ZipFile(archive, 'w') as bundle:
        with exe.open('rb') as source, bundle.open(entry, 'w') as target:
            shutil.copyfileobj(source, target)
    with ZipFile(archive) as bundle:
        with bundle.open(exe.name) as packed:
            if sha256_file(packed) != exe_hash:
                raise ValueError('portable EXE mismatch')
    (folder / 'SHA256.txt').write_text(
        f'{exe_hash}  {exe.name}\n{digest(archive)}  {archive.name}\n',
        encoding='ascii', newline='\n')


if __name__ == '__main__':
    package(Path(__file__).resolve().parent / 'dist')
