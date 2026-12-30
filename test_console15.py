import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
import nova


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lib = nova.Library(self.root)
        self.window = Mock()
        stub = patch.object(nova, 'window', self.window, create=True)
        stub.start()
        self.addCleanup(stub.stop)

    def test_universe(self):
        self.lib.request('buy', 'universe')
        with patch('nova.time.monotonic', return_value=5) as clock:
            self.lib.request('universe')
            self.window.open_browser.assert_called_once_with('https://nova-universe-ai.vercel.app/','universe')
            clock.return_value = 70.2
            self.lib.checkpoint()
            clock.return_value = 3670
            self.assertEqual(self.lib.request('get')['games'][0]['seconds'], 3665)
            self.lib.request('stopWeb')
            self.lib.request('stopWeb')
        self.assertEqual(nova.Library(self.root).state['owned']['universe']['seconds'], 3665)
        self.assertFalse(self.lib.request('removeArcade','universe')['games'])
        self.assertEqual(self.lib.request('buy','universe')['games'][0]['seconds'], 3665)

    def test_arcade_pause(self):
        self.lib.request('buy', 'coil')
        with patch('nova.time.monotonic', return_value=0) as clock:
            self.lib.request('begin', 'coil')
            clock.return_value = 65
            self.lib.request('checkpoint', dict(id='coil', time=65, score=1))
            clock.return_value = 160
            self.lib.request('finish', dict(id='coil', time=80, score=2))
        game = nova.Library(self.root).state['owned']['coil']
        self.assertEqual((game['seconds'],game['plays'],game['best']), (80,1,2))

    def test_catalog(self):
        exe = self.root/'test.exe'
        exe.touch()
        rom = self.root/'Example.nes'
        rom.touch()
        Image.new('RGB',(24,24),'gold').save(rom.with_suffix('.png'))
        self.window.pick.side_effect = [str(exe),str(self.root)]*2
        result = self.lib.request('romCatalog','NES')
        game = result['games'][0]
        self.assertTrue(game['image'].startswith('data:image/png'))
        self.assertEqual(game['rom'],str(rom))
        self.assertIn('error',self.lib.request('romCatalog','NES'))
        self.lib.request('delete',game['id'])
        self.assertTrue(rom.exists() and exe.exists())

    def test_art(self):
        self.lib.request('buy','chip8')
        path = self.root/'cover.png'
        Image.new('RGB',(48,48),'red').save(path)
        self.window.pick.return_value = str(path)
        src=self.lib.request('pick','image')
        changes=dict(id='chip8',shape='star',zoom=70,description='Пример',image=src,wall=src)
        self.lib.request('customize',changes)
        self.lib.request('branding',dict(name='Дом',choose=True))
        data=nova.Library(self.root).request('get')
        self.assertEqual(data['brand'],'Дом')
        for k,v in changes.items():
            self.assertEqual(data['games'][0][k],v)

    def test_update_integrity(self):
        import releases
        import io
        self.assertIn('message',releases.release({'tag_name':'v0.14'}))
        candidate=releases.release(dict(tag_name='v0.22',assets=[
            dict(name='NOVA-0.22-Win7.zip',digest='sha256:'+'0'*64)]))
        self.assertIn('/NOVA-Launcher/releases/download/v0.22/',candidate['url'])
        with patch('urllib.request.urlopen',return_value=io.BytesIO(b'incomplete')):
            with self.assertRaisesRegex(ValueError,'Контрольная сумма'):
                releases.download(candidate,self.root)

    def test_remote_only_accepts_controls(self):
        from remote import Remote
        from http.client import HTTPConnection
        actions=[]
        server=Remote(actions.append,'127.0.0.1')
        self.addCleanup(server.stop.set)
        def post(pin,action):
            c=HTTPConnection(server.address,timeout=2)
            try:
                c.request('POST','/',action,{'Origin':'http://'+server.address,'X-Nova':pin})
                return c.getresponse().status
            finally:
                c.close()
        self.assertEqual(post('wrong','up'),403)
        self.assertEqual(post(server.pin,'exit'),400)
        self.assertEqual(post(server.pin,'left'),204)
        self.assertEqual(actions,['remoteAction("left")'])

    def test_native_checkpoints_and_reward(self):
        exe=self.root/'test.exe'
        exe.touch()
        game=self.lib.request('save',dict(exe=str(exe),folder='',name='Game'))['games'][0]
        self.lib.clock=(game['id'],0)
        with patch('nova.time.monotonic', return_value=123.8) as clock:
            self.lib.checkpoint()
            clock.return_value=3661.2
            self.lib.checkpoint(True)
        state=nova.Library(self.root).request('get')
        self.assertEqual(state['games'][0]['seconds'],3661)
        self.assertEqual(state['credits'],95)
