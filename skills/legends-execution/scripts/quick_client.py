"""Local Windows preview helper. Cannot approve a trade."""
import argparse
import json
import re
import sys
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
import local_pair


class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def run():
    cli=argparse.ArgumentParser()
    subs=cli.add_subparsers(dest='cmd',required=True)
    scan=subs.add_parser('scan')
    scan.add_argument('--asset',required=True)
    preview=subs.add_parser('preview')
    for flag in ('scan-id','symbol','side','method','mode'):
        preview.add_argument('--'+flag,required=True)
    for flag in ('rr','risk-share','atr'):
        preview.add_argument('--'+flag,type=float,required=flag!='atr')
    args={k:v for k,v in vars(cli.parse_args()).items() if v is not None}
    path=local_pair.record().with_name('quick-preview.dpapi')
    if path.is_symlink() or path.stat().st_size>8192:
        raise ValueError()
    token=local_pair.protect(path.read_bytes(),decrypt=True).decode('ascii')
    if not re.fullmatch('[A-Za-z0-9_-]{43}',token):
        raise ValueError()
    params=dict(name='legends_'+args.pop('cmd'),arguments=args)
    msg=dict(jsonrpc='2.0',id=1,method='tools/call',params=params)
    req=Request('http://127.0.0.1:18767/mcp',data=json.dumps(msg,allow_nan=False).encode(),
                headers={'Authorization':'Bearer '+token,'Content-Type':'application/json',
                         'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'})
    with build_opener(ProxyHandler({}),Direct()).open(req,timeout=12) as f:
        response=json.loads(f.read(65536))
    result=response['result']
    if response['id']!=1 or result.get('isError') is not False:
        raise ValueError()
    return json.loads(result['content'][0]['text'])


if __name__=='__main__':
    try:
        print(json.dumps(run(),allow_nan=False))
    except Exception:
        print(json.dumps(dict(error='Check local quick mode, exact symbol, quote, permissions and pending preview. Never retry automatically.')))
        sys.exit(2)

