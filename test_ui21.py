"""The launcher ships a self-contained page for Qt WebEngine on Windows 7."""
import base64
import io
import json
import unittest
from urllib.parse import quote

from PIL import Image
import nova


class ShellAssets(unittest.TestCase):
    def test_embedded_art(self):
        html = nova.shell_html()
        # Qt's setHtml navigates to a percent-encoded data URL limited to 2 MiB.
        self.assertLess(len(quote(html, safe='')), 2 * 1024 * 1024 - 1024)
        pack, _ = json.JSONDecoder().raw_decode(html.split('const artPack=', 1)[1])
        self.assertEqual(set(pack), {'horizon', 'spark3', 'blocks', 'coil', 'night', 'drift', 'colony'})
        for key, value in pack.items():
            with self.subTest(key=key):
                prefix, data = value.split(',', 1)
                self.assertEqual(prefix, 'data:image/webp;base64')
                with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) as image:
                    image.load()
                    self.assertEqual(image.size, (1920, 1080) if key == 'horizon' else (960, 540))
                if key != 'horizon':
                    self.assertEqual(nova.CATALOG[key][1], 0)

    def test_safe_mode_omits_webp_pack(self):
        html = nova.shell_html(safe=True)
        self.assertIn('const artPack={};', html)
        self.assertNotIn('data:image/webp;base64,', html)
        self.assertIn('function drawRetro()', html)
