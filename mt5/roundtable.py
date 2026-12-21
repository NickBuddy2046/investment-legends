"""In-memory four-seat gate. Credentials attest seats, not platform identities."""
from copy import deepcopy
import secrets
import time
import unicodedata
from trade_core import require

ROLES=('buffett','livermore','dalio','simons')


class Ballot:
    def __init__(self,q):
        self.q=q
        self.clear()

    def clear(self):
        self.meeting=None
        self.base=None
        self.execution_base=None
        self.votes={}
        self.until=0
        self.allowed=None
        self.final_id=None

    def start(self,asset):
        require(not self.q.pending,'已有待核對預覽')
        self.clear()
        data=self.q.scan(asset)
        self.until=time.monotonic()+180
        data.pop('scan_id')
        self.q.scans.clear()
        self.base=deepcopy(data)
        self.meeting=secrets.token_urlsafe(18)
        return dict(data,meeting=self.meeting,required=list(ROLES),seconds=180)

    def check(self,meeting):
        self.q.check()
        require(self.meeting and meeting==self.meeting and time.monotonic()<self.until,'四席核票失效')

    def vote(self,role,meeting,symbol,stance,evidence,risk,unknown):
        self.check(meeting)
        require(role in ROLES and role not in self.votes and symbol==self.q.symbol
                and stance in ('BUY','SELL','WAIT'),'四席核票重複或不符')
        fields=[unicodedata.normalize('NFKC',s).strip() for s in (evidence,risk,unknown)]
        require(all(2<=len(s)<=160 and not any(unicodedata.category(c).startswith('C') for c in s)
                    and 'MISSING_SKILL' not in s.upper() for s in fields),'四席核票欠缺資料')
        require(all(v['evidence'].casefold()!=fields[0].casefold() for v in self.votes.values()),
                '四席核票重複證據')
        self.votes[role]=dict(stance=stance,evidence=fields[0],risk=fields[1],unknown=fields[2])
        return dict(received=role,meeting=meeting,submitted=False)

    def tally(self,meeting):
        self.check(meeting)
        require(not self.q.pending and not self.final_id,'四席核票已結束')
        if set(self.votes)!=set(ROLES):
            return dict(status='INCOMPLETE',missing=[r for r in ROLES if r not in self.votes])
        votes={v['stance'] for v in self.votes.values()}
        current=self.q.scan(self.q.asset)
        self.q.compare(self.base,current)
        self.check(meeting)
        self.final_id=current.pop('scan_id')
        side=next(iter(votes)) if len(votes)==1 else 'WAIT'
        self.allowed=side if side in current['sides'] else None
        # Keep the original quote and original time as the anchor across re-pricing.
        self.q.scans.clear()
        if self.allowed:
            self.q.scans[self.final_id]=(self.until-180,deepcopy(self.base))
            current['scan_id']=self.final_id
        return dict(current,status=self.allowed or 'WAIT',votes={r:v['stance'] for r,v in self.votes.items()},
                    submitted=False)

    def permit(self,args):
        self.check(self.meeting)
        require(self.allowed and args['side']==self.allowed and self.final_id==args['scan_id'],
                '四席核票未一致或方向不符')
