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


def trade_metrics(net_trades):
    t=series(net_trades,'net_trades')
    wins=[x for x in t if x>0]; losses=[x for x in t if x<0]
    gross_win=math.fsum(wins); gross_loss=-math.fsum(losses); net=math.fsum(t)
    return {'count':len(t),'net_profit':net,'expectancy':net/len(t),'win_rate':len(wins)/len(t),'gross_positive':gross_win,'gross_negative_abs':gross_loss,'profit_factor':gross_win/gross_loss if gross_loss else None,'pf_state':'finite' if gross_loss else ('no_observed_losses' if gross_win else 'all_zero')}


def drawdown(values, basis):
    x=series(values,'values')
    if x[0]<=0 or basis not in ('equity','balance'):
        raise ValueError('positive initial value and equity/balance basis required')
    peak=x[0]; peak_index=0; amount=rel=0.0; money_window=relative_window=[0,0]
    for i,v in enumerate(x):
        if v>peak:
            peak=v; peak_index=i
        dd=peak-v; ratio=dd/peak
        if dd>amount:
            amount=dd; money_window=[peak_index,i]
        if ratio>rel:
            rel=ratio; relative_window=[peak_index,i]
    return {'basis':basis,'observed_max_dd':amount,'observed_max_relative_dd':rel,'money_peak_trough_indices':money_window,'relative_peak_trough_indices':relative_window,'cashflows_adjusted':False}


def ea_screen(net_profit, max_equity_dd, trade_count, min_profit_dd, min_trades, count_basis):
    p=num(net_profit); d=nonnegative(max_equity_dd,'max_equity_dd'); r=positive(min_profit_dd,'min_profit_dd')
    if count_basis!='closed_round_trips' or type(trade_count) is not int or trade_count<0 or type(min_trades) is not int or min_trades<=0:
        raise ValueError('requires nonnegative integer trade_count, positive integer min_trades and closed_round_trips basis')
    ratio=p/d if d else None
    return {'profit_over_max_dd':ratio,'profit_dd_pass':ratio>=r if ratio is not None else None,'trade_count_pass':trade_count>=min_trades,'numeric_screen_pass':ratio is not None and ratio>=r and trade_count>=min_trades,'strategy_validated':False}

def cost_stress(net_trades, additional_cost_per_trade):
    t=series(net_trades,'net_trades'); cost=nonnegative(additional_cost_per_trade,'additional_cost_per_trade')
    base=trade_metrics(t); stressed=trade_metrics([x-cost for x in t])
    return {'baseline':base,'stressed':stressed,'additional_cost_total':cost*len(t),'equity_dd_computed':False,'strategy_validated':False}

OPS = {'trade_metrics': trade_metrics, 'drawdown': drawdown, 'ea_screen': ea_screen, 'cost_stress': cost_stress}

if __name__ == '__main__':
    main()
