"""RC2 regression coverage: actual SQLite and loopback HTTP; no live broker."""
from pathlib import Path
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib, json, os, secrets, sqlite3, subprocess, sys, tempfile, unittest, uuid
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bridge'),str(ROOT/'mt5'),str(ROOT)]
from managed import ManagedRelay
from relay import Store, Server, TradeError
from bridge_panel import ReceiptCache
from client import Client, BridgeError, begin_pairing
from snapshot import export_market
from trade_core import utc_now, make_ticket
from test_trade import FakeMT5

class PairingRegressions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)
        self.relay=ManagedRelay(self.path/'relay',0); self.addCleanup(self.relay.stop)
        self.api=FakeMT5()
    def connect(self,symbol='XAUUSD',account=123456):
        self.relay.start(symbol,identity=(account,'DemoBroker','USD','terminal64.exe','data',symbol),allow_switch=True)
        self.desk=Client(self.relay.url,self.relay.config['desk_token']); self.pair=begin_pairing(self.desk,symbol)
        self.ai=Client(self.relay.url,self.relay.config['ai_token'],self.pair)
        self.research=Client(self.relay.url,self.relay.config['research_token'])
        self.publish(symbol)
    def publish(self,symbol='XAUUSD'):
        now=utc_now(); self.api.tick.time_msc=int(now.timestamp()*1000); self.api.tick.time=int(now.timestamp())
        self.api.symbol_info=lambda s:self.api.info if s==symbol else None
        self.snapshot=export_market(self.api,symbol,now)
        self.desk.call('POST','/v1/desk/snapshot',self.snapshot)
    def ticket(self,symbol='XAUUSD'):
        return make_ticket(symbol,'BUY',.01,2290.,2320.,2300.2)
    def submit(self,t=None):
        t=t or self.ticket(); self.ai.call('POST','/v1/proposals',t); return t
    def assert_http(self,code,client,method,path,data=None):
        with self.assertRaises(BridgeError) as err: client.call(method,path,data)
        self.assertEqual(err.exception.http_status,code)
    def test_account_switch_unseen_draft_and_all_tokens_revoked(self):
        self.connect(); old=dict(self.relay.config); prior=self.pair; t=self.submit(); self.relay.stop()
        self.connect(account=999999)
        self.assertNotEqual(prior,self.pair); self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket'])
        self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['state'],'PAIRING_ENDED_NO_RECEIPT')
        for key,path in [('ai_token','/v1/status'),('research_token','/v1/market'),('desk_token','/v1/desk/inbox')]:
            self.assertNotEqual(old[key],self.relay.config[key]); self.assert_http(401,Client(self.relay.url,old[key],prior),'GET',path)
        self.assert_http(409,self.ai,'POST','/v1/proposals',t); fresh=self.submit(); self.assertEqual(self.desk.call('GET','/v1/desk/inbox')['ticket'],fresh)
        self.assertFalse(self.api.sent)
    def test_switch_symbol_and_return_preserves_single_ledger(self):
        self.connect(); t=self.submit(); prior=self.pair; cfg=dict(self.relay.config)
        receipt={'proposal_id':t['proposal_id'],'state':'DECLINED','retcode':None,'price':None,'volume':None}
        self.desk.call('POST','/v1/desk/receipt',receipt); self.relay.stop(); self.connect('GOLD',account=999999)
        self.assertNotEqual(cfg['ai_token'],self.relay.config['ai_token']); self.assertNotEqual(prior,self.pair)
        self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['receipt'],receipt)
        second=self.submit(self.ticket('GOLD')); self.relay.stop(); self.connect('XAUUSD')
        self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket']); self.assertEqual(self.ai.call('GET','/v1/proposals/'+second['proposal_id'])['state'],'PAIRING_ENDED_NO_RECEIPT')
        self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['receipt'],receipt)
        self.assert_http(409,self.ai,'POST','/v1/proposals',t); self.assertFalse(self.api.sent)
    def test_same_context_restart_new_pairing_reuses_tokens_not_drafts(self):
        self.connect(); prior=self.pair; cfg=dict(self.relay.config); t=self.submit(); self.relay.stop(); self.connect()
        self.assertEqual(cfg,self.relay.config); self.assertNotEqual(prior,self.pair)
        self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket'])
        self.assert_http(400,Client(self.relay.url,cfg['ai_token'],prior),'POST','/v1/proposals',self.ticket())
        self.assert_http(409,self.ai,'POST','/v1/proposals',t)
    def test_draft_requires_current_pairing_header(self):
        self.connect(); t=self.ticket()
        self.assert_http(400,Client(self.relay.url,self.relay.config['ai_token']),'POST','/v1/proposals',t)
        self.assert_http(400,Client(self.relay.url,self.relay.config['ai_token'],str(uuid.uuid4())),'POST','/v1/proposals',t)
        self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket'])
    def test_superseded_desk_cannot_write_or_read_inbox(self):
        self.connect(); t=self.submit(); old=self.desk; next_desk=Client(self.relay.url,self.relay.config['desk_token']); begin_pairing(next_desk,'XAUUSD')
        for method,path,data in [('POST','/v1/desk/snapshot',self.snapshot),('GET','/v1/desk/inbox',None),('POST','/v1/desk/unpair',{}),('POST','/v1/desk/receipt',{'proposal_id':t['proposal_id'],'state':'DECLINED','retcode':None,'price':None,'volume':None})]: self.assert_http(400,old,method,path,data)
        self.assertIsNone(next_desk.call('GET','/v1/desk/inbox')['ticket'])
        self.assertFalse(self.ai.call('GET','/v1/status')['usable_quote'])
    def test_pair_compare_and_set_rejects_stale_request(self):
        self.connect(); prior=self.pair; c=Client(self.relay.url,self.relay.config['desk_token']); next_id=begin_pairing(c,'XAUUSD')
        self.assert_http(409,self.desk,'POST','/v1/desk/pair',{'pairing_id':str(uuid.uuid4()),'previous_pairing_id':prior,'symbol':'XAUUSD'})
        self.assertEqual(c.call('GET','/v1/desk/pairing')['pairing_id'],next_id)
    def test_concurrent_pair_and_submit_never_exposes_old_draft(self):
        self.connect(); t=self.ticket(); c=Client(self.relay.url,self.relay.config['desk_token'])
        def submit():
            try: self.ai.call('POST','/v1/proposals',t)
            except BridgeError as e: self.assertEqual(e.http_status,400)
        with ThreadPoolExecutor(max_workers=2) as pool:
            x=pool.submit(submit); y=pool.submit(begin_pairing,c,'XAUUSD'); x.result(); y.result()
        self.assertIsNone(c.call('GET','/v1/desk/inbox')['ticket'])
        self.assertFalse(self.api.sent)
    def test_late_receipt_can_reconcile_history_not_reactivate(self):
        self.connect(); t=self.submit(); self.relay.stop(); self.connect(account=999999)
        receipt={'proposal_id':t['proposal_id'],'state':'UNKNOWN','retcode':None,'price':None,'volume':None}
        self.desk.call('POST','/v1/desk/receipt',receipt); self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['receipt'],receipt)
        self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket']); self.assert_http(409,self.ai,'POST','/v1/proposals',t)
    def test_legacy_database_drafts_migrated_as_history_and_receipts_preserved(self):
        t=self.ticket(); done=self.ticket(); r={'proposal_id':done['proposal_id'],'state':'DECLINED','retcode':None,'price':None,'volume':None}; folder=self.path/'relay'; folder.mkdir(); db=folder/'relay.sqlite3'
        with closing(sqlite3.connect(db)) as c,c:
            c.execute('CREATE TABLE market (id INTEGER PRIMARY KEY, payload TEXT NOT NULL, received TEXT NOT NULL)'); c.execute('CREATE TABLE proposals (id TEXT PRIMARY KEY, payload TEXT NOT NULL, expires TEXT NOT NULL, receipt TEXT, received TEXT)'); c.execute('CREATE TABLE settings (id INTEGER PRIMARY KEY, symbol TEXT NOT NULL)'); c.execute("INSERT INTO settings VALUES (1,'XAUUSD')")
            for ticket,receipt in [(t,None),(done,r)]: c.execute('INSERT INTO proposals VALUES (?,?,?,?,?)',(ticket['proposal_id'],json.dumps(ticket),ticket['expires_at'],json.dumps(receipt) if receipt else None,ticket['created_at'] if receipt else None))
        old={'symbol':'XAUUSD',**{k:secrets.token_urlsafe(32) for k in ('ai_token','desk_token','research_token')}}; (folder/'private-config.json').write_text(json.dumps(old)); self.connect()
        self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['state'],'PAIRING_ENDED_NO_RECEIPT'); self.assertEqual(self.ai.call('GET','/v1/proposals/'+done['proposal_id'])['receipt'],r)
        self.assertIsNone(self.desk.call('GET','/v1/desk/inbox')['ticket']); self.assert_http(409,self.ai,'POST','/v1/proposals',t); self.assertNotEqual(self.relay.config['desk_token'],old['desk_token'])
    def test_legacy_receipt_cache_is_history_only(self):
        t=self.ticket(); db=self.path/'receipts.sqlite3'; origin='http://127.0.0.1:8765'
        with closing(sqlite3.connect(db)) as c,c:
            c.execute('CREATE TABLE remote (origin TEXT NOT NULL,id TEXT NOT NULL,ticket TEXT NOT NULL,receipt TEXT,synced INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(origin,id))'); c.execute('INSERT INTO remote VALUES (?,?,?,NULL,0)',(origin,t['proposal_id'],json.dumps(t)))
        cache=ReceiptCache(db); self.assertTrue(cache.is_remote(t['proposal_id']))
        for p in (None,str(uuid.uuid4())):
            with self.assertRaises(TradeError): cache.check_ticket(t,origin,p)
        with self.assertRaises(TradeError): cache.remember(origin,t,str(uuid.uuid4()))
    def test_old_server_generation_fenced_even_if_still_reachable(self):
        self.connect(); old=self.desk; old_store=self.relay.server.store; new=ManagedRelay(self.path/'relay',0); self.addCleanup(new.stop)
        new.start('XAUUSD',identity=(999999,'DemoBroker','USD','terminal64.exe','data','XAUUSD'),allow_switch=True)
        c=Client(new.url,new.config['desk_token']); ident=begin_pairing(c,'XAUUSD')
        self.assert_http(400,old,'POST','/v1/desk/snapshot',self.snapshot); self.assert_http(400,old,'GET','/v1/desk/pairing')
        old_store.close_session(); self.assertEqual(c.call('GET','/v1/desk/pairing')['pairing_id'],ident)
    def test_cli_requires_pairing_argument_and_refuses_old_pairing(self):
        self.connect(); t=self.ticket(); f=self.path/'draft.json'; f.write_text(json.dumps(t)); prior=self.pair; self.relay.stop(); self.connect()
        env={**os.environ,'LEGENDS_BRIDGE_URL':self.relay.url,'LEGENDS_AI_TOKEN':self.relay.config['ai_token']}; script=ROOT/'skills/legends-execution/scripts/bridge_client.py'
        cmd=[sys.executable,str(script),'draft',str(f)]
        for args in ([],['--pairing-id',prior]): self.assertNotEqual(subprocess.run(cmd+args,env=env,capture_output=True).returncode,0)
        self.assertEqual(subprocess.run(cmd+['--pairing-id',self.pair],env=env,capture_output=True).returncode,0); self.assertFalse(self.api.sent)
    def test_read_and_ai_roles_cannot_pair_or_unpair(self):
        self.connect()
        for c in (self.ai,self.research):
            for method,path,data in [('POST','/v1/desk/pair',{}),('POST','/v1/desk/unpair',{}),('GET','/v1/desk/pairing',None)]: self.assert_http(403,c,method,path,data)

if __name__=='__main__': unittest.main(verbosity=2)
