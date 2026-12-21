"""Allow-listed market data only. Copy locally, never post automatically."""
from demo_feed import adapt
from trade_core import connected_account, require, stamp, utc_now, tick_data
from timeframes import read_frames,explain_frames
from quick_trade import discover, contract


def market_brief(api,binding,asset,info,limits):
    selected=discover(api,binding,asset).get(info.name)
    require(selected and contract(selected)==contract(info),'合約規格有變')
    require(selected.visible,'請在 MT5 市場報價顯示此合約')
    feed=adapt(api,binding,selected)
    data=read_frames(feed,info.name,utc_now())
    bars=data['m15']
    bid,ask,ts=tick_data(feed.symbol_info_tick(info.name),utc_now())
    require(ask-bid<=limits.max_spread_price+1e-10,'點差超限')
    connected_account(api,binding=binding)
    closes='、'.join(f'{v:.12g}' for v in bars['closes'])
    return (f'請四位分別研究以下 MT5 行情快照，只做研究。列出依據、風險、分歧及失效條件。'
            '資料不足可觀望。不要用舊報價建立工單或宣稱已成交。\n'
            f'{info.name}  ·  {stamp(ts)}  ·  Bid {bid:.12g}  Ask {ask:.12g}  點差 {ask-bid:.10g}\n'
            f'每手合約 {info.trade_contract_size:g}  最小手數 {info.volume_min:g}  最小跳動 {info.trade_tick_size:g}\n'
            f'M15 已收線開盤時間 {bars["bar_open_utc"]}  ATR14 {bars["atr14"]:.9g}  '
            f'近十根範圍 {bars["low10"]:.12g} 至 {bars["high10"]:.12g}\n最近十四根收市價（由舊至新） {closes}\n請比較 D1/H4 長勢、H1 位置、M30/M15 入市型態。各週期時間為 UTC。\n'+explain_frames(data))
