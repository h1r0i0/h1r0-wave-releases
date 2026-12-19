"""Offline inspection of original frames. Run from repository root with Pillow."""
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

output = Path(__file__).parent
brand = Path('assets/branding/H1R0_Startup_Transparent.frames.zip')
with ZipFile(brand) as archive, (output / 'alpha.csv').open('w', newline='') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['frame', 'max_alpha', 'max_border_alpha', 'left', 'top', 'right_exclusive',
                     'bottom_exclusive', 'sha256'])
    assert sorted(archive.namelist()) == [f'{n:03}.png' for n in range(216)]
    for n in range(216):
        data = archive.read(f'{n:03}.png')
        with Image.open(BytesIO(data)) as frame:
            assert frame.size == (885, 255) and frame.mode == 'RGBA', n
            alpha = frame.getchannel('A')
            border = max(alpha.crop(box).getextrema()[1] for box in (
                (0, 0, 885, 1), (0, 254, 885, 255), (0, 0, 1, 255), (884, 0, 885, 255)))
            writer.writerow([n, alpha.getextrema()[1], border, *(alpha.getbbox() or ('',) * 4),
                             sha256(data).hexdigest()])
