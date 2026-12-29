from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
import nova


class ArcadeTests(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        self.lib=nova.Library(self.folder)
        self.call=self.lib.request

    def test_prices_and_ownership(self):
        self.assertIn('error',self.call('buy','invalid'))
        self.assertIn('error',self.call('begin','spark'))
        for key,balance in [('spark',30),('spark',30),('coil',30),('prism',0)]:
            self.assertEqual(self.call('buy',key)['credits'],balance)
        self.assertEqual(len(self.call('get')['games']),3)
        self.call('fav','coil')
        restored=nova.Library(self.folder).request('get')
        self.assertTrue(next(g['fav'] for g in restored['games'] if g['id']=='coil'))
        self.assertEqual(restored['credits'],0)

    def test_isolation_and_record(self):
        self.call('buy','spark')
        for score in (180,50):
            self.assertIs(self.call('begin','spark'),True)
            self.assertIn('error',self.call('profile',{'name':'Второй','avatar':'♜'}))
            self.assertIn('error',self.call('finish',dict(id='coil',score=200,time=100)))
            self.call('finish',dict(id='spark',score=score,time=1))
        other=self.call('profile',{'name':'Второй','avatar':'♜'})
        self.assertEqual(other['credits'],90)
        self.assertEqual(other['games'],[])
        self.call('buy','prism')
        original=self.call('profile',{'id':'main'})
        self.assertEqual(original['credits'],30)
        self.assertEqual(original['games'][0]['best'],180)
        self.assertEqual(original['games'][0]['plays'],2)
