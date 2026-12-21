from pathlib import Path
import sys, tempfile, json, unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace as NS
from dataclasses import replace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'mt5'))
from trade_core import *
from snapshot import export_market

NOW=datetime(2026,12,18,12,0,0,tzinfo=timezone.utc)

class FakeMT5:
    # Values match common MT5 constants; mock is not the actual terminal implementation.
    ACCOUNT_TRADE_MODE_DEMO=0; SYMBOL_TRADE_MODE_FULL=4; SYMBOL_TRADE_MODE_LONGONLY=1; SYMBOL_TRADE_MODE_SHORTONLY=2
    SYMBOL_TRADE_EXECUTION_REQUEST=0; SYMBOL_TRADE_EXECUTION_INSTANT=1; SYMBOL_TRADE_EXECUTION_MARKET=2
    ORDER_TYPE_BUY=0; ORDER_TYPE_SELL=1; ORDER_FILLING_FOK=0; ORDER_FILLING_IOC=1; ORDER_TIME_GTC=0; TRADE_ACTION_DEAL=1
    TRADE_RETCODE_DONE=10009; TRADE_RETCODE_DONE_PARTIAL=10010; TRADE_RETCODE_PLACED=10008
    TIMEFRAME_M15=15; TIMEFRAME_M30=30; TIMEFRAME_H1=16385; TIMEFRAME_H4=16388; TIMEFRAME_D1=16408
    def __init__(self):
        self.terminal=NS(connected=True,trade_allowed=True,tradeapi_disabled=False,path='/demo/terminal')
        self.account=NS(login=123456,server='DemoBroker',currency='USD',trade_mode=0,trade_allowed=True,trade_expert=True,equity=10000.0,margin_free=10000.0)
        self.info=NS(visible=True,trade_mode=4,order_mode=49,point=.01,trade_tick_size=.01,volume_min=.01,volume_max=10.,volume_step=.01,volume_limit=10.,trade_stops_level=20,trade_exemode=2,filling_mode=3)
        self.tick=NS(bid=2300.0,ask=2300.2,time_msc=int(NOW.timestamp()*1000),time=int(NOW.timestamp()))
        self.positions=(); self.orders=(); self.checked=NS(retcode=0,comment='OK'); self.result=NS(retcode=10009,deal=123,order=456,volume=.01,price=2300.2,comment='done')
        self.sent=[]; self.checks=[]; self.rates_calls=[]; self.account_reads=0; self.margin=200.; self.send_exception=None; self.missing_frames=set()
    def terminal_info(self): return self.terminal
    def account_info(self): self.account_reads+=1; return self.account
    def positions_get(self): return self.positions
    def orders_get(self): return self.orders
    def symbol_info(self,s): return self.info if s=='XAUUSD' else None
    def symbol_select(self,s,visible): self.info.visible=visible; return True
    def symbol_info_tick(self,s): return self.tick
    def order_calc_profit(self,kind,s,v,entry,sl): return 100*v*(sl-entry)*(1 if kind==0 else -1)
    def order_calc_margin(self,*args): return self.margin
    def order_check(self,r): self.checks.append(r); return self.checked
    def order_send(self,r):
        self.sent.append(r)
        if self.send_exception: raise self.send_exception
        return self.result
    periods={15:900,30:1800,16385:3600,16388:14400,16408:86400}
    def copy_rates_from_pos(self,s,tf,pos,count):
        self.rates_calls.append((s,tf,pos,count))
        if tf in self.missing_frames: return None
        return [{'time':int(NOW.timestamp())-86400*(count-i),'open':2300.,'high':2305.,'low':2295.,'close':2301.,'tick_volume':10,'spread':20} for i in range(count)]
    def initialize(self,path=None): return True
    def shutdown(self): pass

class TradeTests(unittest.TestCase):
    def setUp(self):
        self.api=FakeMT5(); self.limits=Limits(); self.t=make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2,NOW)
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.j=Journal(Path(self.tmp.name)/'attempts.sqlite')
    def p(self,**changes):
        t=dict(self.t,**changes); return preview(self.api,t,self.limits,NOW)
    def blocked(self,**changes):
        with self.assertRaises(TradeError): self.p(**changes)
        self.assertEqual(self.api.sent,[])
    def submit(self,old=None,confirm='DEMO 123456',now=NOW,ticket=None,limits=None):
        return send_approved(self.api,old or self.p(),ticket or self.t,limits or self.limits,self.j,confirm,now)
    def test_preview_no_send(self):
        p=self.p(); self.assertEqual(self.api.sent,[]); self.assertEqual(len(self.api.checks),1); self.assertGreater(p.risk_estimate,10); self.assertLess(p.risk_estimate,p.risk_budget); self.assertNotIn('price',p.request); self.assertEqual(p.filling,'FOK')
    def test_demo_send_once(self):
        p=self.p(); r=self.submit(p); self.assertEqual(r['state'],'DONE'); self.assertEqual(len(self.api.sent),1); self.assertEqual(self.j.rows()[0][1],'DONE')
    def test_real_blocked(self): self.api.account.trade_mode=2; self.blocked()
    def test_contest_blocked(self): self.api.account.trade_mode=1; self.blocked()
    def test_unknown_account_blocked(self): self.api.account.trade_mode=None; self.blocked()
    def test_account_changed(self):
        p=self.p(); self.api.account.login=654321
        with self.assertRaises(TradeError): self.submit(p)
        self.assertFalse(self.api.sent)
    def test_server_changed(self):
        p=self.p(); self.api.account.server='Other'
        with self.assertRaises(TradeError): self.submit(p)
    def test_real_switch_before_send(self):
        p=self.p(); self.api.account.trade_mode=2
        with self.assertRaises(TradeError): self.submit(p)
        self.assertFalse(self.api.sent)
    def test_terminal_path_changed(self):
        p=self.p(); self.api.terminal.path='/other'
        with self.assertRaises(TradeError): self.submit(p)
    def test_trade_disabled(self): self.api.terminal.trade_allowed=False; self.blocked()
    def test_external_api_disabled(self): self.api.terminal.tradeapi_disabled=True; self.blocked()
    def test_expert_permission_disabled(self): self.api.account.trade_expert=False; self.blocked()
    def test_positions_blocked(self): self.api.positions=(NS(ticket=1),); self.blocked()
    def test_pending_blocked(self): self.api.orders=(NS(ticket=1),); self.blocked()
    def test_unknown_positions_blocked(self): self.api.positions=None; self.blocked()
    def test_wrong_symbol(self): self.blocked(symbol='XAUUSD.r')
    def test_volume_over_local_limit(self): self.blocked(volume=.02)
    def test_volume_step(self): self.limits=replace(self.limits,max_volume=.1); self.blocked(volume=.015)
    def test_volume_min(self): self.blocked(volume=.001)
    def test_volume_limit(self): self.api.info.volume_limit=.005; self.blocked()
    def test_bad_sl_tick(self): self.blocked(sl=2290.001)
    def test_wrong_sl_side(self): self.blocked(sl=2301.)
    def test_missing_tp(self):
        t=dict(self.t); del t['tp'];
        with self.assertRaises(TradeError): validate_ticket(t,NOW)
    def test_sl_too_close(self): self.blocked(sl=2299.9)
    def test_tp_too_close_after_buffer(self): self.blocked(tp=2300.3)
    def test_stale_tick(self): self.api.tick.time_msc-=30000; self.blocked()
    def test_future_tick(self): self.api.tick.time_msc+=30000; self.blocked()
    def test_spread(self): self.api.tick.ask=2301.; self.blocked()
    def test_crossed_quote(self): self.api.tick.bid=2300.3; self.blocked()
    def test_price_drift(self): self.blocked(reference_price=2298.)
    def test_risk_budget(self): self.api.account.equity=100.; self.blocked()
    def test_margin_cap(self): self.api.margin=3000.; self.blocked()
    def test_no_profit_calc(self): self.api.order_calc_profit=lambda *x:None; self.blocked()
    def test_order_check_refused(self): self.api.checked=NS(retcode=10019,comment='no money'); self.blocked()
    def test_order_check_none(self): self.api.checked=None; self.blocked()
    def test_no_fill_policy(self): self.api.info.filling_mode=0; self.blocked()
    def test_ioc_policy(self): self.api.info.filling_mode=2; self.assertEqual(self.p().filling,'IOC')
    def test_instant_fok_and_price(self): self.api.info.trade_exemode=1; self.api.info.filling_mode=0; self.assertEqual(self.p().request['price'],2300.2)
    def test_side_restricted(self): self.api.info.trade_mode=2; self.blocked()
    def test_protection_required(self): self.api.info.order_mode=1; self.blocked()
    def test_sell_valid(self):
        t=make_ticket('XAUUSD','SELL',.01,2310.,2280.,2300.,NOW); p=preview(self.api,t,self.limits,NOW); self.assertEqual(p.request['type'],1); self.assertEqual(p.price,2300.)
    def test_wrong_confirmation(self):
        with self.assertRaises(TradeError): self.submit(confirm='YES')
        self.assertFalse(self.api.sent)
    def test_changed_ticket(self):
        p=self.p(); t=dict(self.t,tp=2330.)
        with self.assertRaises(TradeError): self.submit(p,ticket=t)
    def test_changed_limits(self):
        p=self.p()
        with self.assertRaises(TradeError): self.submit(p,limits=replace(self.limits,max_volume=.02))
    def test_expired_preview(self):
        p=self.p()
        with self.assertRaises(TradeError): self.submit(p,now=NOW+timedelta(seconds=61))
    def test_risk_increased(self):
        p=self.p(); self.api.tick.ask=2300.25
        with self.assertRaises(TradeError): self.submit(p)
        self.assertFalse(self.api.sent)
    def test_duplicate_same_id(self):
        p=self.p(); self.submit(p)
        with self.assertRaises(TradeError): self.submit(p)
        self.assertEqual(len(self.api.sent),1)
    def test_unknown_no_retry(self):
        self.api.result=None; r=self.submit(); self.assertEqual(r['state'],'UNKNOWN')
        self.t=make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2,NOW)
        with self.assertRaises(TradeError): self.submit()
        self.assertEqual(len(self.api.sent),1)
    def test_partial(self): self.api.result.retcode=10010; self.assertEqual(self.submit()['state'],'PARTIAL')
    def test_placed(self): self.api.result.retcode=10008; self.assertEqual(self.submit()['state'],'PLACED')
    def test_rejected(self): self.api.result.retcode=10016; self.assertEqual(self.submit()['state'],'REJECTED')
    def test_exception_unknown(self): self.api.send_exception=RuntimeError('timeout'); self.assertEqual(self.submit()['state'],'UNKNOWN'); self.assertEqual(len(self.api.sent),1)
    def test_done_without_id_unknown(self): self.api.result.deal=0; self.api.result.order=0; self.assertEqual(self.submit()['state'],'UNKNOWN')
    def test_manual_reconcile_does_not_reuse_id(self):
        self.api.result=None; self.submit(); ident=self.t['proposal_id']
        with self.assertRaises(TradeError): self.j.reconcile(ident,'terminal checked manually','wrong')
        self.j.reconcile(ident,'terminal history checked manually; no fill','RECONCILE '+ident); self.assertEqual(self.j.rows()[0][1],'RECONCILED')
        with self.assertRaises(TradeError): self.submit()
        self.assertEqual(len(self.api.sent),1)
    def test_crash_reservation_blocks(self):
        self.j.reserve(self.p()); self.t=make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2,NOW)
        with self.assertRaises(TradeError): self.submit()
        self.assertFalse(self.api.sent)
    def test_live_ticket_blocked(self): self.blocked(mode='LIVE')
    def test_extra_field_blocked(self): self.blocked(auto_approve=True)
    def test_bool_not_number(self): self.blocked(volume=True)
    def test_nan_not_number(self): self.blocked(volume=float('nan'))
    def test_expired_ticket(self): self.blocked(created_at='2000-01-01T00:00:00Z',expires_at='2000-01-01T00:05:00Z')
    def test_expiry_too_long(self): self.blocked(expires_at=stamp(NOW+timedelta(minutes=11)))
    def test_future_ticket(self): self.blocked(created_at=stamp(NOW+timedelta(minutes=1)))
    def test_duplicate_json_keys(self):
        with self.assertRaises(TradeError): load_ticket('{"schema":"x","schema":"y"}',NOW)
    def test_invalid_json_constant(self):
        with self.assertRaises(TradeError): load_ticket('{"volume":NaN}',NOW)
    def test_non_uuid(self): self.blocked(proposal_id='made-up')
    def test_expired_example(self):
        with self.assertRaises(TradeError): load_ticket((ROOT/'skills/legends-execution/assets/example-expired.json').read_text(),NOW)
    def test_limits_hard_risk_cap(self):
        self.limits=replace(self.limits,risk_pct=2.1); self.blocked()
    def test_limits_margin_cap(self): self.limits=replace(self.limits,max_margin_fraction=.6); self.blocked()
    def test_final_tick_change_block(self):
        p=self.p(); base=self.api.symbol_info_tick; calls=[0]
        def moving(s):
            calls[0]+=1
            if calls[0]>1: self.api.tick.ask=2300.26
            return base(s)
        self.api.symbol_info_tick=moving
        with self.assertRaises(TradeError): self.submit(p)
        self.assertFalse(self.api.sent); self.assertEqual(self.j.rows()[0][1],'BLOCKED')
    def test_final_account_switch_block(self):
        p=self.p(); base=self.api.account_info; calls=[0]
        def changing():
            calls[0]+=1
            if calls[0]>=3: self.api.account.trade_mode=2
            return base()
        self.api.account_info=changing
        with self.assertRaises(TradeError): self.submit(p)
        self.assertFalse(self.api.sent)
    def test_snapshot_readonly(self):
        out=export_market(self.api,'XAUUSD',NOW); self.assertEqual(out['schema'],'legends.mt5.snapshot.v1'); self.assertTrue(out['fresh_at_capture']); self.assertEqual(len(out['bars']),4); self.assertEqual(len(out['bars']['M15']),96); self.assertEqual(self.api.account_reads,0); self.assertFalse(self.api.sent); self.assertTrue(all(x[2]==1 for x in self.api.rates_calls)); self.assertNotIn('server',out); self.assertNotIn('equity',out)
    def test_snapshot_stale_labeled(self): self.api.tick.time_msc-=60000; self.assertFalse(export_market(self.api,'XAUUSD',NOW)['fresh_at_capture'])
    def test_snapshot_missing_frame(self): self.api.missing_frames.add(self.api.TIMEFRAME_H4); out=export_market(self.api,'XAUUSD',NOW); self.assertEqual(out['bars']['H4'],[]); self.assertIn('H4',out['missing_or_short_frames'])
    def test_snapshot_bad_quote(self):
        self.api.tick.bid=0
        with self.assertRaises(TradeError): export_market(self.api,'XAUUSD',NOW)
