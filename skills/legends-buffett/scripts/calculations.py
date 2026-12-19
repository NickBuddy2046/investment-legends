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


def owner_earnings(net_income, noncash_adjustment, maintenance_capex, incremental_wc):
    return {'owner_earnings': num(net_income) + num(noncash_adjustment) - nonnegative(maintenance_capex) - num(incremental_wc)}


def dcf(cashflows, discount_rate, terminal_growth, shares, basis, market_price=None, equity_adjustment=None):
    cf = series(cashflows, 'cashflows')
    if len(cf)>100: raise ValueError('maximum 100 annual cashflows')
    r = positive(discount_rate, 'discount_rate')
    g = num(terminal_growth, 'terminal_growth')
    n = positive(shares, 'shares')
    if not -1 < g < r or cf[-1] <= 0:
        raise ValueError('requires -1 < terminal_growth < discount_rate and positive terminal base cashflow')
    if basis == 'FCFF':
        adjustment = num(equity_adjustment, 'equity_adjustment (cash and other assets less debt and other claims)')
    elif basis == 'FCFE':
        if equity_adjustment is not None:
            raise ValueError('FCFE: no second equity adjustment allowed')
        adjustment = 0.0
    else:
        raise ValueError('basis must be FCFF or FCFE')
    pv_cf = math.fsum(v/(1+r)**i for i,v in enumerate(cf,1))
    pv_tv = cf[-1]*(1+g)/(r-g)/(1+r)**len(cf)
    equity = pv_cf + pv_tv + adjustment
    value = equity/n
    price = positive(market_price, 'market_price') if market_price is not None else None
    return {'pv_explicit': pv_cf, 'pv_terminal': pv_tv, 'equity_value': equity, 'per_share_value': value, 'margin_of_safety': (value-price)/value if value>0 and price is not None else None, 'basis': basis}

def dcf_grid(cashflows, discount_rates, terminal_growth_rates, shares, basis, market_price=None, equity_adjustment=None):
    rates = series(discount_rates, 'discount_rates'); growths = series(terminal_growth_rates, 'terminal_growth_rates')
    if len(rates)>10 or len(growths)>10:
        raise ValueError('at most 10 rates and 10 growth assumptions')
    # Validate shared inputs; rate-specific infeasible cells are omitted explicitly.
    cf=series(cashflows,'cashflows'); positive(shares,'shares')
    if len(cf)>100 or cf[-1]<=0 or basis not in ('FCFF','FCFE'):
        raise ValueError('invalid DCF shared assumptions')
    if market_price is not None: positive(market_price,'market_price')
    if basis=='FCFF': num(equity_adjustment,'equity_adjustment')
    elif equity_adjustment is not None: raise ValueError('FCFE: no equity adjustment')
    cells=[]
    for r in rates:
        positive(r,'discount_rate')
        for g in growths:
            if not -1<g<r:
                cells.append({'discount_rate':r,'terminal_growth':g,'valid':False,'reason':'requires -1 < g < r'})
                continue
            z=dcf(cf,r,g,shares,basis,market_price,equity_adjustment)
            denom=z['pv_explicit']+z['pv_terminal']
            cells.append({'discount_rate':r,'terminal_growth':g,'valid':True,'per_share_value':z['per_share_value'],'margin_of_safety':z['margin_of_safety'],'terminal_fraction':z['pv_terminal']/denom if denom>0 else None})
    return {'cells':cells,'assumptions_validated':False}

OPS = {'owner_earnings': owner_earnings, 'dcf': dcf, 'dcf_grid': dcf_grid}

if __name__ == '__main__':
    main()
