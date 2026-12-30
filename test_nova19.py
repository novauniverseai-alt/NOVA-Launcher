import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import nova
import pad


class Services(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.lib=nova.Library(self.root)
        self.call=self.lib.request
        window=patch.object(nova,'window',create=True)
        self.window=window.start()
        self.addCleanup(window.stop)
        self.exe=self.root/'Steam программа.EXE'
        self.exe.touch()
        self.window.pick.return_value=str(self.exe)

    def test_launch_without_game_session(self):
        self.call('gsPick','steam')
        lib=nova.Library(self.root)
        with patch.object(nova.subprocess,'Popen') as launch:
            self.assertTrue(lib.request('gsLaunch','steam') is True)
            launch.assert_called_once_with([str(self.exe)],cwd=str(self.root),env=nova.GAME_ENV)
        self.assertIsNone(lib.current)
        self.assertFalse(lib.state['games'])
        self.assertNotIn('steam',lib.request('profile',dict(name='А',avatar='A'))['gs'])
        self.assertEqual(lib.request('profile',dict(id='main'))['gs']['steam'],str(self.exe))
        self.assertEqual(lib.request('gsClear','steam'),{})
        self.assertTrue(self.exe.is_file())

    def test_invalid_and_cancel(self):
        self.call('gsPick','steam')
        self.window.pick.return_value=''
        self.assertIsNone(self.call('gsPick','steam'))
        self.assertEqual(self.lib.state['gs']['steam'],str(self.exe))
        self.window.pick.return_value=str(self.lib.path)
        self.assertIn('error',self.call('gsPick','torrent'))
        self.assertIn('error',self.call('gsLaunch','other'))
        self.exe.unlink()
        self.assertIn('error',self.call('gsLaunch','steam'))

    def test_shortcut_revalidated(self):
        link=self.root/'Загрузки.lnk'
        link.touch()
        self.window.pick.return_value=str(link)
        self.window.shortcut_target.return_value=str(self.exe)
        self.assertEqual(self.call('gsPick','torrent'),{'torrent':str(link)})
        with patch.object(os,'startfile',create=True) as launch:
            self.assertIs(self.call('gsLaunch','torrent'),True)
            self.window.shortcut_target.return_value='https://example.org/'
            self.assertIn('error',self.call('gsLaunch','torrent'))
            launch.assert_called_once_with(str(link))

    def test_frame_only(self):
        self.lib.state['prefs'].update(webApp=True,miniBrowser=False)
        self.call('buy','universe')
        self.call('universe')
        self.window.open_browser.assert_called_once_with('https://nova-universe-ai.vercel.app/','universe')
        self.assertIn('error',self.call('browser','file:///test'))
        self.lib.safe=True
        self.assertIn('error',self.call('universe'))
        self.assertIn('error',self.call('gsPick','steam'))
        self.window.open_web.assert_not_called()

    def test_compatibility(self):
        self.call('prefs',dict(compat=True,full=True))
        self.assertTrue(nova.Library(self.root).state['prefs']['compat'])
        self.window.toggle_fullscreen.reset_mock()
        self.call('prefs',dict(compat=False))
        self.window.toggle_fullscreen.assert_called_once()


class Routing(unittest.TestCase):
    def test_activity(self):
        p={}
        def health(flags=1,x=0):
            return pad.pad_status(p,set(),[x,0,0,0,0,0],None,True,True,flags)
        self.assertEqual(health(1,90),'waiting')
        self.assertEqual(health(35),'paused')
        self.assertEqual(health(3),'inactive')
        self.assertEqual(health(5),'live')
        self.assertEqual(health(),'live')
        self.assertEqual(pad.stick_direction([0,-22000],[0,0],45),'up')
        self.assertEqual(pad.stick_direction([-21000,0],[0,0],45),'left')
        self.assertEqual(pad.stick_direction([9000,0],[0,0],45),'')

    def test_muted_and_expired(self):
        raw=struct.pack('<IIII4h',2,100,7,1,30000,0,0,0)
        self.assertEqual(pad.bridge_packet(raw,110),(set(),[0]*6,None))
        self.assertIsNone(pad.bridge_packet(raw,801))

    def test_bridge_only_poll_and_stick(self):
        # No physical SDL handles in NOVA when Bridge owns the controller.
        with tempfile.TemporaryDirectory() as tmp:
            api=nova.Library(Path(tmp))
            win=Mock(host_active=False,browser=None)
            win.stop.wait.side_effect=[False,False,False,False,True]
            stub=Mock()
            stub.user32.GetForegroundWindow.return_value=42
            stub.user32.GetWindowThreadProcessId.side_effect=lambda h,p:setattr(p._obj,'value',os.getpid())
            sdl=Mock()
            sdl.SDL_Init.return_value=0
            sdl.SDL_NumJoysticks.return_value=0
            def sample(keys,x):
                return keys,[x,0,0,0,0,0],None
            with patch.object(pad.c,'windll',stub,create=True),patch.object(pad.c,'CDLL',return_value=sdl), \
                 patch.object(pad.BridgePad,'poll',side_effect=[sample(set(),0),sample({1},0),sample(set(),26000),sample(set(),0)]), \
                 patch.object(pad.mmap,'mmap',return_value=None),patch.object(Path,'exists',return_value=True):
                pad.poll_devices(win,api)
            calls=[v.args[0] for v in win.evaluate_js.call_args_list]
            self.assertEqual([x for x in calls if x.startswith('padInput')],['padInput("ok",0)','padInput("right",0)'])
            self.assertEqual(win.stop.wait.call_args_list[1].args[0],.008)
