"""Loopback, stateless MCP subset. Optional per-seat ballot with separate credentials."""
import json
import re
import secrets
import threading
from guidance import issue
from roundtable import ROLES, Ballot
from trade_core import TradeError, require, no_duplicates
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills"/"legends-execution"/"scripts"))
import local_pair

TEAM=ROLES+('trader',)
IDENTITIES=('cio',)+TEAM
PORT=18767
HOST='127.0.0.1:'+str(PORT)
URL='http://'+HOST+'/mcp'
VERSION='2025-11-25'


def credential(rotate=False,role=None):
    require(role is None or role in IDENTITIES or role in tuple('room-'+r for r in IDENTITIES),'Invalid seat')
    name='quick-preview' if role is None else 'seat-'+role
    path=local_pair.record().with_name(name+'.dpapi')
    require(not path.is_symlink(),'Invalid local path')
    if rotate:
        path.unlink(missing_ok=True)
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        data=local_pair.protect(secrets.token_urlsafe(32).encode('ascii'))
        with path.open('xb') as f:
            f.write(data)
    require(path.stat().st_size<=8192,'Bad local file')
    key=local_pair.protect(path.read_bytes(),decrypt=True).decode('ascii')
    require(re.fullmatch('[A-Za-z0-9_-]{43}',key),'Bad local key')
    return key


def tool(name,description,props,read):
    return dict(name=name,description=description,
                inputSchema=dict(type='object',properties=props,additionalProperties=False,
                                 required=[k for k in props if k!='atr']),
                annotations=dict(readOnlyHint=read,destructiveHint=False,openWorldHint=False))


TOOLS=[tool('legends_scan','Check the locally authorized broker symbol and closed D1 H4 H1 M30 M15 bars. No order.',
            dict(asset=dict(type='string',minLength=1,maxLength=40)),True),
       tool('legends_preview','Display a local Windows proposal for human review. No approval or order. Use only on request.',
            dict(mode=dict(type='string',enum=['DEMO','LIVE']),scan_id=dict(type='string',minLength=24,maxLength=24),symbol=dict(type='string',minLength=1,maxLength=40),
                 side=dict(type='string',enum=['BUY','SELL']),method=dict(type='string',enum=['swing','atr']),
                 rr=dict(type='number',exclusiveMinimum=0,maximum=100),risk_share=dict(type='number',exclusiveMinimum=0,maximum=1),
                 atr=dict(type='number',exclusiveMinimum=0,maximum=20)),False)]


MEETING=dict(type='string',minLength=24,maxLength=24)
TEXT=dict(type='string',minLength=2,maxLength=160)
VOTE=tool('legends_vote','Record your own single research vote for this meeting. Never authorizes trading.',
          dict(meeting=MEETING,symbol=dict(type='string',maxLength=40),
               stance=dict(type='string',enum=['BUY','SELL','WAIT']),evidence=TEXT,risk=TEXT,unknown=TEXT),False)
STRICT=[tool('legends_scan','Begin a NEW four-seat meeting. Replaces the previous ballot. No orders.',
             TOOLS[0]['inputSchema']['properties'],False),
        tool('legends_tally','Check votes and refresh quote once before suggesting a direction. No orders.',
             dict(meeting=MEETING),False),TOOLS[1]]


PREPARE=tool('legends_prepare','Chief trader only. Verify one completed meeting and open a local preview. No execution.',
             dict(meeting=MEETING,**{k:v for k,v in TOOLS[1]['inputSchema']['properties'].items() if k!='scan_id'}),False)


def encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))


class Gateway:
    def __init__(self,quick,token,seats=None):
        if seats is not None:
            require(set(seats) in (set(ROLES),set(TEAM)) and len({token,*seats.values()})==1+len(seats) and
                    all(re.fullmatch('[A-Za-z0-9_-]{43}',s) for s in (token,*seats.values())),
                    'Invalid seat credentials')
        self.seats=dict(seats or {})
        self.seen=set()
        self.ballot=Ballot(quick) if seats else None
        quick.ballot=self.ballot
        self.quick=quick
        self.token=token
        self.lock=threading.Lock()
        self.enabled=True
        self.problem=None

    def tools(self,role):
        if 'trader' in self.seats:
            if role is None: return STRICT[:2]
            if role=='trader': return [PREPARE]
        if role is None:
            return STRICT if self.ballot else TOOLS
        return [VOTE] if role in self.seats else []

    def call(self,name,args,role=None):
        spec=next((t['inputSchema'] for t in self.tools(role) if t['name']==name),None)
        require(spec and type(args) is dict and set(spec['required'])<=set(args)<=set(spec['properties']),'Invalid tool or arguments')
        for k,v in args.items():
            field=spec['properties'][k]
            if field['type']=='string':
                require(type(v) is str and field.get('minLength',1)<=len(v)<=field.get('maxLength',40)
                        and v in field.get('enum',[v]),'Invalid input')
            else:
                require(type(v) in (int,float) and 0<v<=field['maximum'],'Invalid size or multiple')
        with self.lock:
            require(self.enabled,'Offline')
            return self.dispatch(name,args,role)

    def dispatch(self,name,args,role):
        if self.ballot:
            if role in ROLES:
                return self.ballot.vote(role,**args)
            if name=='legends_scan':
                return self.ballot.start(**args)
            if name=='legends_tally':
                result=self.ballot.tally(**args)
                if result['status']!='INCOMPLETE':
                    self.quick.record('VOTE '+result['status'])
                if 'trader' in self.seats:
                    result.pop('scan_id',None)
                    result['meeting']=args['meeting']
                return result
            if role=='trader':
                args=args.copy()
                self.ballot.check(args.pop('meeting'))
                args['scan_id']=self.ballot.final_id
            self.ballot.permit(args)
        if name=='legends_scan':
            return self.quick.scan(**args)
        return self.quick.propose(**args)

    def client_call(self,name,args,role):
        return self.call(name,args,role)

    def rpc(self,data,role=None):
        require(type(data) is dict and data.get('jsonrpc')=='2.0' and type(data.get('method')) is str,'Bad request')
        method=data['method']
        if 'id' not in data:
            require(method.startswith('notifications/'),'Missing request ID')
            return None
        require(type(data['id']) in (str,int),'Invalid request ID')
        reply=dict(jsonrpc='2.0',id=data['id'])
        if method=='initialize':
            result=dict(protocolVersion=VERSION,capabilities=dict(tools=dict(listChanged=False)),
                        serverInfo=dict(name='investment-legends',version='7.4.0-rc9'))
        elif method=='ping':
            result={}
        elif method=='tools/list':
            result=dict(tools=self.tools(role))
        elif method=='tools/call':
            params=data.get('params')
            try:
                require(type(params) is dict,'Bad request')
                value=self.client_call(params.get('name'),params.get('arguments'),role)
                result=dict(content=[dict(type='text',text=encode(value))],isError=False)
            except Exception as e:
                # Give an actionable reason without returning account IDs or balances.
                msg='Check the local preview, symbol authorization and limits.'
                if isinstance(e,TradeError):
                    for marker,hint in (('Stale or future tick','Stale MT5 tick. Check market hours and the terminal clock.'),
                                        *((f+' ',f+' closed bars missing, invalid or stale. Check MT5 history.') for f in ('D1','H4','H1','M30','M15')),
                                        ('點差','Spread above limit.'),('未獲本機授權','Asset is not locally selected.'),
                                        ('已有待核對','An existing preview needs local review.'),
                                        ('Minimum lot','Minimum lot above the configured budget or cap.'),
                                        ('換線','Bar changed. Analysis expired.')):
                        if marker in str(e):
                            msg=hint
                            break
                code=issue(e)
                if code in ('I01','I02','I03','I04','I05','I06','P05','S03','S04','R06','R07','R08','R09','Q05','Q06'):
                    from guidance import CODES
                    msg=' '.join(CODES[code])
                if code=='X00' and str(e)=='Invalid input': msg='Invalid arguments. Use an actual instrument and an explicit supported goal.'
                if role in (None,'trader'):
                    self.problem=code
                else:
                    code,msg='V01','Check role, meeting, fields and prior submission.'
                hint='只限本訊息，勿自動重試。本人另發新指令要重新核對。' if code in ('I01','I03','I04','I05') else 'Do not retry automatically.'
                result=dict(content=[dict(type='text',text='BLOCKED '+code+'. '+msg+' '+hint)],isError=True)
        else:
            return dict(reply,error=dict(code=-32601,message='Method not found'))
        return dict(reply,result=result)

    def __call__(self,e,start):
        def reply(status,raw=b''):
            start(status,[('Content-Type','application/json'),('Content-Length',str(len(raw))),('Cache-Control','no-store')])
            return [raw]
        auth=e.get('HTTP_AUTHORIZATION','')
        role=next((r for r,t in self.seats.items() if auth.isascii() and secrets.compare_digest(auth,'Bearer '+t)),None)
        if (not self.enabled or e.get('REMOTE_ADDR')!='127.0.0.1' or e.get('HTTP_HOST')!=HOST
                or e.get('PATH_INFO')!='/mcp' or e.get('QUERY_STRING') or 'HTTP_ORIGIN' in e
                or any(k.startswith(('HTTP_FORWARDED','HTTP_X_FORWARDED','HTTP_SEC_FETCH')) for k in e)
                or not auth.isascii() or (role is None and (not self.token or not secrets.compare_digest(auth,'Bearer '+self.token)))):
            return reply('403 Forbidden')
        if e.get('REQUEST_METHOD')!='POST':
            return reply('405 Method Not Allowed')
        try:
            require(e.get('CONTENT_TYPE','').split(';')[0].strip()=='application/json','JSON required')
            count=int(e.get('CONTENT_LENGTH','0'))
            require(0<count<=8192,'Invalid body')
            data=json.loads(e['wsgi.input'].read(count).decode('utf8'),object_pairs_hook=no_duplicates)
            result=self.rpc(data,role)
            if data['method'] in ('initialize','tools/list','tools/call'):
                with self.lock:
                    self.seen.add(role or 'chair')
            return reply('202 Accepted') if result is None else reply('200 OK',encode(result).encode())
        except Exception:
            return reply('400 Bad Request')

