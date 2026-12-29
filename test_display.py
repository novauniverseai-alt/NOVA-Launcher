import ctypes as c
from unittest import TestCase
from unittest.mock import Mock,patch
from display import options,resolve,placement,GameWindow


class TestSizing(TestCase):
    def test_scaling(self):
        area=(0,0,1920,1080)
        for mode,expected in [('native',(800,420,320,240)),('auto',(240,0,1440,1080)),
                              ('double',(640,300,640,480)),('triple',(480,180,960,720)),
                              ('fit',(240,0,1440,1080))]:
            self.assertEqual(placement((320,240),area,options(dict(size=mode))),expected)

    def test_custom(self):
        custom=dict(size='custom',width='1280',height='720')
        self.assertEqual(placement((640,480),(-1280,0,1280,720),options(custom)),(-1120,0,960,720))
        self.assertEqual(placement((640,480),(0,0,1024,600),options(dict(custom,aspect=False))),(0,0,1024,600))
        self.assertEqual(placement((900,600),(0,0,1000,650),options(dict(size='auto'))),(50,25,900,600))
        for raw in ['0','-240','bad','20000']:
            with self.assertRaises(ValueError):
                options(dict(custom,height=raw))

    def test_preferences(self):
        prefs=dict(mode='above',scale='auto')
        self.assertEqual(resolve({},prefs)['mode'],'above')
        self.assertEqual(resolve({},prefs)['size'],'auto')
        self.assertEqual(resolve(dict(mode='inside'),prefs)['mode'],'inside')
        self.assertEqual(resolve(dict(size='native'),prefs)['size'],'native')


class Host(TestCase):
    def setUp(self):
        u=self.u=Mock()
        callback=patch.object(c,'WINFUNCTYPE',c.CFUNCTYPE,create=True)
        callback.start()
        self.addCleanup(callback.stop)
        u.EnumWindows.side_effect=lambda visit,_:visit(11,0)
        u.IsHungAppWindow.return_value=u.IsZoomed.return_value=False
        u.GetWindowLongW.return_value=0x10cf0000
        u.GetParent.return_value=None
        def parent(h,p):
            u.GetParent.return_value=p.value if p else None
        u.SetParent.side_effect=parent
        g=self.g=GameWindow(42,options(dict(size='double')),api=u)
        g.hwnd=11
        g.ours=lambda h:h==11
        g.work_area=lambda:((0,0,1280,800),(0,0,1280,760))
        g.rect=lambda h,client=False: (0,0,1000,700) if h!=11 else ((0,0,320,240) if client else (90,110,336,278))
        error=patch.object(c,'set_last_error',create=True)
        error.start()
        self.addCleanup(error.stop)

    def test_host_and_restore(self):
        self.g.attach(55)
        self.assertEqual(self.u.SetWindowPos.call_args.args[2:6],(180,110,640,480))
        self.g.detach()
        self.assertEqual(self.u.SetWindowPos.call_args.args[2:6],(90,110,336,278))
        self.assertEqual(self.u.SetWindowLongW.call_args.args[-1].value,0x10cf0000)
        self.assertIsNone(self.u.GetParent.return_value)

    def test_failure_restores_window(self):
        self.u.SetParent.side_effect=None
        with self.assertRaises(OSError):
            self.g.attach(55)
        self.assertEqual(self.u.SetWindowPos.call_args.args[2:6],(90,110,336,278))
        self.assertIsNone(self.g.saved)

    def test_above(self):
        self.g.attach()
        self.u.SetParent.assert_not_called()
        self.assertEqual(self.u.SetWindowPos.call_args.args[2:6],(312,121,656,518))

    def test_wrong_process(self):
        self.g.ours=lambda h:False
        with self.assertRaises(OSError):
            self.g.attach(55)
        self.u.SetWindowLongW.assert_not_called()

    def test_child_position_uses_parent_coordinates(self):
        self.g.attach(55)
        self.u.SetWindowPos.reset_mock()
        self.u.IsIconic.return_value=False
        self.g.rect=lambda h,client=False: (0,0,1000,700) if h!=11 else (280,260,640,480)
        def translate(parent,point):
            point._obj.x-=100
            point._obj.y-=150
            return True
        self.u.ScreenToClient.side_effect=translate
        self.g.keep_inside()
        self.u.SetWindowPos.assert_not_called()
        self.u.ScreenToClient.side_effect=lambda h,p:True
        self.g.keep_inside()
        args=self.u.SetWindowPos.call_args.args
        self.assertEqual(args[2:6],(180,110,640,480))
        self.assertEqual(args[6]&0x14,0x14)

    def test_ignore_game_that_stopped_responding(self):
        self.g.attach(55)
        self.u.SetWindowPos.reset_mock()
        self.u.IsHungAppWindow.return_value=True
        self.g.keep_inside()
        self.u.SetWindowPos.assert_not_called()

    def test_exit_targets_foreground_game_only(self):
        g=self.g
        g.ours=lambda h:h.value==11
        self.u.GetForegroundWindow.return_value=11
        self.u.IsIconic.return_value=False
        self.u.GetWindow.return_value=None
        self.u.GetWindowLongW.return_value=0
        target=g.external_target()
        self.assertEqual(target.value,11)
        g.request_close(target)
        self.u.PostMessageW.assert_called_once_with(target,16,0,0)
        self.u.GetForegroundWindow.return_value=21
        self.assertIsNone(g.external_target())
        g.ours=lambda h:False
        with self.assertRaises(OSError):
            g.request_close(target)
        self.u.PostMessageW.assert_called_once()

    def test_no_exit_overlay_on_owned_dialog(self):
        self.u.GetForegroundWindow.return_value=11
        self.g.ours=lambda h:True
        self.u.IsIconic.return_value=False
        self.u.GetWindow.return_value=42
        self.assertIsNone(self.g.external_target())

    def test_two_windows_and_confirmation(self):
        u,g=self.u,self.g
        u.EnumWindows.side_effect=lambda visit,_:[visit(n,0) for n in (11,12,13,99)]
        g.ours=lambda h:h.value in (11,12,13)
        u.GetWindow.side_effect=lambda h,_:11 if h.value==13 else 0
        u.IsIconic.return_value=False
        u.GetForegroundWindow.return_value=12
        self.assertEqual(g.external_target(11).value,11)
        u.IsWindowEnabled.return_value=False
        with self.assertRaises(OSError):
            g.close_game_windows()
        u.PostMessageW.assert_not_called()
        u.IsWindowEnabled.return_value=True
        g.close_game_windows()
        self.assertEqual(sorted((h.value,msg) for (h,msg,_,_),kw in u.PostMessageW.call_args_list),[(11,16),(12,16)])
