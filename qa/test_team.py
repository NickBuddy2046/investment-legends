"""Offline tests only. No model calls, terminals or broker login."""
from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills'/'legends-council'/'scripts'))
import team


def uid():
    return str(uuid.uuid4())


def stamp(ts):
    return datetime.fromtimestamp(ts,timezone.utc).isoformat().replace('+00:00','Z')


def snapshot(now):
    return dict(session='X'*32,mode='DEMO',symbol='BITCOIN',tick_at=stamp(now-1),tick_size=.01,
                bid=100,ask=101,spread_cap=2,drift_cap=3,account='PRIVATE_NAME',fresh=True,
                m15=dict(closes=[100]*14,last_close=100,first_close=99,atr14=1,low10=98,low20=97,
                         high10=102,high20=104,bar_open_utc=stamp(now-1050),private='PRIVATE_VALUE'))


def report(role,m):
    return json.dumps(dict(meeting=m,role=role,evidence='收市價',risk='樣本少',unknown='缺成交量'))


def receipts(m):
    starts={k:dict(botId=v['botId'],runId=uid(),status='queued') for k,v in m['tasks'].items()}
    results={k:dict(v,status='completed',result=report(k,m['meeting'])) for k,v in starts.items()}
    return starts,results


class TeamTests(unittest.TestCase):
    def setUp(self):
        self.people=[dict(id=uid(),name=v[0]) for v in team.ROLES.values()]
        self.roster=dict(bots=self.people,truncated=False)
        self.bound=team.match('openbot',self.roster)
        self.now=time.time()
        self.snap=snapshot(self.now)
        self.m=team.prepare(self.bound,self.snap,now=self.now)
        self.starts,self.replies=receipts(self.m)
        self.runs=team.started(self.m,self.starts)
        self.result=team.collect(self.m,self.runs,self.replies)

    def test_matching(self):
        self.assertEqual(len(set(self.bound['members'].values())),4)
        self.people.append(dict(id=uid(),name='JIM-SIMONS'))
        self.assertRaises(ValueError,team.match,'openbot',self.roster)
        self.assertEqual(team.match('openbot',self.roster,dict(simons=self.people[3]['id'])),self.bound)
        self.assertRaises(ValueError,team.match,'openbot',self.roster,dict(simons=self.people[1]['id']))

    def test_missing_or_truncated(self):
        self.assertRaises(ValueError,team.match,'openbot',dict(self.roster,truncated=True))
        self.people.pop()
        self.assertRaises(ValueError,team.match,'openbot',self.roster)

    def test_private_fields(self):
        self.assertNotIn('PRIVATE',team.encode(self.m))
        self.assertNotIn('X'*32,team.encode(self.m))
        self.assertNotIn('DEMO',team.encode(self.m))
        self.assertTrue(self.result['full_council'])
        self.assertFalse(self.result['order_authorized'])

    def test_bad_assignments(self):
        for replacement in (dict(botId=uid()),dict(status='failed'),dict(runId=self.runs['buffett'])):
            self.assertRaises(ValueError,team.started,self.m,dict(self.starts,dalio=dict(self.starts['dalio'],**replacement)))

    def test_missing_or_swapped(self):
        for replacement in (dict(status='failed'),dict(botId=uid()),dict(runId=uid()),dict(result='MISSING_SKILL'),
                            dict(result=report('simons',uid())),dict(result=report('dalio',self.m['meeting']))):
            self.assertRaises(ValueError,team.collect,self.m,self.runs,dict(self.replies,simons=dict(self.replies['simons'],**replacement)))
        self.replies.pop('dalio')
        self.assertRaises(ValueError,team.collect,self.m,self.runs,self.replies)

    def test_expiry(self):
        self.assertRaises(ValueError,team.collect,self.m,self.runs,self.replies,self.now+301)
        self.assertRaises(ValueError,team.reuse,self.m,self.result,self.bound,snapshot(self.now+181),self.now+181)

    def test_reuse_guard(self):
        self.assertFalse(team.reuse(self.m,self.result,self.bound,self.snap)['order_authorized'])
        for change in (dict(symbol='BTCUSD'),dict(session='Y'*32),dict(mode='LIVE'),dict(bid=105,ask=106),
                       dict(m15=dict(self.snap['m15'],atr14=2)),dict(drift_cap=50),dict(tick_size=1)):
            self.assertRaises(ValueError,team.reuse,self.m,self.result,self.bound,dict(self.snap,**change))

    def test_bad_snapshot(self):
        for change in (dict(fresh=False),dict(tick_at=stamp(self.now-61089)),dict(bid=float('nan')),
                       dict(ask=104),dict(ask=90),dict(m15=dict(self.snap['m15'],bar_open_utc=stamp(self.now-1850)))):
            self.assertRaises(ValueError,team.prepare,self.bound,dict(self.snap,**change))

    def test_fixture_or_single(self):
        for m in (team.prepare(self.bound),team.prepare(self.bound,self.snap,'dalio')):
            start,end=receipts(m)
            result=team.collect(m,team.started(m,start),end)
            self.assertRaises(ValueError,team.reuse,m,result,self.bound,self.snap)

    def test_no_duplicate_keys(self):
        self.assertRaises(ValueError,team.parse,'{"role": "dalio", "role": "simons"}')

    def test_hermes_adapter(self):
        for k,p in zip(team.ROLES,self.people):
            p['id']='agent-'+k
        m=team.prepare(team.match('hermes',self.roster))
        def fake(cmd,**kwargs):
            role=cmd[2].split('-')[1]
            self.assertEqual(cmd[-1],'legends-'+role)
            self.assertIn(m['meeting'],kwargs['input'])
            return subprocess.CompletedProcess(cmd,0,stdout=report(role,m['meeting']))
        with patch.object(team.shutil,'which',return_value='hermes.exe'),patch.object(team.subprocess,'run',side_effect=fake) as call:
            self.assertTrue(team.run_hermes(m)['full_council'])
            self.assertEqual(call.call_count,4)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'input.json'
            def run(args,data=None):
                if data is not None:
                    path.write_text(json.dumps(data),encoding='utf8')
                with patch.object(sys,'argv',['team.py','--dir',directory]+args):
                    return team.main()
            pair=['pair','--host','openbot','--roster',str(path)]
            run(pair,self.roster)
            m=run(['prepare','--test'])
            start,end=receipts(m)
            options=['--id',m['meeting'],'--input',str(path)]
            run(['started']+options,start)
            self.assertTrue(run(['collect']+options,end)['fixture'])
            self.assertRaises(FileExistsError,run,['collect']+options,end)
            self.people[0]['id']=uid()
            self.assertRaises(ValueError,run,pair,self.roster)

    def test_standalone_pack(self):
        for name in ['chair',*team.ROLES]:
            skill=(ROOT/'openbot'/('legends-'+name)/'SKILL.md').read_text('utf-8')
            self.assertIn('name: legends-'+name,skill)
            for field in ('meeting','role','evidence','risk','unknown'):
                self.assertIn(field,skill)

