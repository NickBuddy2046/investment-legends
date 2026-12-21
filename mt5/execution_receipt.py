"""An in-memory response for one automatic prepare call, never an execution endpoint."""
import math
import threading
import time
from trade_core import classify_done

WAIT_SECONDS=8
CHECK='成交結果待核實，請查 MT5 交易及歷史，切勿重送。'


def pending():
    return dict(status='VERIFY_MT5',message=CHECK)


def stopped(reason):
    # Never put raw exceptions or account values into the chat.
    from guidance import CODES
    label='（'+reason+' · '+CODES[reason][0]+'）' if reason in CODES else ''
    return dict(status='CANCELLED',message='本輪未送單'+label+'。已停止，切勿重送舊指令。')


def public_result(result,ticket):
    # Build from explicitly permitted fields. Never send the raw broker dictionary.
    state=result.get('state')
    broker=result.get('broker_result')
    if not isinstance(broker,dict):
        return pending()
    code=broker.get('retcode')
    if type(code) is not int:
        return pending()
    messages={'DONE':'已成交','PARTIAL':'部分成交，請核對實際持倉',
              'PLACED':'券商已受理，成交待核實','REJECTED':'券商拒絕本次請求'}
    out={}
    if state in ('DONE','PARTIAL'):
        if code not in (10009,10010) or classify_done(broker,ticket['volume'])!=state:
            return pending()
        if state=='DONE' and code!=10009:
            return pending()
        out.update(fill_price=broker['price'],filled_volume=broker['volume'])
    elif state=='PLACED':
        if code!=10008: return pending()
    elif state=='REJECTED':
        if code not in {10004,10006,10013,10014,10015,10016,10017,10018,10019,10021,10022,10030}:
            return pending()
    else:
        return pending()
    if not all(type(ticket.get(k)) in (int,float) and math.isfinite(ticket[k]) and ticket[k]>0 for k in ('sl','tp')):
        return pending()
    text=messages[state]
    if 'fill_price' in out:
        text+=f" {out['filled_volume']:.12g} 手，成交價 {out['fill_price']:.12g}"
    text+=f"。送單要求止損 {ticket['sl']:.12g}、止盈 {ticket['tp']:.12g}。請查 MT5 核對，切勿重送。"
    return dict(status=state,message=text,requested_sl=ticket['sl'],requested_tp=ticket['tp'],**out)


class ExecutionReceipt:
    def __init__(self,meeting):
        self.meeting=meeting
        self.expires=time.monotonic()+300
        self.ready=threading.Event()
        self.value=pending()

    def finish(self,result=None,ticket=None,*,cancelled=False,reason=None):
        # Writers run on the panel thread under the room lock. First result is final.
        if self.ready.is_set(): return
        try:
            if cancelled:
                self.value=stopped(reason)
            elif result is not None:
                self.value=public_result(result,ticket)
        except Exception:
            self.value=pending()
        finally:
            self.ready.set()

    def read(self,meeting,wait=False):
        if meeting!=self.meeting or time.monotonic()>=self.expires: return pending()
        if not self.ready.wait(WAIT_SECONDS if wait else 0): return pending()
        return self.value.copy() if time.monotonic()<self.expires else pending()
