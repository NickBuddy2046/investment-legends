#!/usr/bin/env python3
"""Single-user HTTPS relay (TLS terminated by a trusted reverse proxy).
No broker API, no execution route. One Windows demo desk per deployment.
"""
import argparse
from contextlib import closing
from datetime import timedelta
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mt5'))
from trade_core import (TradeError, require, number, valid_symbol, parse_time,
                        no_duplicates, validate_ticket, utc_now, stamp)

MAX_BODY = 192 * 1024
FRAMES = {'M15': 96, 'H1': 120, 'H4': 120, 'D1': 120}
FINAL = {'DONE', 'PARTIAL', 'PLACED', 'UNKNOWN', 'REJECTED', 'BLOCKED', 'DECLINED'}
SNAP_KEYS = {'schema','source','symbol','captured_at','tick_at','tick_age_seconds',
             'fresh_at_capture','bid','ask','point','tick_size','bars','missing_or_short_frames','notice'}
BAR_KEYS = {'time','open','high','low','close','tick_volume','spread_points'}
RECEIPT_KEYS = {'proposal_id','state','retcode','price','volume'}

class Conflict(Exception): pass
class Missing(Exception): pass


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':'), sort_keys=True)


def parse(raw):
    try:
        return json.loads(raw, object_pairs_hook=no_duplicates,
                          parse_constant=lambda _: (_ for _ in ()).throw(TradeError('Non-finite JSON')))
    except (ValueError, UnicodeError, RecursionError):
        raise TradeError('Invalid JSON') from None


def id_valid(v):
    try:
        u=uuid.UUID(v)
        return u.version==4 and str(u)==v
    except (ValueError, TypeError, AttributeError): return False


def clean_snapshot(d, symbol, now):
    require(isinstance(d,dict) and set(d)==SNAP_KEYS, 'Invalid snapshot fields')
    require(d['schema']=='legends.mt5.snapshot.v1' and d['symbol']==symbol, 'Snapshot symbol/schema mismatch')
    captured,tick=parse_time(d['captured_at']),parse_time(d['tick_at'])
    require(-5 <= (now-captured).total_seconds() <= 90, 'Capture timestamp out of range')
    age=(captured-tick).total_seconds()
    require(age>=-5, 'Future tick')
    for k in ('bid','ask','point','tick_size'): number(d[k],k)
    require(d['bid']<=d['ask'], 'Invalid bid/ask')
    require(isinstance(d['bars'],dict) and set(d['bars'])==set(FRAMES), 'Invalid frames')
    bars={}; missing=[]
    for f, cap in FRAMES.items():
        rows=d['bars'][f]; require(isinstance(rows,list) and len(rows)<=cap, 'Invalid frame length')
        prev=None; out=[]
        for r in rows:
            require(isinstance(r,dict) and set(r)==BAR_KEYS, 'Invalid bar fields')
            t=parse_time(r['time']); require(t<=captured and (prev is None or t>prev), 'Unsorted/future bars'); prev=t
            for k in ('open','high','low','close'): number(r[k],k)
            require(r['low']<=min(r['open'],r['close'])<=max(r['open'],r['close'])<=r['high'], 'Invalid OHLC')
            for k in ('tick_volume','spread_points'):
                require(type(r[k]) is int and 0<=r[k]<=2**63-1, 'Invalid volume/spread')
            out.append(dict(r))
        bars[f]=out
        if len(rows)<cap: missing.append(f+': incomplete history')
    # Rebuild with server-owned notices; never forward arbitrary text or account fields.
    return {'schema':'legends.mt5.snapshot.v1','source':'paired Windows MT5 terminal; broker data, not independently verified',
            'symbol':symbol,'captured_at':stamp(captured),'tick_at':stamp(tick),'tick_age_seconds':round(age,3),
            'fresh_at_capture':0<=age<=15,'bid':d['bid'],'ask':d['ask'],'point':d['point'],'tick_size':d['tick_size'],
            'bars':bars,'missing_or_short_frames':missing,
            'notice':'Completed MT5 bars as reported by desk. Quote is not a fill. Recheck freshness before analysis.'}


def clean_receipt(d):
    require(isinstance(d,dict) and set(d)==RECEIPT_KEYS and id_valid(d['proposal_id']), 'Invalid receipt fields')
    require(isinstance(d['state'],str) and d['state'] in FINAL, 'Invalid state')
    require(d['retcode'] is None or (type(d['retcode']) is int and 0<=d['retcode']<=2**31-1), 'Invalid retcode')
    for k in ('price','volume'):
        if d[k] is not None: number(d[k], k, False)
    if d['state']=='DECLINED': require(all(d[k] is None for k in ('retcode','price','volume')), 'Decline cannot include broker data')
    if d['state']=='DONE': require(d['retcode']==10009 and d['price'] is not None and d['price']>0 and d['volume'] is not None and d['volume']>0, 'DONE requires broker result fields')
    return dict(d)

class Store:
    """One active, opaque pairing per ledger. Historical IDs are never deleted.

    The persisted server generation fences off stale handlers from a prior relay.
    Each write verifies the active pairing within the same SQLite transaction.
    Legacy drafts have NULL pairing and are history only, never actionable.
    """
    def __init__(self, path, symbol, now=utc_now, allow_reconfigure=False):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True); self.symbol=symbol; self.now=now; self.owner=None
        self.allow_reconfigure=allow_reconfigure
        require(valid_symbol(symbol),'Set exact broker symbol')
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('CREATE TABLE IF NOT EXISTS market (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, received TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, payload TEXT NOT NULL, expires TEXT NOT NULL, receipt TEXT, received TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), symbol TEXT NOT NULL)')
            c.execute('INSERT OR IGNORE INTO settings(id,symbol) VALUES (1,?)',(symbol,))
            for table,col in [('proposals','pairing_id'),('settings','pairing_id'),('settings','owner')]:
                if col not in {r[1] for r in c.execute('PRAGMA table_info('+table+')')}:
                    c.execute('ALTER TABLE '+table+' ADD COLUMN '+col+' TEXT')
            c.execute('CREATE TABLE IF NOT EXISTS pairings (id TEXT PRIMARY KEY, symbol TEXT NOT NULL, started TEXT NOT NULL, ended TEXT)')
            require(allow_reconfigure or c.execute('SELECT symbol FROM settings WHERE id=1').fetchone()[0]==symbol,'Database belongs to another symbol; use a new private instance')
    def db(self):
        c=sqlite3.connect(self.path,timeout=5); c.execute('PRAGMA synchronous=FULL'); return c
    def _active(self,c):
        symbol,pairing,owner=c.execute('SELECT symbol,pairing_id,owner FROM settings WHERE id=1').fetchone()
        require(symbol==self.symbol and (self.owner is None or owner==self.owner),'Relay generation superseded; reconnect')
        return pairing
    def _require_pair(self,c,pairing):
        require(id_valid(pairing) and self._active(c)==pairing,'Pairing missing, ended or changed; obtain a fresh market snapshot and user confirmation')
    def _end(self,c,pairing):
        if pairing is not None:
            c.execute('UPDATE pairings SET ended=COALESCE(ended,?) WHERE id=?',(stamp(self.now()),pairing))
        c.execute('UPDATE settings SET pairing_id=NULL WHERE id=1')
        c.execute('DELETE FROM market')
    def bind_server(self,owner):
        # Called only after the listening socket was successfully bound.
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            old_symbol,old_pair=c.execute('SELECT symbol,pairing_id FROM settings WHERE id=1').fetchone()
            require(self.allow_reconfigure or old_symbol==self.symbol,'Database belongs to another symbol')
            self._end(c,old_pair)
            c.execute('UPDATE settings SET symbol=?,owner=? WHERE id=1',(self.symbol,owner))
        self.owner=owner
    def pairing(self):
        with closing(self.db()) as c:
            c.execute('BEGIN')
            return {'pairing_id':self._active(c),'symbol':self.symbol}
    def pair(self,obj):
        require(isinstance(obj,dict) and set(obj)=={'pairing_id','previous_pairing_id','symbol'},'Invalid pairing fields')
        ident=obj['pairing_id']; prev=obj['previous_pairing_id']
        require(id_valid(ident) and (prev is None or id_valid(prev)) and obj['symbol']==self.symbol,'Invalid pairing identity or symbol')
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            if self._active(c)!=prev: raise Conflict('Pairing changed during setup; stop and re-pair manually')
            if c.execute('SELECT id FROM pairings WHERE id=?',(ident,)).fetchone(): raise Conflict('Pairing ID already used')
            self._end(c,prev)
            c.execute('INSERT INTO pairings VALUES (?,?,?,NULL)',(ident,self.symbol,stamp(self.now())))
            c.execute('UPDATE settings SET pairing_id=? WHERE id=1',(ident,))
        return {'pairing_id':ident,'symbol':self.symbol}
    def unpair(self,pairing):
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE'); self._require_pair(c,pairing); self._end(c,pairing)
        return {'ok':True}
    def close_session(self):
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            symbol,pairing,owner=c.execute('SELECT symbol,pairing_id,owner FROM settings WHERE id=1').fetchone()
            if symbol==self.symbol and owner==self.owner:
                self._end(c,pairing)
                c.execute('UPDATE settings SET owner=? WHERE id=1',('closed-'+str(uuid.uuid4()),))
    def publish(self, obj, pairing=None):
        now=self.now(); d=clean_snapshot(obj,self.symbol,now)
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE'); self._require_pair(c,pairing)
            row=c.execute('SELECT payload FROM market WHERE id=1').fetchone()
            if row and parse_time(json.loads(row[0])['captured_at'])>parse_time(d['captured_at']): raise Conflict('Older snapshot refused')
            c.execute('INSERT OR REPLACE INTO market VALUES (1,?,?)',(encode(d),stamp(now)))
        return {'ok':True,'received_at':stamp(now),'pairing_id':pairing}
    def _market(self,c,now):
        pairing=self._active(c)
        row=c.execute('SELECT payload,received FROM market WHERE id=1').fetchone() if pairing else None
        if not row: return {'symbol':self.symbol,'pairing_id':pairing,'desk_online':False,'usable_quote':False,'snapshot':None,'server_time':stamp(now)}
        d=json.loads(row[0]); age=(now-parse_time(d['tick_at'])).total_seconds(); cap=(now-parse_time(d['captured_at'])).total_seconds(); since=(now-parse_time(row[1])).total_seconds()
        online=0<=since<=45 and -5<=cap<=45
        return {'symbol':self.symbol,'pairing_id':pairing,'desk_online':online,'usable_quote':online and 0<=age<=15,
                'tick_age_seconds_now':round(age,3),'snapshot_age_seconds':round(cap,3),
                'received_at':row[1],'server_time':stamp(now),'snapshot':d}
    def market(self):
        with closing(self.db()) as c:
            c.execute('BEGIN'); return self._market(c,self.now())
    def status(self):
        out=self.market(); out.pop('snapshot'); return out
    def _row(self,row,now,active):
        if not row: raise Missing('Proposal not found')
        p=json.loads(row[0]); r=json.loads(row[2]) if row[2] else None; pairing=row[4]
        state=r['state'] if r else ('PAIRING_ENDED_NO_RECEIPT' if not pairing or pairing!=active else 'EXPIRED_NO_RECEIPT' if parse_time(p['expires_at'])<=now else 'AWAITING_LOCAL_APPROVAL')
        return {'proposal_id':p['proposal_id'],'pairing_id':pairing,'state':state,
                'ticket':p,'receipt':r,'receipt_received_at':row[3],
                'notice':'A draft is not an order. An ended pairing or expired draft without receipt is NOT proof of no fill. Verify MT5; never reuse the ID.'}
    def submit(self, obj, pairing=None):
        now=self.now(); p=validate_ticket(obj,now); require(p['symbol']==self.symbol,'Symbol not paired')
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE'); self._require_pair(c,pairing)
            row=c.execute('SELECT payload,expires,receipt,received,pairing_id FROM proposals WHERE id=?',(p['proposal_id'],)).fetchone()
            if row:
                if json.loads(row[0])!=p or row[4]!=pairing: raise Conflict('Proposal ID already used or belongs to an ended pairing')
                return self._row(row,now,pairing)
            require(self._market(c,now)['usable_quote'],'No fresh paired demo quote; desk offline or market closed')
            if c.execute('SELECT id FROM proposals WHERE pairing_id=? AND receipt IS NULL AND expires>? LIMIT 1',(pairing,stamp(now))).fetchone(): raise Conflict('A draft is already awaiting local approval')
            c.execute('INSERT INTO proposals(id,payload,expires,receipt,received,pairing_id) VALUES (?,?,?,NULL,NULL,?)',(p['proposal_id'],encode(p),stamp(parse_time(p['expires_at'])),pairing))
        return self.get(p['proposal_id'])
    def get(self,ident):
        require(id_valid(ident),'Invalid proposal ID')
        with closing(self.db()) as c:
            c.execute('BEGIN'); active=self._active(c)
            return self._row(c.execute('SELECT payload,expires,receipt,received,pairing_id FROM proposals WHERE id=?',(ident,)).fetchone(),self.now(),active)
    def inbox(self,pairing=None):
        now=self.now()
        with closing(self.db()) as c:
            c.execute('BEGIN'); self._require_pair(c,pairing)
            row=c.execute('SELECT payload FROM proposals WHERE pairing_id=? AND receipt IS NULL AND expires>? ORDER BY expires LIMIT 1',(pairing,stamp(now))).fetchone()
            return {'ticket':json.loads(row[0]) if row else None,'server_time':stamp(now),'pairing_id':pairing}
    def receipt(self,obj,pairing=None):
        r=clean_receipt(obj); ident=r['proposal_id']; now=self.now()
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE'); self._require_pair(c,pairing)
            row=c.execute('SELECT receipt FROM proposals WHERE id=?',(ident,)).fetchone()
            if not row: raise Missing('Proposal not found')
            # Allow a genuine late receipt for a historical ID; never re-activate it.
            if row[0]:
                if json.loads(row[0])!=r: raise Conflict('Receipt immutable; inspect local journal')
            else: c.execute('UPDATE proposals SET receipt=?,received=? WHERE id=?',(encode(r),stamp(now),ident))
        return self.get(ident)

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,store,ai_token,desk_token,research_token=None):
        tokens={'ai':ai_token,'desk':desk_token}
        if research_token is not None: tokens['research']=research_token
        for t in tokens.values(): require(isinstance(t,str) and re.fullmatch(r'[A-Za-z0-9_-]{43,128}',t),'Generate independent strong tokens')
        require(len(set(tokens.values()))==len(tokens),'Separate scoped tokens required')
        self.store=store; self.tokens=tokens; self.instance_id=str(uuid.uuid4()); self.rate={}; self.rate_lock=threading.Lock()
        self.workers=threading.BoundedSemaphore(32)
        super().__init__(address,Handler)
        try: self.store.bind_server(self.instance_id)
        except BaseException:
            self.server_close(); raise
    def process_request(self,request,address):
        # Bound the number of simultaneous HTTP handlers, including unauthenticated peers.
        if not self.workers.acquire(blocking=False):
            self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException:
            self.workers.release(); raise
    def process_request_thread(self,request,address):
        try: super().process_request_thread(request,address)
        finally: self.workers.release()
    def allowed(self,role):
        now=time.monotonic()
        with self.rate_lock:
            s,count=self.rate.get(role,(now,0))
            if now-s>=60: s,count=now,0
            self.rate[role]=(s,count+1); return count<120

class Handler(BaseHTTPRequestHandler):
    server_version='LegendsRelay/1'; sys_version=''
    def setup(self):
        super().setup(); self.connection.settimeout(10)
    def log_message(self,*args): pass  # No paths, bodies or authorization headers in logs.
    def response(self,status,obj):
        body=encode(obj).encode('utf-8'); self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Connection','close')
        self.end_headers(); self.wfile.write(body); self.close_connection=True
    def body(self):
        require(self.headers.get('Content-Type','').split(';')[0].strip()=='application/json','JSON required')
        require(not self.headers.get('Transfer-Encoding'),'Chunked requests not supported')
        lengths=self.headers.get_all('Content-Length') or []
        require(len(lengths)==1 and lengths[0].isdigit(),'Content-Length required')
        n=int(lengths[0]); require(0<n<=MAX_BODY,'Body size limit')
        raw=self.rfile.read(n); require(len(raw)==n,'Incomplete body'); return parse(raw)
    def dispatch(self,method):
        if self.path=='/healthz' and method=='GET': return self.response(200,{'ok':True,'version':'7.0-rc2','instance_id':self.server.instance_id})
        auth=self.headers.get_all('Authorization') or []
        role=next((k for k,v in self.server.tokens.items() if len(auth)==1 and hmac.compare_digest(auth[0].encode('utf-8'),('Bearer '+v).encode('utf-8'))),None)
        if not role: return self.response(401,{'error':'Unauthorized'})
        if not self.server.allowed(role): return self.response(429,{'error':'Rate limited; wait'})
        s=self.server.store; path=self.path
        headers=self.headers.get_all('X-Legends-Pairing') or []
        pairing=headers[0] if len(headers)==1 else None
        try:
            if role=='research':
                if method=='GET' and path=='/v1/market': out=s.market()
                elif method=='GET' and path=='/v1/status': out=s.status()
                else: return self.response(403,{'error':'Research role is read-only'})
            elif role=='ai':
                if method=='GET' and path=='/v1/market': out=s.market()
                elif method=='GET' and path=='/v1/status': out=s.status()
                elif method=='POST' and path=='/v1/proposals': out=s.submit(self.body(),pairing)
                elif method=='GET' and re.fullmatch(r'/v1/proposals/[0-9a-f-]{36}',path): out=s.get(path.rsplit('/',1)[1])
                else: return self.response(403,{'error':'Operation not permitted for AI role'})
            else:
                if method=='GET' and path=='/v1/desk/pairing': out=s.pairing()
                elif method=='POST' and path=='/v1/desk/pair': out=s.pair(self.body())
                elif method=='POST' and path=='/v1/desk/unpair': out=s.unpair(pairing)
                elif method=='POST' and path=='/v1/desk/snapshot': out=s.publish(self.body(),pairing)
                elif method=='GET' and path=='/v1/desk/inbox': out=s.inbox(pairing)
                elif method=='POST' and path=='/v1/desk/receipt': out=s.receipt(self.body(),pairing)
                else: return self.response(403,{'error':'Operation not permitted for desk role'})
            return self.response(200,out)
        except TradeError as e: return self.response(400,{'error':str(e)})
        except Conflict as e: return self.response(409,{'error':str(e)})
        except Missing as e: return self.response(404,{'error':str(e)})
        except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError, KeyError): return self.response(503,{'error':'Relay temporarily unavailable or invalid input; no order sent by relay'})
    def do_GET(self): self.dispatch('GET')
    def do_POST(self): self.dispatch('POST')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=int(os.environ.get('PORT','8765'))); p.add_argument('--behind-https-proxy',action='store_true'); a=p.parse_args()
    try:
        require(a.host in ('127.0.0.1','localhost') or a.behind_https_proxy,'Non-loopback requires trusted HTTPS termination and blocked direct access')
        s=Store(os.environ.get('LEGENDS_DB','bridge-state/relay.sqlite3'),os.environ.get('LEGENDS_SYMBOL',''))
        server=Server((a.host,a.port),s,os.environ.get('LEGENDS_AI_TOKEN',''),os.environ.get('LEGENDS_DESK_TOKEN',''),os.environ.get('LEGENDS_RESEARCH_TOKEN') or None)
    except (TradeError,OSError,sqlite3.Error) as e: print('Setup error:',e,file=sys.stderr); return 1
    print('Legends Relay ready. No broker connection or order execution route.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.store.close_session(); server.server_close()
    return 0
if __name__=='__main__': sys.exit(main())
