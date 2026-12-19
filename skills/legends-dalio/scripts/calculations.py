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


def real_rate(nominal_yield, expected_inflation):
    n, i = num(nominal_yield), num(expected_inflation)
    return {'approx_real_rate': n-i}


def risk_contributions(weights, covariance):
    w = series(weights, 'weights'); n=len(w)
    if n>64: raise ValueError('maximum 64 assets')
    if not isinstance(covariance,list) or len(covariance)!=n:
        raise ValueError('covariance shape must match weights')
    c = [series(row,'covariance row') for row in covariance]
    if any(len(row)!=n for row in c):
        raise ValueError('covariance must be square')
    scale=max(abs(v) for row in c for v in row)
    if scale == 0:
        raise ValueError('zero covariance matrix')
    tol=scale*1e-10
    if any(abs(c[i][j]-c[j][i])>tol for i in range(n) for j in range(n)):
        raise ValueError('covariance must be symmetric')
    c=[[(c[i][j]+c[j][i])/2 for j in range(n)] for i in range(n)]
    # LDL^T semidefinite check; no external library. Numerically near-singular inputs may be rejected.
    L=[[0.0]*n for _ in range(n)]; D=[0.0]*n
    for i in range(n):
        L[i][i]=1.0
        pivot=c[i][i]-math.fsum(L[i][k]**2*D[k] for k in range(i))
        if pivot < -tol:
            raise ValueError('covariance must be positive semidefinite')
        D[i]=pivot if pivot>tol else 0.0
        for j in range(i+1,n):
            rem=c[j][i]-math.fsum(L[j][k]*L[i][k]*D[k] for k in range(i))
            if D[i]==0:
                if abs(rem)>tol:
                    raise ValueError('invalid or ill-conditioned covariance')
            else:
                L[j][i]=rem/D[i]
    cw=[math.fsum(a*b for a,b in zip(row,w)) for row in c]
    variance=math.fsum(a*b for a,b in zip(w,cw))
    if variance <= 0:
        raise ValueError('portfolio variance must be positive')
    sigma=math.sqrt(variance)
    rc=[a*b/sigma for a,b in zip(w,cw)]
    return {'volatility':sigma,'risk_contributions':rc,'risk_shares':[x/sigma for x in rc]}


def linear_scenario(weights, asset_returns):
    w=series(weights,'weights'); r=series(asset_returns,'asset_returns')
    if len(w)!=len(r):
        raise ValueError('weights and returns must align')
    c=[a*b for a,b in zip(w,r)]
    return {'portfolio_return_before_costs':math.fsum(c),'asset_contributions':c}

def surprise(actual, consensus=None, previous=None, unit='percent_points'):
    a=num(actual,'actual')
    if unit not in ('percent_points','same_unit'):
        raise ValueError('unit must be percent_points or same_unit')
    return {'actual_minus_consensus':a-num(consensus,'consensus') if consensus is not None else None,
            'actual_minus_previous':a-num(previous,'previous') if previous is not None else None,
            'unit':unit,'market_direction_inferred':False}

OPS = {'real_rate': real_rate, 'risk_contributions': risk_contributions, 'linear_scenario': linear_scenario, 'surprise': surprise}

if __name__ == '__main__':
    main()
