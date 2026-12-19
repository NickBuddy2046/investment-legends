"""Local, deterministic, educational calculations. No network or trade execution."""
import json
import math
import sys


def num(x, name='value'):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f'{name}: finite number required')
    return float(x)


def positive(x, name='value'):
    x = num(x, name)
    if x <= 0:
        raise ValueError(f'{name}: must be positive')
    return x


def nonnegative(x, name='value'):
    x = num(x, name)
    if x < 0:
        raise ValueError(f'{name}: must be nonnegative')
    return x


def series(xs, name='series'):
    if not isinstance(xs, list) or not 1<=len(xs)<=50000:
        raise ValueError(f'{name}: requires 1 to 50000 numbers')
    return [num(x, name) for x in xs]


def unique_pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('duplicate JSON key')
        out[k]=v
    return out


def invalid_constant(x):
    raise ValueError('non-finite JSON constant')


def main():
    try:
        raw=sys.stdin.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError('input too large')
        req=json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=invalid_constant)
        if not isinstance(req, dict) or set(req) != {'op', 'args'} or not isinstance(req['args'], dict):
            raise ValueError('expected JSON object with op and args')
        if not isinstance(req['op'], str) or req['op'] not in OPS:
            raise ValueError('unknown operation; supported: ' + ', '.join(OPS))
        result = OPS[req['op']](**req['args'])
        print(json.dumps({'ok': True, 'result': result, 'scope': 'arithmetic_only_not_market_data_or_trade_signal'}, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, KeyError, RecursionError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False))
        sys.exit(2)

from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction


def breakout(lower, upper, side, first_close, confirmation_close=None):
    low, high = num(lower), num(upper)
    if low >= high or side not in ('long', 'short'):
        raise ValueError('lower < upper and side long/short required')
    a = num(first_close)
    b = num(confirmation_close) if confirmation_close is not None else None
    beyond = (lambda x:x>high) if side=='long' else (lambda x:x<low)
    if not beyond(a):
        state = 'no_initial_breakout'
    elif b is None:
        state = 'waiting_for_confirmation'
    elif beyond(b):
        state = 'research_candidate'
    else:
        state = 'invalidated'
    return {'state': state, 'side': side, 'opposite_side_confirmed': False}


def risk_size(risk_budget, remaining_risk, distance, tick_size, tick_value, roundtrip_cost, lot_min, lot_step, lot_max):
    def frac(x,name,zero=False):
        nonnegative(x,name) if zero else positive(x,name)
        return Fraction(str(x))
    b = min(frac(risk_budget,'risk_budget',True), frac(remaining_risk,'remaining_risk',True))
    d=frac(distance,'distance'); t=frac(tick_size,'tick_size'); v=frac(tick_value,'tick_value')
    c=frac(roundtrip_cost,'roundtrip_cost',True)
    lo=frac(lot_min,'lot_min'); step=frac(lot_step,'lot_step'); hi=frac(lot_max,'lot_max')
    if hi<lo: raise ValueError('lot_max must be >= lot_min')
    loss=d/t*v+c; cap=min(hi,b/loss)
    lots=Fraction(0) if cap<lo else lo+((cap-lo)//step)*step
    def up(x):
        # Loss is rounded upward for presentation only, never used for the sizing floor.
        with localcontext() as ctx:
            ctx.prec=32; ctx.rounding=ROUND_CEILING
            return str(Decimal(x.numerator)/Decimal(x.denominator))
    def exact_decimal(x):
        with localcontext() as ctx:
            ctx.prec=len(str(abs(x.numerator)))+len(str(x.denominator))+10
            return str(Decimal(x.numerator)/Decimal(x.denominator))
    return {'lots_ceiling':exact_decimal(lots),'estimated_loss':up(lots*loss),'budget_used_as_ceiling':exact_decimal(b),'estimated_loss_per_lot':up(loss),'margin_checked':False,'gap_risk_included':False,'scope':'hypothetical_educational_only'}

def range_review(prior_bars, side, first_close, confirmation_close=None):
    if not isinstance(prior_bars,list) or not 2<=len(prior_bars)<=500:
        raise ValueError('requires 2 to 500 prior completed OHLC bars')
    lows=[]; highs=[]
    for bar in prior_bars:
        if not isinstance(bar,dict) or set(bar)!={'open','high','low','close'}:
            raise ValueError('each prior bar requires open,high,low,close')
        o,h,l,c=[num(bar[k],k) for k in ('open','high','low','close')]
        if not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError('invalid OHLC ordering')
        lows.append(l); highs.append(h)
    lo,hi=min(lows),max(highs)
    z=breakout(lo,hi,side,first_close,confirmation_close)
    return {'lower':lo,'upper':hi,'prior_bar_count':len(lows),**z,'bar_time_verified':False}

OPS = {'breakout': breakout, 'risk_size': risk_size, 'range_review': range_review}

if __name__ == '__main__':
    main()
