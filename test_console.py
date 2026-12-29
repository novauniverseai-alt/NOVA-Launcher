import json
from pathlib import Path
from unittest.mock import Mock
from unittest import TestCase
import tempfile
import nova, console


class Features(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.lib=nova.Library(self.root)
        nova.window=Mock()
        self.exe=self.root/'Эмулятор.exe'
        self.exe.touch()
        self.item=dict(name='Первая',exe=str(self.exe),folder='',args='--fullscreen')
        self.a=self.lib.request('save',self.item)['games'][0]

    def test_profiles(self):
        self.lib.request('fav',self.a['id'])
        self.lib.request('remember',self.a['id'])
        s=self.lib.request('profile',dict(name='Второй',avatar='✦'))
        self.assertFalse(s['games'][0]['fav'])
        restored=nova.Library(self.root).request('profile',dict(id='main'))
        self.assertTrue(restored['games'][0]['fav'])
        self.assertEqual(restored['selected'],self.a['id'])
        self.assertEqual(restored['profiles'][0]['name'],'Второй')

    def test_emulation(self):
        for game in ['A B','Ралли']:
            path=self.root/game
            path.touch()
            v=dict(self.item,rom=str(path),platform='PSP')
            self.assertNotIn('error',self.lib.request('save',v))
            self.assertIn(str(path),nova.command(v))
        self.assertEqual(len(self.lib.state['games']),3)
        self.assertIn('error',self.lib.request('save',v))
        path.unlink()
        self.assertTrue(self.lib.request('get')['games'][-1]['missing'])

    def test_transfer_review(self):
        out=self.root/'export.json'
        nova.window.pick.return_value=str(out)
        self.assertTrue(self.lib.request('export'))
        lib=nova.Library(self.root/'other')
        data=lib.request('import')['games']
        self.assertTrue(data[0]['review'])
        self.assertIn('error',lib.request('play',data[0]['id']))
        self.assertFalse(lib.request('save',data[0])['games'][0]['review'])
        self.assertEqual(len(lib.request('import')['games']),1)
        out.write_text('bad json')
        self.assertIn('error',lib.request('import'))
        self.assertEqual(len(lib.state['games']),1)

    def test_scan(self):
        (self.root/'unins.exe').touch()
        self.assertEqual(console.scan(str(self.root)),[str(self.exe)])

    def test_migration(self):
        old={'games':[self.a],'prefs':{'dead':65}}
        raw=json.dumps(old)
        self.lib.path.write_text(raw,'utf8')
        lib=nova.Library(self.root)
        self.assertEqual(lib.state['prefs']['dead'],65)
        self.assertEqual(lib.state['player']['id'],'main')
        lib.request('fav',self.a['id'])
        self.assertEqual((self.root/'library-before-0.9.json').read_text('utf8'),raw)
