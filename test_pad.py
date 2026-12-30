import ctypes as c
import ctypes.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import nova
import pad


class Controllers(unittest.TestCase):
    def test_bridge(self):
        import struct
        def packet(sequence=2,on=1):
            return struct.pack('<IIII4h',sequence,0xfffffffe,on,2|(1<<17),-1000,3000,0,-9)
        self.assertEqual(pad.bridge_packet(packet(),3),({1,22},[-1000,3000,0,-9,0,32767],None))
        for sample in (packet(3),packet(0),packet(on=0),b''):
            self.assertIsNone(pad.bridge_packet(sample,3))
        self.assertIsNone(pad.bridge_packet(packet(),800))

    def test_layouts(self):
        for kind,layout,confirm in [(1,'xbox',0),(2,'xbox',0),(3,'ps',0),(4,'ps',0),
                                    (7,'ps',0),(5,'switch',1),(11,'switch',1),(13,'switch',1)]:
            self.assertEqual(pad.family(kind,'Wireless Controller'),layout)
            m=pad.mapping_for(layout,nova.DEFAULT,{})
            self.assertEqual(m[confirm],'ok')
            self.assertEqual(m[1-confirm],'back')
            swap=pad.mapping_for(layout,dict(nova.DEFAULT,swap=True),{})
            self.assertEqual(swap[confirm],'back')
        self.assertEqual(pad.family(0,'Nintendo Switch Pro'),'switch')
        self.assertEqual(pad.family(0,'DualSense'),'ps')
        self.assertEqual(pad.mapping_for('ps',nova.DEFAULT,{'buttons':{'2':'menu'}})[2],'menu')

    def test_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib=nova.Library(Path(tmp))
            devices={'sample':{'raw':['b1','b2'],'neutral':[123,0]}}
            lib.request('prefs',dict(nova.DEFAULT,devices=devices))
            lib=nova.Library(Path(tmp))
            self.assertEqual(lib.state['prefs']['devices'],devices)
            self.assertEqual(lib.request('profile',dict(name='Two',avatar='2'))['prefs']['devices'],{})
            self.assertEqual(lib.request('profile',dict(id='main'))['prefs']['devices'],devices)

    def test_unknown(self):
        s=Mock()
        s.SDL_JoystickGetButton.side_effect=lambda _,i:i==0
        s.SDL_JoystickGetHat.return_value=9
        s.SDL_JoystickGetAxis.side_effect=lambda _,i:[32767,-32768,50][i]
        p=dict(ptr=None,joy=1,counts=(12,3,1))
        self.assertEqual(pad.read_pad(s,p,{})[0],set())
        cfg=dict(raw=['b0','h0:8','h0:1','a0+','a1-','a2+'],neutral=[0,0,0])
        self.assertEqual(pad.read_pad(s,p,cfg)[0],{0,1,2,3,4})

    def test_virtual_devices(self):
        path=ctypes.util.find_library('SDL2-2.0')
        if not path:
            self.skipTest('No system SDL2')
        s=c.CDLL(path)
        if not hasattr(s,'SDL_JoystickAttachVirtual'):
            self.skipTest('SDL virtual devices unavailable')
        pad.setup(s)
        self.assertEqual(s.SDL_Init(0x2000),0)
        self.addCleanup(s.SDL_Quit)
        for kind in (0,1):
            i=s.SDL_JoystickAttachVirtual(kind,6,15,1)
            self.assertGreaterEqual(i,0)
            p=pad.open_pad(s,i)
            self.assertEqual(bool(p['ptr']),bool(kind))
            self.assertEqual(s.SDL_JoystickSetVirtualButton(p['joy'],0,1),0)
            self.assertEqual(s.SDL_JoystickSetVirtualAxis(p['joy'],0,-31000),0)
            self.assertEqual(s.SDL_JoystickSetVirtualHat(p['joy'],0,4),0)
            s.SDL_JoystickUpdate()
            keys,axes,raw=pad.read_pad(s,p,dict(raw=['b0','h0:4','a0-'],neutral=[0]))
            self.assertIn(0,keys)
            if kind:
                self.assertEqual(axes[0],-31000)
                self.assertIsNone(raw)
            else:
                self.assertEqual(keys,{0,1,2})
            self.assertEqual(s.SDL_JoystickDetachVirtual(i),0)
            self.assertFalse(s.SDL_JoystickGetAttached(p['joy']))
            pad.close_pad(s,p)
