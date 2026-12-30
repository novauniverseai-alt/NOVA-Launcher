import hashlib
import io
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import driver
import nova

DATA = b'unit tests only'
ID = '{00000000-0000-0000-0000-000000000001}'


class Response(io.BytesIO):
    headers = {}

    def geturl(self):
        return driver.URL


class Tests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        replacements = dict(supported=lambda: True, installed=Mock(return_value=('', '')),
                            verify_signature=Mock(), run_setup=Mock(), uninstall=Mock(),
                            urlopen=Mock(side_effect=lambda *a,**kw: Response(DATA)),
                            SHA256=hashlib.sha256(DATA).hexdigest(), SIZE=len(DATA))
        p = patch.multiple(driver, **replacements)
        p.start()
        self.addCleanup(p.stop)
        self.manager = driver.DriverManager(self.root)

    def run_task(self, action):
        self.manager.request(action)
        self.manager.worker.join(timeout=3)
        state = self.manager.request('poll')
        self.assertFalse(state['waiting'])
        return state

    def test_auto_no_execution_and_cache_reuse(self):
        self.assertTrue(self.run_task('auto')['cached'])
        self.assertTrue(self.run_task('download')['cached'])
        self.assertEqual(driver.urlopen.call_count,1)
        driver.run_setup.assert_not_called()

    def test_partial_bad_hash_oversize(self):
        for content in (DATA[:-1], b'x'*len(DATA), DATA+b'0'):
            driver.urlopen.side_effect = lambda *a,**k: Response(content)
            self.assertEqual(self.run_task('install')['phase'],'error')
            self.assertFalse(self.manager.path.exists())
        driver.run_setup.assert_not_called()

    def test_unsafe_redirect(self):
        for url in ('http://github.com/abc','https://fake.com/file'):
            r=Response(DATA)
            r.geturl=lambda:url
            driver.urlopen.side_effect=lambda *a,**kw:r
            self.assertEqual(self.run_task('auto' if 'http:' in url else 'download')['phase'],'error')
            self.assertFalse(self.manager.path.exists())

    def test_network_failure_and_manual_retry(self):
        driver.urlopen.side_effect=TimeoutError()
        self.assertEqual(self.run_task('auto')['phase'],'error')
        driver.urlopen.side_effect=lambda *a,**kw:Response(DATA)
        self.assertTrue(self.run_task('download')['cached'])

    def test_cancel_and_single_worker(self):
        started,release=threading.Event(),threading.Event()
        def slow(*args,**kw):
            started.set()
            release.wait(2)
            return Response(DATA)
        driver.urlopen.side_effect=slow
        self.manager.request('auto')
        self.assertTrue(started.wait(2))
        self.manager.request('download')
        self.manager.request('cancel')
        release.set()
        self.manager.worker.join(3)
        self.assertEqual(driver.urlopen.call_count,1)
        self.assertTrue(self.manager.skip.exists())
        self.assertFalse(self.manager.path.exists())

    def test_delete_file_not_driver(self):
        self.run_task('auto')
        driver.installed.return_value=(driver.VERSION,ID)
        self.assertFalse(self.run_task('clear')['cached'])
        self.manager=driver.DriverManager(self.root)
        driver.installed.return_value=('', '')
        self.assertFalse(self.run_task('auto')['cached'])
        driver.uninstall.assert_not_called()

    def test_trust_failure(self):
        driver.verify_signature.side_effect=ValueError('Подпись отклонена')
        self.assertEqual(self.run_task('install')['phase'],'error')
        driver.run_setup.assert_not_called()

    def test_changed_after_verification(self):
        driver.verify_signature.side_effect=lambda p:p.write_bytes(b'changed')
        self.assertEqual(self.run_task('install')['phase'],'error')
        driver.run_setup.assert_not_called()

    def test_install_and_uninstall(self):
        def setup(path):
            self.assertTrue(driver.valid(path))
            driver.installed.return_value=(driver.VERSION,ID)
            return 0
        driver.run_setup.side_effect=setup
        self.assertEqual(self.run_task('install')['installed'],driver.VERSION)
        driver.verify_signature.assert_called_once_with(self.manager.path)
        def remove(code):
            self.assertEqual(code,ID)
            driver.installed.return_value=('', '')
            return 0
        driver.uninstall.side_effect=remove
        self.assertFalse(self.run_task('remove')['installed'])
        self.assertTrue(self.manager.path.exists())
        self.assertTrue(self.manager.skip.exists())

    def test_update(self):
        driver.installed.return_value=('1.16.115',ID)
        self.assertTrue(self.run_task('check')['older'])
        driver.run_setup.return_value=3010
        self.assertIn('перезагрузите',self.run_task('update')['message'])
        driver.run_setup.assert_called_once()

    def test_no_downgrade_or_unknown(self):
        for version in ('1.16.116.0','1.17.333','1.22.0','?'):
            driver.installed.return_value=(version,ID)
            for action in ('auto','update','install'):
                self.run_task(action)
        driver.run_setup.assert_not_called()
        driver.urlopen.assert_not_called()

    def test_unconfirmed_removal(self):
        driver.installed.return_value=('1.16.116',ID)
        driver.uninstall.return_value=0
        state=self.run_task('remove')
        self.assertIn('не подтверждено',state['message'])
        self.assertEqual(state['installed'],'1.16.116')

    def test_blocked_while_playing_and_safe(self):
        lib=nova.Library(self.root)
        lib.current='test'
        self.assertIn('error',lib.request('driver','install'))
        lib.current=None
        lib.safe=True
        self.assertIn('error',lib.request('driver','remove'))
        lib.safe=False
        self.assertIn('error',lib.request('driver','http://example.com'))
        driver.run_setup.assert_not_called()
        driver.uninstall.assert_not_called()

    def test_cleanup_corrupt_files(self):
        self.manager.path.parent.mkdir()
        self.manager.path.write_bytes(b'broken')
        state=self.run_task('check')
        self.assertTrue(state['stored'])
        self.assertFalse(state['cached'])
        self.run_task('clear')
        self.assertFalse(self.manager.path.exists())

    def test_driver_changed_before_setup(self):
        driver.verify_signature.side_effect=lambda p:setattr(driver.installed,'return_value',('1.22.0',ID))
        self.assertEqual(self.run_task('install')['phase'],'error')
        driver.run_setup.assert_not_called()

    def test_no_actions_on_unsupported_os(self):
        with patch.object(driver,'supported',return_value=False):
            manager=driver.DriverManager(self.root)
            for action in ['auto','download','install','update','remove']:
                self.assertFalse(manager.request(action)['supported'])
        driver.urlopen.assert_not_called()
        driver.uninstall.assert_not_called()
        driver.run_setup.assert_not_called()

    def test_cancelled_maintenance(self):
        driver.installed.return_value=(driver.VERSION,ID)
        driver.uninstall.return_value=1602
        self.assertIn('отменено',self.run_task('remove')['message'])
        self.assertFalse(self.manager.skip.exists())

    def test_control_panel_fallback(self):
        driver.installed.return_value=(driver.VERSION,'')
        driver.uninstall.return_value=None
        self.assertIn('Программах и компонентах',self.run_task('remove')['message'])
        driver.uninstall.assert_called_once_with('')
