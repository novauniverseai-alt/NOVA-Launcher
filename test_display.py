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
