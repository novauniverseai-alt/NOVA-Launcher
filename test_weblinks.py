from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock,patch

import nova
import weblinks


class Links(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.lib=nova.Library(self.base)
        self.call=self.lib.request
        self.game=dict(kind='web',url='Example.org/level?map=2#play')
        win=patch.object(nova,'window',new=Mock(),create=True)
        self.window=win.start()
        self.addCleanup(win.stop)

    def test_url_handling(self):
        self.assertEqual(weblinks.address('HTTPS://EXAMPLE.ORG:443'),'https://example.org/')
        self.assertEqual(weblinks.address('пример.рф/Я'), 'https://xn--e1afmkfd.xn--p1ai/%D0%AF')
        self.assertEqual(weblinks.address('http://localhost:8080/x'),'http://localhost:8080/x')
        for url in ['','bad url','http://','file:///C:/game.exe','C:\\game.exe','javascript:alert(1)',
                    'data:text/plain,hello','http://name:pw@example.org','bad:65536','https://foo.org\nx']:
            with self.subTest(url=url):
                self.assertIn('error',self.call('save',dict(self.game,url=url)))
        self.assertFalse(self.call('get')['games'])

    def test_add_play_edit_delete(self):
        self.call('buy','coil')
        result=self.call('save',self.game)
        key=result['saved']
        self.assertEqual(result['games'][0]['name'],'example.org')
        self.assertEqual(result['games'][0]['id'],key)
        self.assertIn('error',self.call('save',dict(self.game,url='https://example.org/level?map=2#play')))
        self.call('save',dict(self.game,id=key,name='Пример',category='Веб'))
        with patch('nova.subprocess.Popen') as popen:
            snap=self.call('play',key)
            popen.assert_not_called()
        self.window.open_browser.assert_called_once_with('https://example.org/level?map=2#play',key)
        self.window.open_web.assert_not_called()
        self.assertIsNone(snap['current'])
        self.assertEqual(snap['games'][0]['plays'],1)
        self.assertFalse(snap['games'][0]['missing'])
        self.call('fav',key)
        self.assertTrue(nova.Library(self.base).state['games'][0]['fav'])
        self.call('delete',key)
        self.assertFalse(self.lib.state['games'])

    def test_missing_browser(self):
        key=self.call('save',self.game)['saved']
        self.window.open_browser.side_effect=OSError('Браузер не найден')
        self.assertIn('error',self.call('play',key))
        self.assertEqual(self.lib.state['games'][0]['last'],0)

    def test_mixed_library(self):
        exe=self.base/'Пример.exe'
        exe.touch()
        self.call('save',self.game)
        self.call('save',dict(name='Игра',exe=str(exe),folder=''))
        out=self.base/'out.json'
        self.window.pick.return_value=str(out)
        self.assertTrue(self.call('export'))
        other=nova.Library(self.base/'copy')
        games=other.request('import')['games']
        self.assertEqual(len(games),2)
        self.assertTrue(games[0]['review'])
        self.assertIn('error',other.request('play',games[0]['id']))
        self.assertFalse(other.request('save',games[0])['games'][0]['review'])
        self.assertEqual(len(other.request('import')['games']),2)


class Form(TestCase):
    def test_form(self):
        form=weblinks.LinkForm()
        self.addCleanup(form.close)
        def send(method,origin=None,value='example.org'):
            conn=HTTPConnection(form.host,timeout=3)
            headers={'Content-Type':'application/json','Origin':origin or 'http://'+form.host}
            conn.request(method,'/'+form.url.rsplit('/',1)[1],json.dumps({'url':value}),headers)
            res=conn.getresponse()
            res.read()
            conn.close()
            return res.status
        self.assertEqual(send('GET'),200)
        self.assertEqual(send('POST','https://example.org'),403)
        self.assertEqual(send('POST',value='file:///demo'),400)
        self.assertIsNone(form.result)
        self.assertEqual(send('POST'),200)
        self.assertTrue(form.stopped.is_set())
        self.assertEqual(form.result['url'],'https://example.org/')
