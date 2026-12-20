"""Local calculations for an AI-selected draft. No order submission."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from datetime import datetime, timezone
import math, re
from trade_core import TradeError, require, number, tick_data, utc_now, stamp, broker_num, valid_symbol


def btc_symbols(api):
    # Discovery only. Never trade, select or substitute a different instrument.
    items = api.symbols_get()
    if items is None:
        return []
    pattern = r'^(?:BTC(?:USD|EUR|JPY|GBP|USDT)?|XBT(?:USD)?|BITCOIN)(?:[._+#-]\w+|[mr])?$'
    return sorted({x.name for x in items if valid_symbol(getattr(x,'name',None))
                   and re.fullmatch(pattern, x.name, re.I)
                   and 'CASH' not in x.name.upper()}, key=str.casefold)


def diagnostics(api, symbol):
    now = utc_now()
    info = api.symbol_info(symbol)
    out = dict(symbol=symbol, visible=bool(info and info.visible), local_utc=stamp(now),
               fresh=False, tick_at=None, age_seconds=None)
    if info is None:
        return dict(out, problem='Exact broker symbol missing')
    out.update(trade_mode=int(info.trade_mode), minimum=float(info.volume_min),
               step=float(info.volume_step), tick_size=float(info.trade_tick_size))
    if not info.visible:
        return dict(out, problem='Add to Market Watch first')
    tick = api.symbol_info_tick(symbol)
    if tick is not None:
        try:
            ms = getattr(tick, 'time_msc', 0)
            dt = datetime.fromtimestamp(ms/1000 if ms else tick.time, timezone.utc)
            out.update(tick_at=stamp(dt), age_seconds=round((now-dt).total_seconds(),1))
        except (AttributeError, TypeError, ValueError, OSError, OverflowError):
            pass
    try:
        bid,ask,_ = tick_data(tick,now)
        out.update(fresh=True, bid=bid, ask=ask, spread=round(ask-bid,10))
    except TradeError as e:
        out['problem'] = str(e)
    return out


def structure(api, symbol, now):
    bars = api.copy_rates_from_pos(symbol,api.TIMEFRAME_M15,1,21)
    return summarize(bars,now)


def summarize(bars,now):
    require(bars is not None and len(bars)==21, 'Need 21 completed M15 bars in MT5')
    rows = []
    for bar in bars:
        ts = int(bar['time'])
        h,l,c = (broker_num(float(bar[k]),k) for k in ('high','low','close'))
        require(l<=c<=h and (not rows or ts>=rows[-1][0]+900), 'Invalid M15 history')
        rows.append((ts,h,l,c))
    age = now.timestamp()-rows[-1][0]
    require(895<=age<=1805,'M15 history stale or clock mismatch; wait for current bars')
    tr = [max(h-l,abs(h-prev[3]),abs(l-prev[3])) for prev,(_,h,l,_) in zip(rows,rows[1:])]
    atr = sum(tr[-14:])/14
    require(math.isfinite(atr) and atr>0,'Invalid M15 volatility')
    return dict(bar_open_utc=stamp(datetime.fromtimestamp(rows[-1][0],timezone.utc)),
                atr14=atr, low10=min(x[2] for x in rows[-10:]), high10=max(x[1] for x in rows[-10:]),
                low20=min(x[2] for x in rows[-20:]), high20=max(x[1] for x in rows[-20:]),
                first_close=rows[0][3], last_close=rows[-1][3], closes=[x[3] for x in rows[-14:]])


def check_plan(rule, enabled):
    require(type(rule) is dict and set(rule)<={'volume','sl','tp','rr','method','atr','risk_share'},'Invalid calculation fields')
    require(('sl' in rule) != ('method' in rule), 'Choose an exact SL or a council stop method')
    require(('tp' in rule) != ('rr' in rule), 'Choose a TP price or R multiple')
    if 'method' in rule:
        require(rule['method'] in ('atr','swing'), 'Choose atr or swing')
    require(('atr' in rule)==(rule.get('method')=='atr'), 'ATR method needs a multiple')
    require('risk_share' not in rule or 'volume' not in rule, 'Risk share requires calculated size')
    if 'volume' not in rule or 'sl' not in rule:
        require(enabled,'Enable council calculation at local pairing first')
    for k,v in rule.items():
        if k!='method':
            number(v,k)
    require(rule.get('risk_share',1)<=1,'Risk share cannot exceed local cap')
    require(rule.get('rr',1)<=100 and rule.get('atr',1)<=20,'Multiple outside calculation range')


def dec(value):
    return Decimal(str(value))


def snap(value, size, up):
    return float((value/size).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR)*size)


def lots(api, limits, info, buy, entry, stop, share):
    ai = api.account_info()
    require(ai is not None,'MT5 account unavailable')
    budget = broker_num(ai.equity,'equity')*limits.risk_pct/100*share
    available = broker_num(ai.margin_free,'free margin')*limits.max_margin_fraction
    start = dec(broker_num(info.volume_min,'minimum volume'))
    step = dec(broker_num(info.volume_step,'lot step'))
    cap = min(limits.max_volume,broker_num(info.volume_max,'maximum volume'))
    vlim = broker_num(info.volume_limit,'volume limit',False)
    if vlim:
        cap=min(cap,vlim)
    require(start<=dec(cap),'Minimum lot exceeds local or broker cap')
    end = int((dec(cap)-start)//step)
    require(end<=10**10,'Unsupported lot precision')
    kind = api.ORDER_TYPE_BUY if buy else api.ORDER_TYPE_SELL
    adverse = entry+(1 if buy else -1)*(limits.max_drift_price+limits.deviation_points*info.point)
    require(adverse>0,'Invalid adverse price')
    # Size down in broker lot steps, never round up to an unaffordable minimum.
    lo,hi = 0,end
    best = None
    while lo<=hi:
        mid = (lo+hi)//2
        v = float(start+step*mid)
        pl = api.order_calc_profit(kind,limits.symbol,v,adverse,stop)
        require(type(pl) in (int,float) and math.isfinite(pl) and pl<0,'No reliable stop-loss estimate')
        margin = broker_num(api.order_calc_margin(kind,limits.symbol,v,adverse),'estimated margin')
        if -pl+limits.cost_buffer<=budget and margin<=available:
            best=v
            lo=mid+1
        else:
            hi=mid-1
    require(best is not None,'Minimum lot exceeds risk or margin budget; no order')
    return best


def calculate(api, limits, side, rule, enabled):
    check_plan(rule,enabled)
    require(side in ('BUY','SELL'),'Explicit BUY or SELL required')
    symbol = limits.symbol
    info = api.symbol_info(symbol)
    require(info and info.visible,'Check the paired symbol in Market Watch')
    size = dec(broker_num(info.trade_tick_size,'tick size'))
    bars = structure(api,symbol,utc_now()) if 'method' in rule else None
    bid,ask,_ = tick_data(api.symbol_info_tick(symbol),utc_now())
    require(ask-bid<=limits.max_spread_price+1e-10,
            f'Spread {ask-bid:.8g} exceeds local cap {limits.max_spread_price:g} (price units)')
    buy = side=='BUY'
    entry = ask if buy else bid
    sign = 1 if buy else -1
    if 'sl' in rule:
        sl = rule['sl']
    elif rule['method']=='swing':
        level = bars['low10' if buy else 'high10']
        sl = snap(dec(level)-sign*size,size,not buy)
    else:
        sl = snap(dec(entry)-sign*dec(bars['atr14'])*dec(rule['atr']),size,not buy)
    require(0<sl<bid if buy else sl>ask,'Stop on wrong side of current Bid/Ask')
    tp = rule.get('tp')
    if tp is None:
        tp = snap(dec(entry)+(dec(entry)-dec(sl))*dec(rule['rr']),size,buy)
    require(tp>ask if buy else 0<tp<bid,'Invalid TP for current price, stop and multiple')
    v = rule.get('volume')
    if v is None:
        v = lots(api,limits,info,buy,entry,sl,rule.get('risk_share',1))
    require(v<=limits.max_volume, f'Requested {v:g} lots exceeds local maximum {limits.max_volume:g}; no change made')
    return dict(reference_price=entry,sl=sl,tp=tp,volume=v)

