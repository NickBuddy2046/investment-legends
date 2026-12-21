"""One closed-bar snapshot for research, preview, and checks before submission."""
from datetime import datetime,timezone
from trade_core import require,TradeError,broker_num
from council_plan import summarize

PERIODS={'D1':86400,'H4':14400,'H1':3600,'M30':1800,'M15':900}
COUNT=21


def recent(last,now,step,offset=0):
    age=now.timestamp()-last
    if step-5<=age<=2*step+5:
        return True
    # Only bridge a weekend for the higher frames. Intraday checks stay strict.
    # Calendar weekdays must use the verified broker clock, durations stay UTC.
    then=datetime.fromtimestamp(last+offset,timezone.utc)
    today=datetime.fromtimestamp(now.timestamp()+offset,timezone.utc)
    return (step>=14400 and then.weekday() in (4,5)
            and today.weekday() in (6,0,1) and step-5<=age-172800<=2*step+5)


def describe(rows,frame,now,offset=0):
    step=PERIODS[frame]
    require(rows is not None and len(rows)==COUNT,frame+' 需要 21 根已收線')
    bars=[]
    for r in rows:
        ts=int(r['time'])
        o,h,l,c=(broker_num(float(r[k]),k) for k in ('open','high','low','close'))
        require(ts>0 and l<=min(o,c)<=max(o,c)<=h and (not bars or ts-bars[-1][0]>=step),
                frame+' K 線時間或價格異常')
        bars.append([ts,o,h,l,c])
    ts,o,h,l,c=bars[-1]
    require(recent(ts,now,step,offset),frame+' 已收線過期或尚未同步')
    def bounds(part):
        return min(b[3] for b in part),max(b[2] for b in part)
    old_lo,old_hi=bounds(bars[-20:-10])
    lo,hi=bounds(bars[-10:])
    trend='UP' if lo>old_lo and hi>old_hi else 'DOWN' if lo<old_lo and hi<old_hi else 'MIXED'
    support,resistance=bounds(bars[:-1])
    require(resistance>support,frame+' 無有效區間')
    _,po,ph,pl,pc=bars[-2]
    form=('BREAK_UP' if c>resistance else 'BREAK_DOWN' if c<support else
          'OUTSIDE' if h>ph and l<pl else 'INSIDE' if h<ph and l>pl else
          'BULL_ENGULF' if po>pc and c>o and o<=pc and c>=po else
          'BEAR_ENGULF' if po<pc and c<o and o>=pc and c<=po else 'NONE')
    return dict(trend=trend,support20=support,resistance20=resistance,
                close_position_pct=round(100*(c-support)/(resistance-support),2),
                pattern=form,open_time=datetime.fromtimestamp(ts,timezone.utc).strftime('%Y-%m-%d %H:%M'),
                last_close=c,ohlc=bars)


def read_frames(api,symbol,now,*,replay=False):
    from demo_feed import DemoFeed
    offset=api.offset if isinstance(api,DemoFeed) and not replay else 0
    frames={}
    for name in PERIODS:
        try:
            rows=api.copy_rates_from_pos(symbol,getattr(api,'TIMEFRAME_'+name),1,COUNT)
            frames[name]=describe(rows,name,now,offset)
        except TradeError:
            raise
        except (KeyError,TypeError,AttributeError,IndexError,ValueError,OverflowError,OSError) as e:
            raise TradeError(name+' K 線資料不完整') from e
    # The same M15 candles drive both evidence and the existing risk calculation.
    m15=summarize(rows,now)
    if replay:
        m15['bar_open_mt5']=m15.pop('bar_open_utc').rstrip('Z')
    def align(a,b):
        x,y=frames[a]['trend'],frames[b]['trend']
        return x if x==y else 'CONFLICT' if 'MIXED' not in (x,y) else 'MIXED'
    context=dict(long_D1_H4=align('D1','H4'),short_H1=frames['H1']['trend'],
                 entry_M30_M15=align('M30','M15'))
    context['aligned']=len(set(context.values()))==1 and context['short_H1'] in ('UP','DOWN')
    return dict(m15=m15,frames=frames,context=context,
                bar_clock='MT5' if replay else 'UTC',ohlc_columns=['time','open','high','low','close'])


TREND={'UP':'高低位上移','DOWN':'高低位下移','MIXED':'方向未明','CONFLICT':'方向相反'}
FORM={'BREAK_UP':'收穿前高','BREAK_DOWN':'跌穿前低','OUTSIDE':'外包線','INSIDE':'內包線',
      'BULL_ENGULF':'陽燭吞沒','BEAR_ENGULF':'陰燭吞沒','NONE':'無指定型態'}


def explain_frames(data):
    result=[]
    for name,f in data['frames'].items():
        result.append(f"{name} {f['open_time']} {TREND[f['trend']]}  前20根低高 {f['support20']:.10g} 至 {f['resistance20']:.10g}  收 {f['last_close']:.10g}  {FORM[f['pattern']]}")
    return '\n'.join(result)
