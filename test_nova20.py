import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nova
import pad


class PhoneTests(unittest.TestCase):
    def test_mobile_input(self):
        def packet(flags):
            return struct.pack('<IIII4h', 2, 400, flags, (1<<17)|2, 18400, 0, -10000, 0)
        self.assertEqual(pad.bridge_packet(packet(69), 500),
                         ({1, 22}, [18400, 0, -10000, 0, 0, 32767], None))
        self.assertEqual(pad.bridge_packet(packet(71), 500), (set(), [0]*6, None))
        self.assertIsNone(pad.bridge_packet(packet(69), 1150))
        self.assertIsNone(pad.bridge_packet(packet(129), 500))

    def test_open_phone(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pad, 'bridge_window', return_value=None):
            lib = nova.Library(Path(tmp))
            exe = Path(tmp)/'Bridge/x64/NOVABridge.exe'
            exe.parent.mkdir(parents=True)
            exe.touch()
            with patch.object(nova, 'ROOT', Path(tmp)), patch.dict(os.environ, PROCESSOR_ARCHITECTURE='AMD64'), \
                    patch.object(nova.sys, 'platform', 'win32'), patch.object(nova.subprocess, 'Popen') as launch:
                self.assertIs(lib.request('mobilePad'), True)
                launch.assert_called_once_with([str(exe), '--phone'], cwd=str(exe.parent), env=nova.GAME_ENV)
                lib.safe = True
                self.assertIn('error', lib.request('mobilePad'))
                self.assertEqual(launch.call_count, 1)

    def test_running_bridge(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pad, 'bridge_window', return_value=78), \
                patch.object(nova.ctypes, 'windll', create=True) as win:
            lib = nova.Library(Path(tmp))
            win.user32.GetPropW.return_value = 0
            self.assertIn('error', lib.request('mobilePad'))
            win.user32.PostMessageW.assert_not_called()
            win.user32.GetPropW.return_value = 1
            self.assertIs(lib.request('mobilePad'), True)
            self.assertEqual(win.user32.PostMessageW.call_args[0][1:], (0x111, 505, 0))
