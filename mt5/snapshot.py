#!/usr/bin/env python3
"""Read-only (market prices/bars) MT5 data export. No account fields or trading calls."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from trade_core import TradeError, require, valid_symbol, stamp, utc_now

FRAMES={'M15':96,'H1':120,'H4':120,'D1':120}

def export_market(api,symbol,now=None):
    now=now or utc_now()
    require(valid_symbol(symbol),'Exact broker symbol required')
    ti=api.terminal_info(); require(ti is not None and getattr(ti,'connected',False),'MT5 not connected')
    info=api.symbol_info(symbol)
    require(info is not None and getattr(info,'visible',False),'Add exact symbol to MT5 Market Watch first')
    tick=api.symbol_info_tick(symbol); require(tick is not None,'No tick data available')
    try:
        bid,ask=float(tick.bid),float(tick.ask)
        require(math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask,'Invalid Bid/Ask')
        ts=datetime.fromtimestamp(tick.time_msc/1000 if getattr(tick,'time_msc',0) else tick.time,timezone.utc)
        point,size=float(info.point),float(info.trade_tick_size)
        require(math.isfinite(point) and math.isfinite(size) and point>0 and size>0,'Invalid symbol price units')
    except (ValueError,TypeError,OSError,OverflowError,AttributeError) as e: raise TradeError('Invalid quote/symbol data') from e
    age=(now-ts).total_seconds()
    require(age>=-5,'Broker tick time is in the future; verify clock')
    frames={}; missing=[]
    for frame,count in FRAMES.items():
        rates=api.copy_rates_from_pos(symbol,getattr(api,'TIMEFRAME_'+frame),1,count)
        if rates is None or len(rates)==0:
            frames[frame]=[]; missing.append(frame); continue
        rows=[]
        for row in rates:
            try:
                start=datetime.fromtimestamp(int(row['time']),timezone.utc)
                vals={k:float(row[k]) for k in ('open','high','low','close')}
                if not all(math.isfinite(v) and v>0 for v in vals.values()) or not (vals['low']<=min(vals['open'],vals['close'])<=max(vals['open'],vals['close'])<=vals['high']) or start>now:
                    raise ValueError('bad OHLC')
                rows.append({'time':stamp(start),**vals,'tick_volume':int(row['tick_volume']),'spread_points':int(row['spread'])})
            except (ValueError,TypeError,KeyError,OverflowError,OSError) as e: raise TradeError('Invalid OHLC data: '+frame) from e
        rows.sort(key=lambda r:r['time'])
        require(len({r['time'] for r in rows})==len(rows),'Duplicate bar timestamps: '+frame)
        frames[frame]=rows
        if len(rows)<count: missing.append(frame+': incomplete history')
    return {'schema':'legends.mt5.snapshot.v1','source':'local MT5 terminal; broker quote, no independent verification',
            'symbol':symbol,'captured_at':stamp(now),'tick_at':stamp(ts),'tick_age_seconds':round(age,3),
            'fresh_at_capture':0<=age<=15,'bid':bid,'ask':ask,'point':point,'tick_size':size,
            'bars':frames,'missing_or_short_frames':missing,
            'notice':'Current bar excluded via start_pos=1; UTC bar-open time; quote may be stale. Not a fill or a trading instruction.'}

def main():
    p=argparse.ArgumentParser(description='Read-only MT5 market snapshot (no account details)')
    p.add_argument('--symbol',required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--terminal',type=Path,help='Exact Windows terminal64.exe path (recommended)')
    a=p.parse_args()
    api=None
    try:
        import MetaTrader5 as api
        ok=api.initialize(str(a.terminal)) if a.terminal else api.initialize()
        require(ok,'MT5 initialize failed; open correct terminal and log in locally')
        data=export_market(api,a.symbol)
        # Never overwrite an existing export without user intervention.
        with a.out.open('x',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        print('Snapshot saved:',a.out,'; no trade sent.')
        return 0
    except (TradeError,OSError,ImportError,AttributeError) as e:
        print('ERROR:',e,file=sys.stderr); return 1
    finally:
        if api is not None: api.shutdown()
if __name__=='__main__': sys.exit(main())
