"""Local package checks and actual CLI executions; not LLM tests. Python standard library only."""
from pathlib import Path, PurePosixPath
import unittest, zipfile, re, sys, tempfile, json, math, ast, io, runpy, subprocess, hashlib
from unittest.mock import patch
from contextlib import redirect_stdout
from decimal import Decimal

ROOT=Path(__file__).resolve().parent.parent
ROLES={'legends-buffett':'Warren Buffett','legends-livermore':'Jesse Livermore','legends-dalio':'Ray Dalio','legends-simons':'Jim Simons'}

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths={s:ROOT/'skills'/s for s in ROLES}

    def call(self,s,op,args,valid=True):
        cli=self.paths[s]/'scripts/calculations.py'
        out=io.StringIO(); status=0
        with patch('sys.stdin',io.StringIO(json.dumps({'op':op,'args':args}))), redirect_stdout(out):
            try:
                runpy.run_path(str(cli),run_name='__main__')
            except SystemExit as exc:
                status=exc.code
        self.assertEqual(status,0 if valid else 2,out.getvalue())
        r=json.loads(out.getvalue())
        self.assertIs(r['ok'],valid)
        if valid:
            self.assertEqual(r['scope'],'arithmetic_only_not_market_data_or_trade_signal')
            return r['result']
        self.assertTrue(r['error'])
        return r

    def test_b_owner(self):
        self.assertEqual(self.call('legends-buffett','owner_earnings',dict(net_income=100,noncash_adjustment=20,maintenance_capex=30,incremental_wc=5))['owner_earnings'],85)
    def test_b_owner_release(self):
        self.assertEqual(self.call('legends-buffett','owner_earnings',dict(net_income=100,noncash_adjustment=20,maintenance_capex=30,incremental_wc=-5))['owner_earnings'],95)
    def test_b_bad_capex(self):
        self.call('legends-buffett','owner_earnings',dict(net_income=100,noncash_adjustment=20,maintenance_capex=-30,incremental_wc=5),False)
    def test_b_dcf(self):
        d=self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=10,basis='FCFE',market_price=8))
        self.assertAlmostEqual(d['per_share_value'],10); self.assertAlmostEqual(d['margin_of_safety'],.2)
    def test_b_fcff_bridge(self):
        d=self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=10,basis='FCFF',equity_adjustment=-30))
        self.assertAlmostEqual(d['per_share_value'],7)
    def test_b_fcff_missing_bridge(self):
        self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=10,basis='FCFF'),False)
    def test_b_no_double_debt(self):
        self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=10,basis='FCFE',equity_adjustment=-30),False)
    def test_b_invalid_growth(self):
        self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=.1,shares=10,basis='FCFE'),False)
    def test_b_negative_equity_margin(self):
        self.assertIsNone(self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=10,basis='FCFF',equity_adjustment=-200,market_price=8))['margin_of_safety'])
    def test_b_zero_shares(self):
        self.call('legends-buffett','dcf',dict(cashflows=[10],discount_rate=.1,terminal_growth=0,shares=0,basis='FCFE'),False)
    def test_b_nonfinite(self):
        self.call('legends-buffett','owner_earnings',dict(net_income=float('nan'),noncash_adjustment=20,maintenance_capex=30,incremental_wc=5),False)

    def breakout(self,first,second=None,side='long'):
        return self.call('legends-livermore','breakout',dict(lower=100,upper=110,side=side,first_close=first,confirmation_close=second))
    def test_l_false_breakout(self):
        d=self.breakout(111,108); self.assertEqual(d['state'],'invalidated'); self.assertFalse(d['opposite_side_confirmed'])
    def test_l_wait(self): self.assertEqual(self.breakout(111)['state'],'waiting_for_confirmation')
    def test_l_candidate(self): self.assertEqual(self.breakout(111,112)['state'],'research_candidate')
    def test_l_short(self): self.assertEqual(self.breakout(99,98,'short')['state'],'research_candidate')
    def test_l_boundary(self): self.assertEqual(self.breakout(110,112)['state'],'no_initial_breakout')
    def test_l_bad_box(self): self.call('legends-livermore','breakout',dict(lower=110,upper=100,side='long',first_close=111),False)
    def risk(self,valid=True,**kw):
        a=dict(risk_budget=100,remaining_risk=100,distance=3,tick_size=.01,tick_value=1,roundtrip_cost=20,lot_min=.01,lot_step=.01,lot_max=10)
        a.update(kw); return self.call('legends-livermore','risk_size',a,valid)
    def test_l_risk_round(self):
        d=self.risk(); self.assertEqual(Decimal(d['lots_ceiling']),Decimal('.31')); self.assertLessEqual(Decimal(d['estimated_loss']),100); self.assertFalse(d['margin_checked'])
    def test_l_risk_zero_remaining(self): self.assertEqual(Decimal(self.risk(remaining_risk=0)['lots_ceiling']),0)
    def test_l_min_lot(self): self.assertEqual(Decimal(self.risk(lot_min=.5)['lots_ceiling']),0)
    def test_l_max_lot(self): self.assertEqual(Decimal(self.risk(lot_max=.2)['lots_ceiling']),Decimal('.20'))
    def test_l_min_anchored_step(self): self.assertEqual(Decimal(self.risk(lot_min=.05,lot_step=.10)['lots_ceiling']),Decimal('.25'))
    def test_l_zero_distance(self): self.risk(False,distance=0)
    def test_l_negative_cost(self): self.risk(False,roundtrip_cost=-1)

    def test_d_real_rate(self): self.assertAlmostEqual(self.call('legends-dalio','real_rate',dict(nominal_yield=.04,expected_inflation=.025))['approx_real_rate'],.015)
    def rc(self,c,w=None,valid=True): return self.call('legends-dalio','risk_contributions',dict(weights=w if w is not None else [.5,.5],covariance=c),valid)
    def test_d_risk(self):
        d=self.rc([[.04,0],[0,.01]]); self.assertAlmostEqual(d['volatility'],math.sqrt(.0125)); self.assertAlmostEqual(d['risk_shares'][0],.8); self.assertAlmostEqual(sum(d['risk_contributions']),d['volatility'])
    def test_d_corr_one(self): self.assertAlmostEqual(self.rc([[.04,.02],[.02,.01]])['volatility'],.15)
    def test_d_negative_contribution(self):
        d=self.rc([[.04,.015],[.015,.01]],[1,-.5]); self.assertLess(d['risk_shares'][1],0); self.assertAlmostEqual(sum(d['risk_shares']),1)
    def test_d_zero_variance(self): self.rc([[.01,.01],[.01,.01]],[1,-1],False)
    def test_d_indefinite(self): self.rc([[.01,.03],[.03,.01]],valid=False)
    def test_d_asymmetry(self): self.rc([[.01,0],[.01,.01]],valid=False)
    def test_d_shape(self): self.rc([[.01]],valid=False)
    def test_d_scenario(self): self.assertAlmostEqual(self.call('legends-dalio','linear_scenario',dict(weights=[.6,.4],asset_returns=[-.2,.05]))['portfolio_return_before_costs'],-.1)
    def test_d_mismatch(self): self.call('legends-dalio','linear_scenario',dict(weights=[.6,.4],asset_returns=[-.2]),False)

    def test_s_trade_metrics(self):
        d=self.call('legends-simons','trade_metrics',dict(net_trades=[90,-60,40,-20])); self.assertEqual(d['net_profit'],50); self.assertEqual(d['expectancy'],12.5); self.assertEqual(d['profit_factor'],1.625)
    def test_s_no_loss(self):
        d=self.call('legends-simons','trade_metrics',dict(net_trades=[10,0])); self.assertIsNone(d['profit_factor']); self.assertEqual(d['pf_state'],'no_observed_losses'); self.assertEqual(d['win_rate'],.5)
    def test_s_all_zero(self): self.assertEqual(self.call('legends-simons','trade_metrics',dict(net_trades=[0,0]))['pf_state'],'all_zero')
    def test_s_empty(self): self.call('legends-simons','trade_metrics',dict(net_trades=[]),False)
    def test_s_drawdown_windows(self):
        d=self.call('legends-simons','drawdown',dict(values=[100,50,1000,850],basis='equity')); self.assertEqual(d['observed_max_dd'],150); self.assertEqual(d['observed_max_relative_dd'],.5); self.assertEqual(d['money_peak_trough_indices'],[2,3]); self.assertEqual(d['relative_peak_trough_indices'],[0,1])
    def test_s_balance(self):
        d=self.call('legends-simons','drawdown',dict(values=[1000,1090,1030,1070,1050],basis='balance')); self.assertEqual(d['basis'],'balance'); self.assertEqual(d['observed_max_dd'],60)
    def test_s_negative_equity(self): self.assertEqual(self.call('legends-simons','drawdown',dict(values=[100,-20],basis='equity'))['observed_max_relative_dd'],1.2)
    def test_s_initial_zero(self): self.call('legends-simons','drawdown',dict(values=[0,100],basis='equity'),False)
    def screen(self,valid=True,**kw):
        a=dict(net_profit=30000,max_equity_dd=15000,trade_count=3000,min_profit_dd=1.5,min_trades=2001,count_basis='closed_round_trips'); a.update(kw); return self.call('legends-simons','ea_screen',a,valid)
    def test_s_screen_pass_not_validation(self):
        d=self.screen(); self.assertEqual(d['profit_over_max_dd'],2); self.assertTrue(d['numeric_screen_pass']); self.assertFalse(d['strategy_validated'])
    def test_s_screen_count(self): self.assertFalse(self.screen(trade_count=2000)['numeric_screen_pass'])
    def test_s_screen_zero_dd(self):
        d=self.screen(max_equity_dd=0); self.assertIsNone(d['profit_over_max_dd']); self.assertFalse(d['numeric_screen_pass'])
    def test_s_screen_orders_not_trades(self): self.screen(False,count_basis='orders')
    def test_s_screen_negative_profit(self): self.assertFalse(self.screen(net_profit=-1000)['numeric_screen_pass'])
    def test_s_count_not_bool(self): self.screen(False,trade_count=True)
    def test_s_unknown_operation(self): self.call('legends-simons','run_trade',{},False)


    def raw(self,s,script,raw,valid=True):
        out=io.StringIO(); status=0
        with patch('sys.stdin',io.StringIO(raw)), redirect_stdout(out):
            try: runpy.run_path(str(self.paths[s]/'scripts'/script),run_name='__main__')
            except SystemExit as exc: status=exc.code
        self.assertEqual(status,0 if valid else 2,out.getvalue()[:1000]); r=json.loads(out.getvalue()); self.assertIs(r['ok'],valid); return r.get('result') if valid else r

    def evidence(self,s,req,valid=True): return self.raw(s,'evidence_snapshot.py',json.dumps(req,ensure_ascii=False),valid)
    def test_new_dcf_grid(self):
        d=self.call('legends-buffett','dcf_grid',dict(cashflows=[10],discount_rates=[.1,.2],terminal_growth_rates=[0,.1],shares=10,basis='FCFE',market_price=8))
        self.assertEqual(len(d['cells']),4); self.assertAlmostEqual(d['cells'][0]['per_share_value'],10); self.assertFalse(d['cells'][1]['valid']); self.assertAlmostEqual(d['cells'][2]['per_share_value'],5); self.assertFalse(d['assumptions_validated'])
    def test_dcf_grid_mixed_basis(self): self.call('legends-buffett','dcf_grid',dict(cashflows=[10],discount_rates=[.1],terminal_growth_rates=[0],shares=10,basis='FCFE',equity_adjustment=-20),False)
    def test_dcf_horizon_bound(self): self.call('legends-buffett','dcf',dict(cashflows=[1]*101,discount_rate=.1,terminal_growth=0,shares=10,basis='FCFE'),False)
    def test_new_range(self):
        args=dict(prior_bars=[dict(open=103,high=110,low=100,close=104),dict(open=104,high=109,low=102,close=107)],side='long',first_close=111,confirmation_close=108)
        d=self.call('legends-livermore','range_review',args); self.assertEqual((d['lower'],d['upper'],d['state']),(100,110,'invalidated')); self.assertFalse(d['bar_time_verified'])
        args['prior_bars'][0]['low']=108; self.call('legends-livermore','range_review',args,False)
    def test_exact_floor_below_step(self):
        d=self.risk(risk_budget=.29999999999999993,remaining_risk=1,distance=1,tick_size=1,tick_value=1,roundtrip_cost=0,lot_min=.1,lot_step=.1,lot_max=1)
        self.assertEqual(Decimal(d['lots_ceiling']),Decimal('.2'))
    def test_risk_exact_boundary(self):
        d=self.risk(risk_budget=.3,remaining_risk=.3,distance=1,tick_size=1,tick_value=1,roundtrip_cost=0,lot_min=.1,lot_step=.1,lot_max=1)
        self.assertEqual(Decimal(d['lots_ceiling']),Decimal('.3'))
    def test_new_surprise(self):
        d=self.call('legends-dalio','surprise',dict(actual=3.2,consensus=3.5,previous=3)); self.assertAlmostEqual(d['actual_minus_consensus'],-.3); self.assertAlmostEqual(d['actual_minus_previous'],.2); self.assertFalse(d['market_direction_inferred'])
    def test_surprise_unknown(self): self.assertIsNone(self.call('legends-dalio','surprise',dict(actual=3.2))['actual_minus_consensus'])
    def test_new_cost(self):
        d=self.call('legends-simons','cost_stress',dict(net_trades=[90,-60,40,-20],additional_cost_per_trade=10)); self.assertEqual(d['baseline']['net_profit'],50); self.assertEqual(d['stressed']['net_profit'],10); self.assertEqual(d['additional_cost_total'],40); self.assertFalse(d['equity_dd_computed']); self.assertFalse(d['strategy_validated'])
    def test_cost_negative(self): self.call('legends-simons','cost_stress',dict(net_trades=[1],additional_cost_per_trade=-1),False)
    def sample_evidence(self): return {'as_of':'2025-01-02T09:00:00+08:00','records':[{'id':'a','observed_at':'2025-01-01T16:00:00+08:00','available_at':'2025-01-02T01:00:00Z','source':'hypothetical','unit':'USD','value':1,'kind':'hypothetical'}]}
    def test_same_instant_timezones(self): self.assertEqual(len(self.evidence('legends-buffett',self.sample_evidence())['records']),1)
    def test_invalid_offset_minutes(self):
        d=self.sample_evidence(); d['as_of']='2025-01-02T09:00:00+01:99'; self.evidence('legends-buffett',d,False)
    def test_time_without_zone(self):
        d=self.sample_evidence(); d['as_of']='2025-01-02T09:00:00'; self.evidence('legends-buffett',d,False)
    def test_observed_after_available(self):
        d=self.sample_evidence(); d['records'][0]['observed_at']='2025-01-02T02:00:00Z'; self.evidence('legends-buffett',d,False)
    def test_duplicate_record_id(self):
        d=self.sample_evidence(); d['records']*=2; self.evidence('legends-buffett',d,False)
    def test_missing_available_at(self):
        d=self.sample_evidence(); del d['records'][0]['available_at']; self.evidence('legends-buffett',d,False)
    def test_wrong_evidence_kind(self):
        d=self.sample_evidence(); d['records'][0]['kind']='verified'; self.evidence('legends-buffett',d,False)
    def test_future_not_emitted(self):
        d=self.sample_evidence(); d['records'][0]['available_at']='2025-01-02T01:00:01Z'; self.assertEqual(self.evidence('legends-buffett',d)['records'],[])


# Test the exact shipped role examples, replay filter and self-contained MD parity.
def make_check(slug,kind):
    def test(self):
        d=self.paths[slug]; text=(d/'SKILL.md').read_text(encoding='utf-8'); body=text.split('---',2)[2].strip()
        if kind=='parity':
            portable=(ROOT/'portable'/f'{slug}.md').read_text(encoding='utf-8')
            self.assertIn(body,portable)
            for f in ('research.md','playbook.md','evidence.md'): self.assertIn((d/'references'/f).read_text(encoding='utf-8').strip(),portable)
        elif kind=='examples':
            self.assertTrue(self.raw(slug,'calculations.py',(d/'assets/calculation-example.json').read_text()))
        elif kind=='replay':
            a=json.loads((ROOT/'practice'/slug/'A-input.json').read_text()); b=json.loads((ROOT/'practice'/slug/'B-input.json').read_text())
            self.assertEqual(self.evidence(slug,b)['records'],b['records']); b['as_of']=a['as_of']; self.assertEqual(self.evidence(slug,b)['records'],a['records'])
        elif kind=='bad_json':
            self.raw(slug,'calculations.py','{"op":"x","op":"y","args":{}}',False); self.raw(slug,'evidence_snapshot.py','{"as_of":"x","records":[],"records":[]}',False)
    return test
for slug in ROLES:
    for kind in ('parity','examples','replay','bad_json'):
        setattr(Tests,'test_'+slug.replace('-','_')+'_'+kind,make_check(slug,kind))
