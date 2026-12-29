import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock
import threading
import nova


class TestLibrary(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.lib = nova.Library(self.base)
        self.exe = self.base / 'Моя игра.exe'
        self.exe.write_text('#!/bin/sh\nsleep 0.2\n')
        self.exe.chmod(0o700)
        self.game = dict(name='Тест',exe=str(self.exe),folder='')
        self.id = self.lib.request('save',self.game)['games'][0]['id']

    def test_persist(self):
        self.lib.request('fav',self.id)
        self.lib.request('prefs',dict(nova.DEFAULT, motion='off'))
        lib = nova.Library(self.base)
        self.assertTrue(lib.state['games'][0]['fav'])
        self.assertEqual(lib.state['prefs']['motion'],'off')
        lib.request('save',dict(self.game,name='Новое',id=self.id))
        self.assertEqual(lib.state['games'][0]['name'],'Новое')
        self.assertFalse(lib.request('delete',self.id)['games'])
        self.assertTrue(self.exe.exists())

    def test_reject(self):
        for diff in ({},{'exe':'missing.exe'},{'folder':'wrong'},{'name':' '}):
            self.assertIn('error',self.lib.request('save',{**self.game, **diff}))

    @unittest.skipIf(nova.os.name=='nt','Uses a POSIX test process')
    def test_return(self):
        nova.window=Mock()
        done=threading.Event()
        nova.window.restore.side_effect=done.set
        self.assertEqual(self.lib.request('play',self.id)['current'],self.id)
        self.assertIn('error',self.lib.request('play',self.id))
        self.assertIn('error',self.lib.request('delete',self.id))
        self.assertTrue(done.wait(3))
        self.assertIsNone(self.lib.current)
        self.assertTrue(self.lib.state['games'][0]['last'])
