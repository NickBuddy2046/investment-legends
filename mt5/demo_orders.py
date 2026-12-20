"""Broker Demo orders through the normal local review and durable journal only."""
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from classroom import Classroom, PracticeAPI
from trade_core import require, connected_account, make_ticket, preview
from demo_feed import adapt, matches_profile
from quick_trade import contract, discover
from council_plan import calculate


class DemoAPI(PracticeAPI):
    classroom_only=False

    def account_info(self):
        a=super().account_info()
        ti=self._api.terminal_info()
        require(ti and ti.connected,'MT5 disconnected')
        key=(a.login,a.server,a.currency,ti.path,ti.data_path)
        if not hasattr(self,'_pinned'):
            self._pinned=key
        require(key==self._pinned,'Bound account or terminal changed')
        return a

    def order_send(self,request):
        connected_account(self)
        require(request.get('action')==self.TRADE_ACTION_DEAL and request.get('sl',0)>0
                and request.get('tp',0)>0,'Missing protection')
        return self._api.order_send(request)


class DemoDesk(Classroom):
    classroom=False
    demo_orders=True
    api_class=DemoAPI


def probe(desk,b,info,asset):
    """Check both directions via a read-only adapter. No approval or pending ticket."""
    require(b.mode=='DEMO' and Path(b.path).resolve()==Path(desk.conn_path).resolve().parent,'Wrong terminal')
    connected_account(desk.api,binding=b)
    desk.journal.check_clear()
    raw=PracticeAPI(desk.api)
    selected=discover(raw,b,asset).get(info.name)
    require(selected and contract(selected)==contract(info),'合約規格有變')
    require(info.visible,'請在 MT5 市場報價顯示此合約')
    limits=replace(desk.get_limits(),symbol=info.name).check()
    api=adapt(raw,b,info)
    lines=['Demo  /  '+info.name+'   ·   雙向券商預檢   ·   沒有送單']
    if matches_profile(b,info):
        lines.append(f'已核實 1 手 = 1 BTC  ·  時差 {api.offset} 秒  ·  M15 已同步')
    for side in ('BUY','SELL'):
        values=calculate(api,limits,side,dict(method='swing',rr=2,risk_share=.5),True)
        item=make_ticket(info.name,side,**values)
        v=preview(api,item,limits,binding=b)
        require(v.risk_estimate<=v.risk_budget*.5,'risk share exceeds budget')
        connected_account(desk.api,binding=b)
        lines.append(f"{side}   {item['volume']:g} 手   ·   SL {item['sl']:.12g}   TP {item['tp']:.12g}   ·   order_check 0")
    return '\n'.join(lines+['只測試當刻條件，尚未啟用。成交需以 MT5 回報為準。','本人按「啟用此合約」後才可另建預覽及確認。'])


if __name__=='__main__':
    import MetaTrader5
    root=tk.Tk()
    DemoDesk(root,MetaTrader5)
    root.mainloop()
