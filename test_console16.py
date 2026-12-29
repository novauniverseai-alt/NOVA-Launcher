import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import nova
import display


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.lib=nova.Library(self.root)
        exe=self.root/'Game.exe'
        exe.touch()
        self.game=self.lib.request('save',dict(exe=str(exe),name='Game',folder='',mode='above'))['games'][0]

    def test_window_override_and_reload(self):
        self.lib.request('prefs',dict(mode='inside',scale='auto'))
        self.assertEqual(self.reload_mode(),'above')
        self.lib.request('prefs',dict(applyWindowToAll=True))
        self.assertEqual(self.reload_mode(),'inside')
        self.lib.request('save',dict(self.game,mode='classic'))
        self.assertEqual(self.reload_mode(),'classic')

    def reload_mode(self):
        state=nova.Library(self.root).state
        return display.resolve(state['games'][0],state['prefs'])['mode']

    def test_selection_does_not_touch_library(self):
        self.lib.request('buy','coil')
        before=self.lib.path.read_bytes()
        self.lib.request('remember',self.game['id'])
        self.assertEqual(before,self.lib.path.read_bytes())
        self.assertEqual(nova.Library(self.root).state['selected'],self.game['id'])

    def test_art_migration_and_restore(self):
        file=self.root/'art.png'
        Image.new('RGB',(256,256),'blue').save(file)
        image=nova.artwork(file)
        prior=self.lib.state.copy()
        prior['version']='0.15'
        prior['games']=[dict(self.game,image=image,wall=image)]
        self.lib.path.write_text(json.dumps(prior),'utf8')
        lib=nova.Library(self.root)
        lib.request('prefs',dict(mode='inside'))
        self.assertTrue((self.root/'library-before-0.16.json').exists())
        self.assertNotIn('base64',lib.path.read_text('utf8'))
        self.assertEqual(len(list((self.root/'Artwork').glob('*.png'))),1)
        lib=nova.Library(self.root)
        self.assertEqual(lib.state['games'][0]['image'],image)
        lib.request('delete',self.game['id'])
        self.assertEqual(lib.request('recover')['games'][0]['wall'],image)

    def test_repair_existing_icon_padding(self):
        from io import BytesIO
        import base64
        source=Image.new('RGBA',(256,256),(255,255,255,0))
        source.paste((100,20,70,255),(1,2,33,34))
        data=BytesIO()
        source.save(data,'PNG')
        original='data:image/png;base64,'+base64.b64encode(data.getvalue()).decode()
        fixed=self.lib.request('trimIcon',original)
        with Image.open(BytesIO(base64.b64decode(fixed.split(',')[1]))) as icon:
            self.assertEqual(icon.size,(32,32))
        saved=self.lib.request('save',dict(self.game,image=fixed))
        self.assertEqual(saved['games'][0]['image'],fixed)
