#!/usr/bin/env python3
"""Authenticated JSON bridge client. AI role: status, market, draft, receipt lookup.
No execution/approval API. Secrets only from approved environment or local desk UI.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import uuid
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
    def __init__(self, base, token, pairing_id=None):
        try: u=urlsplit(base)
        except ValueError: raise BridgeError('Invalid relay URL') from None
        if (not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/') or
            not (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1')))):
            raise BridgeError('Use an HTTPS origin (HTTP permitted only on loopback)')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}',token): raise BridgeError('Missing or invalid scoped token')
        self.base=base.rstrip('/'); self.token=token; self.pairing_id=pairing_id
        self.opener=build_opener(ProxyHandler({}),NoRedirect()) # No environment proxy or redirect credential forwarding.
    def call(self,method,path,data=None):
        if not path.startswith('/v1/') or path.startswith('//') or '?' in path or '#' in path: raise BridgeError('Invalid API path')
        raw=None if data is None else json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
        if raw is not None and len(raw)>192*1024: raise BridgeError('Request too large')
        headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/json','Accept':'application/json'}
        if self.pairing_id is not None:
            if not valid_pairing(self.pairing_id): raise BridgeError('Invalid pairing ID')
            headers['X-Legends-Pairing']=self.pairing_id
        req=Request(self.base+path,data=raw,method=method,headers=headers)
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


def valid_pairing(value):
    try:
        u=uuid.UUID(value); return u.version==4 and str(u)==value
    except (TypeError, ValueError, AttributeError): return False


def begin_pairing(client,symbol):
    """Desk only. Compare-and-set prevents stale pair requests from reopening a session."""
    state=client.call('GET','/v1/desk/pairing')
    if state.get('symbol')!=symbol or 'pairing_id' not in state: raise BridgeError('Relay symbol mismatch or old Relay; update both components')
    ident=str(uuid.uuid4())
    result=client.call('POST','/v1/desk/pair',{'pairing_id':ident,'previous_pairing_id':state['pairing_id'],'symbol':symbol})
    if result.get('pairing_id')!=ident or result.get('symbol')!=symbol: raise BridgeError('Pairing not confirmed')
    client.pairing_id=ident
    return ident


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


def get_client(read_only=False,execution=False):
    research=os.environ.get('LEGENDS_RESEARCH_TOKEN','')
    # Research-only specialists never fall back to draft-capable credentials.
    token=(os.environ.get('LEGENDS_AI_TOKEN','') if execution else research if read_only else research or os.environ.get('LEGENDS_AI_TOKEN',''))
    return Client(os.environ.get('LEGENDS_BRIDGE_URL',''),token)


def main(read_only=False):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['doctor','status','market'] if read_only else ['doctor','status','market','draft','receipt']); p.add_argument('argument',nargs='?'); p.add_argument('--pairing-id',help='ID from the market snapshot used for this user-approved draft; never auto-refresh for an old draft'); a=p.parse_args()
    try:
        c=get_client(read_only,a.action in ('draft','receipt'))
        if a.action=='doctor':
            if a.argument: raise BridgeError('Unexpected argument')
            r=doctor(c); print(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2)); return 0 if r['state']=='MARKET_READY' else 2
        if a.action in ('status','market'):
            if a.argument: raise BridgeError('Unexpected argument')
            r=c.call('GET','/v1/'+a.action)
        elif a.action=='draft':
            if not a.argument: raise BridgeError('Supply user-selected DEMO JSON file path')
            if not valid_pairing(a.pairing_id): raise BridgeError('Supply --pairing-id from the market snapshot reviewed with the user; do not reuse an old draft after re-pair')
            c.pairing_id=a.pairing_id
            f=Path(a.argument)
            if f.stat().st_size>16384: raise BridgeError('Draft too large')
            d=json.loads(f.read_text(encoding='utf-8-sig'),object_pairs_hook=_no_dups)
            if d.get('mode')!='DEMO' or d.get('intent')!='USER_SELECTED': raise BridgeError('DEMO, USER_SELECTED required')
            r=c.call('POST','/v1/proposals',d)
        else:
            if not a.argument or not re.fullmatch(r'[0-9a-f-]{36}',a.argument): raise BridgeError('Supply proposal UUID')
            r=c.call('GET','/v1/proposals/'+a.argument)
        print(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2)); return 0
    except (BridgeError,OSError,ValueError,AttributeError,TypeError) as e:
        if a.action=='doctor':
            print(json.dumps({'state':'CONFIG_OR_RESPONSE_ERROR','next_step':'Check AI environment variables and relay response. Never disclose tokens.'},ensure_ascii=False)); return 2
        print(json.dumps({'error':str(e) if isinstance(e,BridgeError) else 'Invalid local file or configuration'},ensure_ascii=False),file=sys.stderr); return 1


def _no_dups(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise BridgeError('Duplicate JSON key')
        d[k]=v
    return d
if __name__=='__main__': sys.exit(main())
