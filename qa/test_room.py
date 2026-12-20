import unittest
import test_studio
from quick_mcp import IDENTITIES, ROLES
from trade_core import TradeError
from room import Room
import desk


class DeskTest(unittest.TestCase):
    def setUp(self):
        self.f=test_studio.Studio()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.q=self.f.q
        self.g=Room(self.q,{r:str(i)*43 for i,r in enumerate(IDENTITIES)})

    def run_cmd(self,*args):
        role,tool,params=desk.request(list(args))
        return self.g.call(tool,params,None if role=='cio' else role)

    def meeting(self,goal,stance):
        a=self.run_cmd('scan','BTC',goal,'DEMO')
        self.mid=a['meeting']
        self.assertNotIn('scan_id',a)
        for role in ROLES:
            self.run_cmd('vote',role,self.mid,'BITCOIN',stance,'evidence '+role,'cost','volume')
        return self.run_cmd('tally',self.mid)

    def prepare(self):
        return self.run_cmd('prepare',self.mid,'BITCOIN','BUY','DEMO')

    def test_unanimous(self):
        self.assertEqual(self.meeting('PLAN','BUY')['preview_side'],'BUY')
        self.assertRaises(TradeError,self.run_cmd,'prepare',self.mid,'BITCOIN','SELL','DEMO')
        self.assertRaises(TradeError,self.run_cmd,'prepare',self.mid,'BITCOIN','BUY','LIVE')
        self.assertEqual(self.prepare()['status'],'LOCAL_PREVIEW_ONLY')
        self.assertRaises(TradeError,self.prepare)
        self.assertTrue(self.q.pending)
        self.assertFalse(self.f.api.sent)

    def test_blocked(self):
        self.assertRaises(TradeError,self.run_cmd,'scan','BTC','DRILL_BUY','DEMO')
        self.assertRaises(TradeError,self.run_cmd,'scan','BTC','PLAN','LIVE')
        for goal,stance in [('PLAN','WAIT'),('SELL','BUY'),('RESEARCH','BUY')]:
            self.assertIsNone(self.meeting(goal,stance)['preview_side'])
            self.assertRaises(TradeError,self.prepare)
        self.assertFalse(self.q.pending)
        self.assertRaises(ValueError,desk.request,['confirm'])

    def test_readonly(self):
        self.q.classroom=True
        answer=self.meeting('DRILL_BUY','WAIT')
        self.assertEqual(set(answer['votes'].values()),{'WAIT'})
        self.assertEqual(answer['status'],'EXAMPLE_ONLY')
        self.assertEqual(self.prepare()['status'],'EXAMPLE_ONLY')
        self.assertRaises(TradeError,self.q.approve_here,self.q.pending[0])
        self.assertFalse(self.f.api.sent)

    def test_stale(self):
        self.meeting('BUY','BUY')
        self.g.ballot.until=0
        self.assertRaises(TradeError,self.prepare)
        self.assertFalse(self.q.pending)
