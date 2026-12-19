#!/usr/bin/env python3
"""Read-only JSON bridge client: status, market and doctor.
No execution/approval API. Secrets only from approved environment or local desk UI.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

MAX=256*1024
class BridgeError(Exception):
    def __init__(self,message,http_status=None):
        super().__init__(message); self.http_status=http_status
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class Client:
    def __init__(self, base, token):
        try: u=urlsplit(base)
        except ValueError: raise BridgeError('Invalid relay URL') from None
        if (not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/') or
            not (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1')))):
            raise BridgeError('Use an HTTPS origin (HTTP permitted only on loopback)')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}',token): raise BridgeError('Missing or invalid scoped token')
        self.base=base.rstrip('/'); self.token=token
        self.opener=build_opener(ProxyHandler({}),NoRedirect()) # No environment proxy or redirect credential forwarding.
    def call(self,method,path,data=None):
        if method!='GET' or path not in ('/v1/status','/v1/market') or data is not None: raise BridgeError('Research client is read-only')
        raw=None if data is None else json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
        if raw is not None and len(raw)>192*1024: raise BridgeError('Request too large')
        req=Request(self.base+path,data=raw,method=method,headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/json','Accept':'application/json'})
        try:
            with self.opener.open(req,timeout=8) as r:
                b=r.read(MAX+1)
            if len(b)>MAX: raise BridgeError('Response too large')
            out=json.loads(b)
            if not isinstance(out,dict): raise BridgeError('Invalid response')
            return out
        except HTTPError as e:
            code=e.code; e.close()
            raise BridgeError(f'Relay HTTP {code}; check connection, role, pairing, draft and expiry. No approval implied.',code) from None
        except (URLError,OSError,ValueError,UnicodeError) as e: raise BridgeError('Relay unavailable or invalid response; check URL/TLS/network. Do not resend a trade.') from None


def doctor(client):
    """Read-only diagnostic; never returns a token, URL, account or order."""
    try:
        m=client.call('GET','/v1/market')
        if type(m.get('desk_online')) is not bool or type(m.get('usable_quote')) is not bool:
            raise BridgeError('Invalid relay status')
        snapshot=m.get('snapshot') or {}; bars=snapshot.get('bars',{})
        online=m['desk_online']; usable=m['usable_quote'] and online
        if not online: state='DESK_OFFLINE'; help_text='Open the Windows Demo Trade Desk and start synchronization.'
        elif not usable: state='STALE_QUOTE'; help_text='Check market hours, Market Watch, clock, broker connection; historical research only.'
        else: state='MARKET_READY'; help_text='Recent broker quote available; verify source, history and market before research. Not trading approval.'
        return {'relay_reachable':True,'authorized':True,'state':state,'symbol':m.get('symbol'),
                'desk_online':online,'usable_quote':usable,'server_time':m.get('server_time'),
                'tick_age_seconds_now':m.get('tick_age_seconds_now'),'bars':{k:len(bars[k]) if isinstance(bars.get(k),list) else 0 for k in ('M15','H1','H4','D1')},'next_step':help_text}
    except BridgeError as e:
        code=e.http_status
        if code in (401,403): state='AUTH_FAILED'; help_text='Check the scoped token in the AI secret store and selected relay.'
        elif code==429: state='RATE_LIMITED'; help_text='Wait before another read; never retry a trade automatically.'
        else: state='RELAY_UNAVAILABLE'; help_text='Check Windows relay, HTTPS tunnel, URL, DNS and TLS; do not disable certificate checks.'
        return {'relay_reachable':code is not None,'authorized':False,'state':state,'http_status':code,'next_step':help_text}


def main():
    p=argparse.ArgumentParser(description='Read-only MT5 market client (research token required)'); p.add_argument('action',choices=['doctor','status','market']); a=p.parse_args()
    try:
        c=Client(os.environ.get('LEGENDS_BRIDGE_URL',''),os.environ.get('LEGENDS_RESEARCH_TOKEN',''))
        r=doctor(c) if a.action=='doctor' else c.call('GET','/v1/'+a.action)
        print(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2)); return 2 if a.action=='doctor' and r['state']!='MARKET_READY' else 0
    except (BridgeError,OSError,ValueError,TypeError,AttributeError):
        print(json.dumps({'state':'CONFIG_OR_RESPONSE_ERROR','next_step':'Check connection and the read-only research token. Do not request a trading token.'},ensure_ascii=False)); return 2
if __name__=='__main__': sys.exit(main())
