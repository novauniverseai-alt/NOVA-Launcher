"""Keep large immutable PNGs out of frequently written settings and counters."""
import base64
import io
import hashlib
import json
import re


PREFIX = 'data:image/png;base64,'


class ArtworkStore:
    def __init__(self, directory):
        self.folder = directory / 'Artwork'
        self.known = {}

    def read(self, path):
        loaded = {}

        def expand(obj):
            if set(obj) != {'novaArtwork16'}:
                return obj
            key = obj['novaArtwork16']
            if not isinstance(key, str) or not re.fullmatch('[0-9a-f]{64}', key):
                return ''
            if key not in loaded:
                try:
                    raw = (self.folder / (key + '.png')).read_bytes()
                except FileNotFoundError:
                    return ''
                if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                    return ''
                loaded[key] = PREFIX + base64.b64encode(raw).decode('ascii')
                self.known[loaded[key]] = key
            return loaded[key]

        return json.loads(path.read_text('utf8'), object_hook=expand)

    def pack(self, state):
        active = {}

        def encode(data):
            if not isinstance(data, str) or not data.startswith(PREFIX):
                return data
            key = self.known.get(data) or active.get(data)
            if not key:
                raw = base64.b64decode(data[len(PREFIX):], validate=True)
                key = hashlib.sha256(raw).hexdigest()
                self.folder.mkdir(exist_ok=True)
                dest = self.folder / (key + '.png')
                if not dest.exists():
                    tmp = dest.with_suffix('.tmp')
                    tmp.write_bytes(raw)
                    tmp.replace(dest)
            active[data] = key
            return {'novaArtwork16': key}

        def record(row):
            copy = row.copy()
            for field in ('image','wall','logo','background','photo'):
                if field in row:
                    copy[field] = encode(row[field])
            return copy

        def profile(player):
            copy = record(player)
            copy['games'] = [record(g) for g in player['games']]
            if 'owned' in player:
                copy['owned'] = {k:record(g) for k,g in player['owned'].items()}
            return copy

        saved = profile(state)
        saved['others'] = [profile(p) for p in state.get('others',[])]
        self.known = active
        return saved


def artwork(path,wall=False):
    from PIL import Image, ImageOps
    with Image.open(path, formats=['PNG','JPEG','ICO','WEBP','BMP']) as im:
        if im.width * im.height > 24000000:
            raise ValueError('Выберите изображение до 24 мегапикселей')
        im=ImageOps.exif_transpose(im).convert('RGBA')
        if not wall:
            bounds=im.getchannel('A').getbbox()
            if bounds:
                im=im.crop(bounds)
        im.thumbnail((1600,900) if wall else (600,600),Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.save(out, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()
