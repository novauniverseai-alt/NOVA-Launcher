"""Copy the two unmodified native resources from NuGet Nefarius.ViGEm.Client 1.16.150."""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from struct import unpack_from
import sys

package, folder = map(Path, sys.argv[1:3])
if sha256(package.read_bytes()).hexdigest() != 'dfce6007f384c067938e674925839ac3e4a914d5caa94ab363d2113b85e96ee2':
    raise ValueError('Expected Nefarius.ViGEm.Client 1.16.150')
with ZipFile(package) as archive:
    managed = archive.read('lib/net452/Nefarius.ViGEm.Client.dll')
for arch, offset, expected in [
    ('x86', 8576, 'd17605960ae68208500740d5b888fc1435a6468aa658842678cd2e37c563c069'),
    ('x64', 118148, '2695be2dee4f646242292dabcb032086f597c15d4418c61bb0b8420e2b7eac53'),
]:
    length, = unpack_from('<I', managed, offset-4)
    data = managed[offset:offset+length]
    if sha256(data).hexdigest() != expected:
        raise ValueError('Native library mismatch')
    (folder/arch).mkdir(parents=True, exist_ok=True)
    (folder/arch/'ViGEmClient.dll').write_bytes(data)
