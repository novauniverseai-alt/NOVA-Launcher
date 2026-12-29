from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import Mock,patch
from zipfile import ZipFile
import nova
import vault
import display


class Extended(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home=Path(d.name)
        self.data=self.home/'data'
        self.lib=nova.Library(self.data)
        self.call=self.lib.request
        self.src=self.home/'save'
        self.src.mkdir()
        self.file=self.src/'слот.dat'
        self.file.write_text('before')

    def test_save_restore_and_profiles(self):
        exe=self.home/'game.exe'
        exe.touch()
        key=self.call('save',dict(name='Test',exe=str(exe),folder=''))['saved']
        def saves(action,**kw):
            r=self.call('saves',dict(id=key,action=action,**kw))
            self.assertNotIn('error',r)
            return r
        with patch.object(nova,'window',Mock(),create=True) as win:
            win.pick.return_value=str(self.src)
            saves('select')
            saves('auto')
            saves('snapshot')
            v=saves('list')[0]
            self.file.write_text('after')
            saves('restore',version=v)
            self.assertEqual(self.file.read_text(),'before')
            self.assertEqual(len(saves('list')),2)
            win.pick.return_value=str(self.home/'USB')
            saves('usb')
            self.assertEqual(len(list((self.home/'USB').rglob('слот.dat'))),1)
            other=self.call('profile',dict(name='Other',avatar='B'))
            self.assertFalse(other['games'][0]['saveDir'])
            self.assertEqual(saves('list'),[])
            self.call('profile',dict(id='main'))
            self.assertIn(v,saves('list'))

    def test_retention(self):
        root=vault.slot(self.data,'main','g')
        for _ in range(5):
            last=vault.snapshot(self.src,root,3)
        self.assertIn(last,vault.versions(root))
        self.assertEqual(len(vault.versions(root)),3)
        with self.assertRaises(ValueError):
            vault.restore(self.src,root,'../')
        with self.assertRaises(ValueError):
            vault.source(self.home,self.data)
        with self.assertRaises(ValueError):
            vault.copy(self.src,self.src/'nested')

    def test_bad_update(self):
        z=self.home/'bad.zip'
        with ZipFile(z,'w') as archive:
            archive.writestr('NOVA7/../sample','bad')
        with self.assertRaises(ValueError):
            vault.unpack(z,self.home)

    def test_repair(self):
        self.call('buy','coil')
        self.call('buy','prism')
        self.lib.path.write_text('broken')
        repaired=nova.Library(self.data)
        self.assertEqual(list(repaired.state['owned']),['coil'])

    def test_wallet_and_wish(self):
        self.call('buy','defender')
        self.call('wish','turbo')
        self.call('begin','defender')
        r=self.call('finish',dict(id='defender',score=30,time=0))
        self.assertEqual(r['credits'],90)
        self.assertEqual(r['wish'],['turbo'])
        self.assertEqual(self.call('removeArcade','defender')['games'],[])
        self.assertIn('error',self.call('begin','defender'))
        r=self.call('buy','defender')
        self.assertEqual(r['games'][0]['best'],30)
        self.assertEqual(r['credits'],90)
        self.assertEqual(self.call('profile',dict(name='Test',avatar='A'))['wish'],[])

    def test_placement(self):
        opts=display.options(dict(size='integer',anchor='bottom'))
        self.assertEqual(display.placement((320,240),(0,0,1920,1080),opts),(320,120,1280,960))
        opts=display.options(dict(size='fit',ratio='16:10',anchor='right'))
        self.assertEqual(display.placement((320,240),(0,0,1920,1080),opts),(192,0,1728,1080))
