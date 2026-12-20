"""OpenBot desktop command family. Same-user clients never receive a broker session."""
from copy import deepcopy
import time
import secrets
from quick_mcp import Gateway, MEETING, VOTE, tool, IDENTITIES, credential
from roundtable import ROLES
from trade_core import require, TradeError

GOALS=('RESEARCH','PLAN','BUY','SELL','DRILL_BUY','DRILL_SELL')
SCAN=tool('room_scan','Open a single local meeting using anonymous data.',
          dict(asset=dict(type='string',maxLength=40),goal=dict(type='string',enum=list(GOALS)),
               mode=dict(type='string',enum=['DEMO','LIVE'])),False)
BRIEF=tool('room_brief','Read the same broker snapshot as the other analysts.',dict(meeting=MEETING),True)
CAST=tool('room_vote','Vote on the exact contract locked to this meeting.',
          {k:v for k,v in VOTE['inputSchema']['properties'].items() if k!='symbol'},False)
TALLY=tool('room_tally','Refresh broker data and tally all seats.',dict(meeting=MEETING),False)
PREPARE=tool('room_prepare','Preview only the exact result of this meeting.',
             dict(meeting=MEETING,
                  side=dict(type='string',enum=['BUY','SELL']),mode=dict(type='string',enum=['DEMO','LIVE'])),False)


class Room(Gateway):
    def __init__(self,quick,keys=None):
        keys=keys if keys is not None else {r:credential(role='room-'+r) for r in IDENTITIES}
        super().__init__(quick,keys['cio'],{r:keys[r] for r in IDENTITIES if r!='cio'})
        self.goal=None
        self.ready_side=None
        self.consumed=False

    def tools(self,role):
        if role is None: return [SCAN,TALLY]
        return [PREPARE] if role=='trader' else ([BRIEF,CAST] if role in ROLES else [])

    def dispatch(self,name,args,role):
        q,b=self.quick,self.ballot
        if name=='room_scan':
            require(args['mode']==q.b.mode,'Wrong account mode')
            goal=args['goal']
            drill=goal.startswith('DRILL_')
            require(not drill or (q.classroom and q.b.mode=='DEMO'),'Rehearsal requires preview-only mode')
            require(not b.meeting or self.consumed or time.monotonic()>=b.until,'Meeting in progress')
            self.ready_side=None
            self.consumed=False
            self.goal=goal
            data=b.start(args['asset'])
            # Hex is safe to quote in channel messages and has no Markdown punctuation.
            b.meeting=secrets.token_hex(12)
            data.pop('asset',None)
            self.readers=set()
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
        drill=self.goal.startswith('DRILL_')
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
                    b.final_id='example'
                    result=dict(current,status='EXAMPLE_ONLY',votes={r:v['stance'] for r,v in b.votes.items()})
                    self.ready_side=self.goal.split('_')[1]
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
                return dict(result,meeting=mid,mode=q.b.mode,preview_side=self.ready_side,submitted=False)
            except Exception:
                self.consumed=True
                q.scans.clear()
                raise
        require(name=='room_prepare' and role=='trader' and self.ready_side==args['side']
                and args['mode']==q.b.mode and b.base['symbol']==q.symbol and b.final_id,
                'Meeting, symbol, direction or mode mismatch')
        self.consumed=True
        if not drill:
            opts=dict(mode=q.b.mode,side=self.ready_side,symbol=q.symbol,scan_id=b.final_id,
                      method='swing',risk_share=.5,rr=2)
            b.permit(opts)
            return q.propose(**opts)
        require(q.classroom and q.b.mode=='DEMO' and not q.pending,'Example only')
        # Use a new quote, independent of the research window. The GUI and adapter both prohibit execution.
        for attempt in range(3):
            try:
                b.check(mid)
                b.base=deepcopy(q.market(self.ready_side))
                b.allowed=self.ready_side
                q.build(self.ready_side,dict(method='swing',risk_share=.5,rr=2),deepcopy(b.base))
                return dict(status='EXAMPLE_ONLY',side=self.ready_side,symbol=q.symbol,submitted=False)
            except TradeError as e:
                if attempt==2 or not any(t in str(e) for t in ('Price moved beyond approved reference','價格偏離上限')):
                    raise
