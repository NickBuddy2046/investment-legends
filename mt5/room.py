"""OpenBot desktop command family. Same-user clients never receive a broker session."""
from copy import deepcopy
from dataclasses import dataclass
import re
import time
import secrets
from quick_mcp import Gateway, MEETING, VOTE, tool, IDENTITIES, credential
from roundtable import ROLES
from trade_core import require, TradeError
from execution_receipt import ExecutionReceipt, pending

GOALS=('RESEARCH','PLAN','BUY','SELL','DRILL_BUY','DRILL_SELL','REPLAY_BUY','REPLAY_SELL','DIRECT_BUY','DIRECT_SELL','SIZED_BUY','SIZED_SELL')
FIND=tool('room_find','Find broker symbol names. No prices or order.',dict(term=dict(type='string',maxLength=40),mode=dict(type='string',enum=['DEMO','LIVE'])),True)
CHOOSE=tool('room_choose','Select a broker alias for this Demo session only. No order.',dict(asset=dict(type='string',maxLength=58)),False)
SCAN=tool('room_scan','Open a single local meeting using anonymous data.',
          dict(asset=dict(type='string',maxLength=58),goal=dict(type='string',enum=list(GOALS)),
               mode=dict(type='string',enum=['DEMO','LIVE'])),False)
BRIEF=tool('room_brief','Read the same broker snapshot as the other analysts.',dict(meeting=MEETING),True)
CAST=tool('room_vote','Vote on the exact contract locked to this meeting.',
          {k:v for k,v in VOTE['inputSchema']['properties'].items() if k!='symbol'},False)
TALLY=tool('room_tally','Refresh broker data and tally all seats.',dict(meeting=MEETING),False)
PREPARE=tool('room_prepare','Prepare the selected meeting once. Local pre-authorized instructions can execute automatically.',
             dict(meeting=MEETING,
                  side=dict(type='string',enum=['BUY','SELL']),mode=dict(type='string',enum=['DEMO','LIVE'])),False)
PREPARE['annotations'].update(destructiveHint=True,openWorldHint=True)
RECEIPT=tool('room_receipt','Read only the current automatic execution result. Never retry prepare.',
             dict(meeting=MEETING),True)


def parse_local(text,mode):
    """Only the local order entry calls this. Never infer intent from agent text."""
    text=text.strip()
    if mode=='LIVE':
        require(text.startswith('LIVE '),'真倉每次須明示 LIVE')
        text=text[5:].strip()
    else:
        require(mode=='DEMO','Wrong account mode')
    from instrument_names import parse_alias
    named=re.fullmatch(r'(?:(?:請)?(?:幫我)?(買入|賣出|買|賣|沽出|沽)|((?i:BUY|SELL)) +) *([^。！!]+)[。！!]?',text)
    if named and parse_alias(named[3]):
        return (('BUY' if named[1] in ('買','買入') else 'SELL') if named[1] else named[2].upper()),named[3]
    found=re.fullmatch(r'(?:(?:請)?(?:幫我)?(買入|賣出|買|賣|沽出|沽)|((?i:BUY|SELL)) +) *(黃金|黄金|白銀|白银|比特幣|比特币|[=]?[A-Za-z0-9._+#/-]{1,40})[。！!]?',text)
    require(found,'只接受明確指示，例如「幫我買黃金」或「SELL EURUSD」。不接受問題、條件或額外參數。')
    word,en,symbol=found.groups()
    if '/' in symbol:
        require(re.fullmatch('[A-Za-z]{3}/[A-Za-z]{3}',symbol),'請核對合約代號')
    return ('BUY' if word in ('買','買入') else 'SELL') if word else en.upper(),symbol


@dataclass(frozen=True)
class LocalOrder:
    meeting: str
    side: str
    symbol: str
    mode: str
    binding: object
    signature: tuple
    limits: object
    until: float
    request: object=None
    refreshed: bool=False
    requested_volume: object=None

    def validate(self,g,view):
        q,b=g.quick,g.ballot
        b.check(self.meeting)
        t=view.ticket
        require(g.enabled and g.consumed and g.local_order is self and not q.classroom
                and not q.historical and not q.research and self.binding is q.b
                and self.mode==q.b.mode==t['mode'] and self.symbol==q.symbol==t['symbol']
                and self.signature==q.signature and self.limits==q.limits
                and self.until==b.until and g.goal=='DIRECT_'+self.side
                and set(b.votes)==set(ROLES) and self.side==b.allowed==g.ready_side==t['side']
                and q.pending and q.pending[0] is view and time.monotonic()<q.pending[2]
                and 0<t['volume']<=self.limits.max_volume and t['sl']>0 and t['tp']>0,
                '本機單次指示已失效')
        if self.request is not None:
            require(self.mode=='DEMO' and g.chat and self.limits.max_volume<=.01,'只限模擬交易')
            from decimal import Decimal
            from openbot_chat import instruction
            g.chat.verify(self.request)
            side,_,size=instruction(self.request.text)
            require(side==self.side and size==self.requested_volume and
                    (size is None or Decimal(str(t['volume']))==size),'Requested size mismatch')


class Room(Gateway):
    def __init__(self,quick,keys=None):
        keys=keys if keys is not None else {r:credential(role='room-'+r) for r in IDENTITIES}
        super().__init__(quick,keys['cio'],{r:keys[r] for r in IDENTITIES if r!='cio'})
        self.goal=None
        self.ready_side=None
        self.consumed=False
        self.local_order=None
        self.chat=None
        self.receipt=None
        self.share_receipts=False

    def open_local(self,text):
        """Panel only, caller holds lock. No RPC registers a LocalOrder."""
        q=self.quick
        require(self.enabled and not q.classroom and not self.local_order and not self.chat,'本機指示不可用')
        side,asset=parse_local(text,q.b.mode)
        q.check()
        q.journal.check_clear()
        data=self.dispatch('room_scan',dict(mode=q.b.mode,goal='DIRECT_'+side,asset=asset),None)
        require('meeting' in data,'請用完整券商代號，例如 買 =EURUSD.m。候選：'+'、'.join(data.get('names',[])[:5]))
        mid=data['meeting']
        self.local_order=LocalOrder(mid,side,q.symbol,q.b.mode,q.b,q.signature,q.limits,self.ballot.until)
        q.record('LOCAL AUTO '+side)
        return f'本人已在本機授權自動確認 {q.b.mode} {side} {q.symbol}。沿用 MID {mid}，直接委派四席，勿重新掃描。'

    def tools(self,role):
        extra=[RECEIPT] if self.share_receipts else []
        if role is None: return [SCAN,TALLY]+([CHOOSE] if self.chat else [])+([FIND] if hasattr(self.quick,'select') else [])+extra
        return [PREPARE]+extra if role=='trader' else ([BRIEF,CAST] if role in ROLES else [])

    def client_call(self,name,args,role):
        reply=self.call(name,args,role)
        if name=='room_prepare' and reply.get('status')=='AUTO_CHECK_LOCAL':
            # call() has released the lock so the UI thread can check and submit exactly once.
            receipt=self.receipt
            if self.share_receipts and receipt:
                return receipt.read(args['meeting'],wait=True)
            return pending()
        return reply

    def finish_execution(self,order,result=None,view=None,*,cancelled=False,reason=None):
        if order and self.receipt and self.receipt.meeting==order.meeting:
            self.receipt.finish(result,view.ticket if view else None,cancelled=cancelled,reason=reason)

    def demo_direct(self):
        return self.quick.b.mode=='DEMO' and self.goal in ('DIRECT_BUY','DIRECT_SELL')

    def directed_market(self):
        q,b=self.quick,self.ballot
        current=q.market(self.ready_side)
        if self.demo_direct():
            # Fresh price for a market instruction, never new evidence for the votes.
            require(current['symbol']==b.base['symbol']==q.symbol,'Contract changed')
            require(self.ready_side in current['sides'],'交易方向或合約權限已變更')
            order=self.local_order
            if self.chat and order and order.request:
                self.chat.verify(order.request)
                if current['frames']['M15']['open_time']>b.base['frames']['M15']['open_time']:
                    return self.revote(order)
            require(current['m15']==b.base['m15'] and current['frames']==b.base['frames'],'多週期已換線或歷史數據有變，請重新分析')
        else:
            q.compare(b.base,current)
        return current

    def revote(self,order):
        """One new ballot before preview only. Never retry an order or reuse a vote."""
        from dataclasses import replace
        b,q=self.ballot,self.quick
        b.check(order.meeting)
        require(not order.refreshed and not q.pending and not b.execution_base
                and order.mode==q.b.mode=='DEMO' and not q.classroom and order.binding is q.b
                and order.side==self.ready_side and q.signature==order.signature
                and order.symbol==q.symbol and q.limits==order.limits,'指示已失效')
        self.consumed=True
        self.local_order=None
        self.ready_side=None
        self.readers=set()
        data=b.start(q.symbol)
        data.pop('asset',None)
        b.meeting=secrets.token_hex(12)
        self.local_order=replace(order,meeting=b.meeting,until=b.until,refreshed=True)
        self.consumed=False
        q.epoch+=1
        return dict(data,status='REANALYZE',meeting=b.meeting,mode='DEMO',goal=self.goal,
                    preview_side=None,submitted=False)

    def dispatch(self,name,args,role):
        q,b=self.quick,self.ballot
        if name=='room_receipt':
            require(self.share_receipts and role in (None,'trader'),'Receipt disabled')
            return self.receipt.read(args['meeting']) if self.receipt else pending()
        if name=='room_choose':
            require(role is None and self.chat and not q.pending and not self.local_order
                    and (not b.meeting or self.consumed or time.monotonic()>=b.until),'請先完成本輪。')
            q.check()
            return self.chat.choose(q,args['asset'])
        if name=='room_find':
            from market_room import lookup
            q.check()
            require(args['mode']==q.b.mode,'Wrong account mode')
            return lookup(q.source,q.b,args['term'])
        if name=='room_scan':
            require(args['mode']==q.b.mode,'Wrong account mode')
            goal=args['goal']
            sized=goal.startswith('SIZED_')
            if sized:
                require(q.b.mode=='DEMO' and self.chat,'Sized mode unavailable')
                goal='DIRECT_'+goal.split('_')[1]
            require(not goal.startswith('DIRECT_') or hasattr(q,'select'),'Multi-market mode required')
            replay=goal.startswith('REPLAY_')
            require(not replay or hasattr(q,'replay_example'),'Historical replay unavailable')
            drill=goal.startswith(('DRILL_','REPLAY_'))
            require(not drill or (q.classroom and q.b.mode=='DEMO'),'Rehearsal requires preview-only mode')
            require(not b.meeting or self.consumed or time.monotonic()>=b.until,'Meeting in progress')
            require(not q.pending,'已有待核對預覽')
            req=None
            if self.chat and goal.startswith('DIRECT_'):
                q.check()
                q.journal.check_clear()
                req,exact=self.chat.claim(q,goal.split('_')[1],args['asset'])
                if req is None:
                    self.local_order=None
                    self.ready_side=None
                    self.consumed=True
                    q.unselect()
                    return exact
            self.receipt=None
            self.local_order=None
            self.ready_side=None
            self.consumed=False
            self.goal=goal
            if hasattr(q,'select'):
                try:
                    if req:
                        from openbot_chat import instruction,check_size
                        from dataclasses import replace
                        from quick_trade import contract
                        _,asset,size=instruction(req.text)
                        require(not sized or size is not None,'Requested size needs exact handling')
                        original=contract(q.book.items[exact])
                        choices=q.select(asset,goal)
                        if choices is None:
                            require(q.symbol==exact and q.signature==original,'合約已變更，請重新核對。')
                            if size is not None:
                                check_size(q.book.items[exact],q.limits,size)
                                q.limits=replace(q.limits,max_volume=float(size)).check()
                    else:
                        choices=q.select(args['asset'],goal)
                    if choices is not None:
                        self.consumed=True
                        return choices
                    data=b.start(q.symbol)
                except Exception:
                    q.unselect()
                    self.consumed=True
                    raise
            else:
                data=b.start(args['asset'])
            # Hex is safe to quote in channel messages and has no Markdown punctuation.
            b.meeting=secrets.token_hex(12)
            data.pop('asset',None)
            self.readers=set()
            if req:
                require(q.symbol==exact and q.b.mode=='DEMO' and not q.classroom,'交易室合約不符')
                self.chat.verify(req)
                q.record('CHAT DEMO '+goal)
                self.local_order=LocalOrder(b.meeting,goal.split('_')[1],q.symbol,'DEMO',q.b,q.signature,q.limits,b.until,req,requested_volume=size)
                self.problem=None
                data['chat_authorized']=True
            return dict(data,meeting=b.meeting,goal=goal,mode=q.b.mode,preview_only=q.classroom)
        mid=args['meeting']
        b.check(mid)
        require(not self.consumed and self.goal,'Meeting closed')
        if role in ROLES:
            require(b.base['symbol']==q.symbol,'Contract changed')
            if name=='room_brief':
                require(not b.final_id and role not in b.votes,'Seat closed')
                self.readers.add(role)
                return dict({k:v for k,v in deepcopy(b.base).items() if k!='asset'},meeting=mid,role=role)
            require(role in self.readers,'Read the original meeting first')
            return b.vote(role,symbol=b.base['symbol'],**args)
        replay=self.goal.startswith('REPLAY_')
        drill=self.goal.startswith(('DRILL_','REPLAY_'))
        if name=='room_tally':
            require(not b.final_id,'Already tallied')
            if set(b.votes)!=set(ROLES):
                return dict(status='INCOMPLETE',missing=[r for r in ROLES if r not in b.votes])
            try:
                if drill:
                    # Only for explicit, non-executable price examples. Never manufacture a consensus.
                    require(q.classroom and q.b.mode=='DEMO','Read-only only')
                    current=q.market()
                    b.check(mid)
                    require(current['frames']==b.base['frames'],'已換線或歷史數據有變，請重新分析')
                    if replay: require(b.base==current,'Historical replay changed')
                    b.final_id='example'
                    result=dict(current,status='HISTORICAL_REPLAY_ONLY' if replay else 'EXAMPLE_ONLY',votes={r:v['stance'] for r,v in b.votes.items()})
                    self.ready_side=self.goal.split('_')[1]
                elif self.goal.startswith('DIRECT_'):
                    # The four votes are never rewritten. An explicit user direction
                    # requires local authorization and risk checks.
                    self.ready_side=self.goal.split('_')[1]
                    current=self.directed_market()
                    if current.get('status')=='REANALYZE': return current
                    b.check(mid)
                    b.final_id=secrets.token_urlsafe(18)
                    b.allowed=self.ready_side
                    q.scans.clear()
                    q.scans[b.final_id]=(b.until-180,deepcopy(b.base))
                    result=dict(current,status='USER_DIRECTED',votes={r:v['stance'] for r,v in b.votes.items()})
                elif self.goal in ('PLAN','BUY','SELL') and hasattr(q,'select') and (
                        len({v['stance'] for v in b.votes.values()})>1 or
                        any(v['stance']=='WAIT' for v in b.votes.values())):
                    b.final_id='no-consensus'
                    q.verify()
                    result=dict(deepcopy(b.base),status='WAIT',votes={r:v['stance'] for r,v in b.votes.items()})
                elif self.goal=='RESEARCH' and hasattr(q,'select'):
                    b.final_id='research'
                    q.verify()
                    result=dict(deepcopy(b.base),status='RESEARCH_ONLY',votes={r:v['stance'] for r,v in b.votes.items()})
                else:
                    result=b.tally(mid)
                    result.pop('scan_id',None)
                    if b.allowed and self.goal in ('PLAN',b.allowed):
                        self.ready_side=b.allowed
                result.pop('asset',None)
                if self.ready_side not in result['sides']:
                    self.ready_side=None
                if not self.ready_side:
                    self.consumed=True
                    q.scans.clear()
                q.record('VOTE '+result['status'])
                if self.goal.startswith('DIRECT_'):
                    result['objections']={r:v['risk'] for r,v in b.votes.items() if v['stance']!=self.ready_side}
                return dict(result,meeting=mid,mode=q.b.mode,preview_side=self.ready_side,submitted=False)
            except Exception:
                self.consumed=True
                q.scans.clear()
                raise
        require(name=='room_prepare' and role=='trader' and self.ready_side==args['side']
                and args['mode']==q.b.mode and b.base['symbol']==q.symbol and b.final_id,
                'Meeting, symbol, direction or mode mismatch')
        self.consumed=True
        if replay:
            return q.replay_example(mid,self.ready_side)
        if not drill:
            opts=dict(mode=q.b.mode,side=self.ready_side,symbol=q.symbol,scan_id=b.final_id,
                      method='swing',risk_share=.5,rr=2)
            b.permit(opts)
            if self.demo_direct():
                require(not q.pending and b.execution_base is None and b.final_id in q.scans,
                        '掃描已失效')
                fresh=self.directed_market()
                if fresh.get('status')=='REANALYZE': return fresh
                b.check(mid)
                # Bind once, retain the original meeting expiry and all post-preview guards.
                b.execution_base=deepcopy(fresh)
                q.scans[b.final_id]=(q.scans[b.final_id][0],deepcopy(fresh))
            if self.demo_direct() and self.chat and self.local_order and self.local_order.request is not None:
                self.chat.verify(self.local_order.request)
                opts['demo_portfolio']=True
                opts['requested_volume']=self.local_order.requested_volume
            result=q.propose(**opts)
            if self.local_order:
                if self.share_receipts:
                    self.receipt=ExecutionReceipt(mid)
                return dict(status='AUTO_CHECK_LOCAL',symbol=q.symbol,side=self.ready_side)
            return result
        require(q.classroom and q.b.mode=='DEMO' and not q.pending,'Example only')
        # Use a new quote, independent of the research window. The GUI and adapter both prohibit execution.
        for attempt in range(3):
            try:
                b.check(mid)
                sample=q.market(self.ready_side)
                require(sample['frames']==b.base['frames'],'已換線或歷史數據有變，請重新分析')
                b.base=deepcopy(sample)
                b.allowed=self.ready_side
                q.build(self.ready_side,dict(method='swing',risk_share=.5,rr=2),deepcopy(b.base))
                return dict(status='EXAMPLE_ONLY',side=self.ready_side,symbol=q.symbol,submitted=False)
            except TradeError as e:
                if attempt==2 or not any(t in str(e) for t in ('Price moved beyond approved reference','價格偏離上限')):
                    raise
