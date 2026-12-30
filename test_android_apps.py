"""Android import and the LDPlayer CLI contract, without installing any programs."""
import struct
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import android_apps as android
import nova


def manifest(package='org.example.game', utf8=False):
    strings = bytearray()
    offsets = bytearray()
    for text in ('manifest','package',package):
        offsets.extend(struct.pack('<I',len(strings)))
        if utf8:
            strings.extend(bytes([len(text)]*2)+text.encode()+bytes(1))
        else:
            strings.extend(struct.pack('<H',len(text))+text.encode('utf-16-le')+bytes(2))
    strings.extend(bytes(-len(strings)%4))
    pool=struct.pack('<HH6I',1,28,40+len(strings),3,0,256 if utf8 else 0,40,0)+offsets+strings
    element=struct.pack('<HHIII',258,16,56,1,0xffffffff)
    element+=struct.pack('<II6H',0xffffffff,0,20,20,1,0,0,0)
    element+=struct.pack('<IIIHBBI',0xffffffff,1,2,8,0,3,2)
    return struct.pack('<HHI',3,8,8+len(pool)+len(element))+pool+element


class TestAndroid(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.exe=self.root/'ldconsole.exe'
        self.exe.touch()
        self.apk=self.root/'Пример игры.apk'
        with zipfile.ZipFile(self.apk,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('AndroidManifest.xml',manifest())
        self.player=android.Player(dict(path=str(self.exe),index=3),'org.example.game',{})
        self.lib=nova.Library(self.root)
        host=patch.object(nova,'window',create=True)
        self.win=host.start()
        self.addCleanup(host.stop)
        self.win.pick.side_effect=lambda k:str(self.exe if k=='android' else self.apk)

    def test_binary_xml(self):
        for utf8 in (False,True):
            self.assertEqual(android.manifest_package(manifest(utf8=utf8)),'org.example.game')
        self.assertEqual(android.inspect_apk(self.apk)['name'],'Пример игры')
        self.apk.write_bytes(b'PK')
        with self.assertRaises(ValueError):
            android.inspect_apk(self.apk)

    def test_bad_manifest_and_invalid_arguments(self):
        for pkg in ('','app','test.bad;cmd','a.b c','-x.y','a.b\n'):
            with self.assertRaises(ValueError):
                android.manifest_package(manifest(pkg))
        for index in (-1,1000,'0 --name other'):
            with self.assertRaises(ValueError):
                android.instance(index)
        with self.assertRaises(ValueError):
            android.engine(self.apk)
        self.assertIn('error',self.lib.request('apkInstall',dict(package='org.example.game')))

    def test_only_target_selected_instance(self):
        with patch('android_apps.subprocess.run',return_value=Mock(returncode=0,stdout=b'package:org.example.game.plus\r\n')) as run:
            self.assertFalse(self.player.installed())
            self.assertEqual(run.call_args.args[0],[str(self.exe),'adb','--index','3','--command','shell pm list packages org.example.game'])
            self.assertFalse(run.call_args.kwargs.get('shell'))
        with patch('android_apps.subprocess.run',side_effect=subprocess.TimeoutExpired('ldconsole',15)):
            with self.assertRaisesRegex(ValueError,'не отвечает'):
                self.player.status()

    def test_start_and_confirm_package(self):
        apk=android.inspect_apk(self.apk)
        self.player.command=Mock(side_effect=['3,Android,0,0,0,-1,-1','','3,Android,10,11,1,12,13','package:/android.apk','','','package:org.example.game'])
        self.player.prepare(apk,Mock())
        self.assertEqual((self.player.hwnd,self.player.pid),(10,12))
        self.player.command.assert_any_call('launch')
        self.player.command.assert_any_call('installapp','--filename',str(self.apk),timeout=120)

    def test_no_install_on_launch_or_changed_file(self):
        apk=android.inspect_apk(self.apk)
        self.apk.write_bytes(b'damaged')
        for arg in (apk,None):
            self.player.command=Mock(side_effect=['3,Android,10,11,1,12,13','package:/android.apk',''])
            with self.assertRaises(ValueError):
                self.player.prepare(arg,Mock())
            self.assertEqual(self.player.command.call_count,3)

    def test_failed_launch(self):
        self.player.command=Mock(side_effect=['3,Android,10,11,1,12,13','package:/android.apk','package:org.example.game','Error: missing activity'])
        with self.assertRaisesRegex(ValueError,'не подтвердил'):
            self.player.prepare(None,Mock())

    def test_close_only_original_instance(self):
        self.player.stop.set()
        self.player.pid,self.player.hwnd=12,10
        self.player.alive=Mock(return_value=True)
        self.player.command=Mock(side_effect=['3,Android,10,11,1,999,13','3,Android,10,11,1,12,13',''])
        self.player.wait()
        self.assertEqual(self.player.command.call_count,1)
        self.player.wait()
        self.player.command.assert_called_with('killapp','--packagename','org.example.game')

    def test_safe_mode(self):
        self.lib.safe=True
        for action in ('apkPick','apkEngine','apkIndex','apkInstall'):
            self.assertIn('error',self.lib.request(action))
        self.win.pick.assert_not_called()

    def test_cancel_before_setup(self):
        self.player.stop.set()
        job=android.Job(self.player,{})
        with patch('android_apps.subprocess.run') as run:
            job.run()
            run.assert_not_called()
            self.assertTrue(job.done.is_set())
            self.assertIn('отменено',job.error)

    def test_library_lifecycle(self):
        call=self.lib.request
        self.assertIn('path',call('apkEngine'))
        self.assertEqual(call('apkIndex','3')['index'],3)
        def finish():
            self.assertTrue(self.lib.android_job.done.wait(3))
            return call('apkPoll')
        with patch.object(android.Player,'command',return_value='3,Android,10,11,1,12,13'), \
                patch.object(android.Player,'shell',side_effect=lambda cmd,*args:'Status: ok' if cmd.startswith('am ') else 'package:org.example.game'):
            for _ in range(2):
                apk=call('apkPick')
                self.assertTrue(call('apkInstall',apk)['androidPending'])
                self.assertIn('error',call('profile',{}))
                result=finish()
                self.assertEqual(len(result['games']),1)
            key=result['saved']
            self.apk.unlink()
            self.assertFalse(nova.Library(self.root).request('get')['games'][0]['missing'])
            restored=threading.Event()
            self.win.restore.side_effect=restored.set
            with patch.object(android.Player,'alive',return_value=True):
                self.assertTrue(call('play',key)['androidPending'])
                self.assertEqual(finish()['current'],key)
                self.win.launch.assert_called_once()
                self.assertIn('error',call('delete',key))
                call('close')
                self.assertTrue(restored.wait(3))
                self.win.close_game.assert_not_called()
            self.assertEqual(call('get')['games'][0]['plays'],1)
            self.assertFalse(call('delete',key)['games'])
