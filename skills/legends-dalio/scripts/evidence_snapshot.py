"""Point-in-time filter for user-supplied records. No network, file access, AI, or market validation."""
import json
import math
import re
import sys
from datetime import datetime

LIMIT = 2_000_000
FIELDS = {'id','observed_at','available_at','source','unit','value','kind'}

def unique_pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('duplicate JSON key')
        out[k]=v
    return out

def invalid_constant(x):
    raise ValueError('non-finite JSON constant')

def timestamp(s):
    if not isinstance(s,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',s):
        raise ValueError('timestamp requires ISO 8601 date, seconds and timezone')
    return datetime.fromisoformat(s.replace('Z','+00:00'))

def bounded_text(x,n):
    return isinstance(x,str) and 0<len(x.strip())<=n and len(x)<=n

def snapshot(req):
    if not isinstance(req,dict) or set(req)!={'as_of','records'}: raise ValueError('expected as_of and records')
    cutoff=timestamp(req['as_of']); rows=req['records']
    if not isinstance(rows,list) or len(rows)>10000: raise ValueError('records must be list, up to 10000')
    seen=set(); eligible=[]
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or set(row)!=FIELDS: raise ValueError(f'row {i}: invalid fields')
        if not bounded_text(row['id'],80) or row['id'] in seen: raise ValueError(f'row {i}: invalid/duplicate id')
        seen.add(row['id'])
        if not bounded_text(row['source'],500) or not bounded_text(row['unit'],80): raise ValueError(f'row {i}: invalid source or unit')
        if row['kind'] not in ('user_data','hypothetical','public_unverified'): raise ValueError(f'row {i}: invalid kind')
        x=row['value']
        if not (bounded_text(x,2000) or (type(x) in (int,float) and math.isfinite(x))): raise ValueError(f'row {i}: invalid value')
        observed=timestamp(row['observed_at']); available=timestamp(row['available_at'])
        if observed>available: raise ValueError(f'row {i}: observation after availability')
        if available<=cutoff: eligible.append(row)
    return {'as_of':req['as_of'],'records':eligible,'scope':'user_supplied_time_filter_only','source_verified':False}

def main():
    try:
        raw=sys.stdin.read(LIMIT+1)
        if len(raw)>LIMIT: raise ValueError('input too large')
        r=snapshot(json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=invalid_constant))
        print(json.dumps({'ok':True,'result':r},ensure_ascii=False,allow_nan=False))
    except (ValueError,TypeError,ArithmeticError,KeyError,RecursionError) as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False)); sys.exit(2)

if __name__=='__main__': main()
