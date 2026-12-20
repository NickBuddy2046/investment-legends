"""AI-side tools: quotes, market data, draft and status. No approval capability."""
import argparse, json, os, re, sys, uuid
import local_pair
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import HTTPError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def call(path,payload=None,*,cloud=False):
    if cloud:
        base=os.environ.get('LEGENDS_LINK_URL','').rstrip('/')
        token=os.environ.get('LEGENDS_DRAFT_TOKEN','')
        if not re.fullmatch(r'https://(?:[a-z0-9-]+\.)+[a-z]{2,63}',base):
            raise ValueError('Configure the verified gateway URL')
    else:
        base=local_pair.LOCAL
        instance,token=local_pair.load()
        with build_opener(ProxyHandler({}),NoRedirect()).open(base+'/health',timeout=4) as r:
            if json.loads(r.read(1024)).get('instance')!=instance:
                raise ValueError('Inactive Windows session')
    if not re.fullmatch(r'[\w-]{43}',token,re.ASCII): raise ValueError('Configure draft token in secrets')
    if not re.fullmatch(r'/api/(?:quote|market|inspect|plan|draft|receipt/[0-9a-f-]{36})',path): raise ValueError('Unsupported action')
    data=None if payload is None else json.dumps(payload,allow_nan=False).encode()
    req=Request(base+path,data=data,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=12) as r:
        result=json.loads(r.read(524288))
    if path in ('/api/draft','/api/plan'):
        if result.get('proposal_id')!=payload['proposal_id'] or result.get('mode')!=payload['mode'] or not re.fullmatch(re.escape(base)+r'/review/[A-Za-z0-9_-]{43}',result.get('confirm_url','')):
            raise ValueError('Unexpected confirmation link')
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cloud',action='store_true',help='Explicit HTTPS mode only. Default: Windows local pairing.')
    sub=parser.add_subparsers(dest='cmd',required=True)
    for k in ['quote','market','inspect']: sub.add_parser(k)
    sub.add_parser('receipt').add_argument('id',type=uuid.UUID)
    d=sub.add_parser('draft')
    d.add_argument('--session',required=True)
    d.add_argument('--mode',required=True,choices=['DEMO','LIVE'])
    d.add_argument('--symbol',required=True); d.add_argument('--side',required=True,choices=['BUY','SELL'])
    for key in ('volume','sl','tp','reference_price'):
        d.add_argument('--'+key.replace('_','-'),type=float,required=True)
    plan=sub.add_parser('plan')
    plan.add_argument('--session',required=True)
    plan.add_argument('--mode',required=True,choices=['DEMO','LIVE'])
    plan.add_argument('--symbol',required=True)
    plan.add_argument('--side',required=True,choices=['BUY','SELL'])
    plan.add_argument('--method',choices=['swing','atr'])
    for key in ('volume','sl','tp','rr','atr','risk-share'):
        plan.add_argument('--'+key,type=float)
    a=vars(parser.parse_args()); cmd=a.pop('cmd'); cloud=a.pop('cloud')
    try:
        if cmd=='plan':
            rule={k:a.pop(k) for k in ('volume','sl','tp','rr','method','atr','risk_share')}
            a['rule']={k:v for k,v in rule.items() if v is not None}
            a['proposal_id']=str(uuid.uuid4())
            result=call('/api/plan',a,cloud=cloud)
        elif cmd=='draft':
            a['proposal_id']=str(uuid.uuid4())
            result=call('/api/draft',a,cloud=cloud)
        elif cmd=='receipt': result=call('/api/receipt/'+str(a['id']),cloud=cloud)
        else: result=call('/api/'+cmd,cloud=cloud)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False)); return 0
    except Exception as e:
        error='Check Windows local pairing, same Windows user and running Desk. Do not resubmit.' if not cloud else 'Unavailable or invalid response. Check the desk. Do not resubmit.'
        if isinstance(e,HTTPError):
            try: error=str(json.loads(e.read(512))['error'])[:140]
            except Exception: pass
        print(json.dumps(dict(error=error,proposal_id=a.get('proposal_id'),auto_retry=False))); return 2
if __name__=='__main__': sys.exit(main())
