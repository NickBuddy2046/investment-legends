"""Human-operated personal relay and optional temporary Cloudflare test tunnel.
Only local loopback listens. No MT5 dependency or remote approval/execute route.
"""
import json
import hashlib
from contextlib import closing
import hmac
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from urllib.request import Request

from client import Client, BridgeError
from relay import Store, Server, TradeError, require, valid_symbol

STATE=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'InvestmentLegends'/'relay'
TOKEN_KEYS=('ai_token','desk_token','research_token')
TOKEN_RE=re.compile(r'[A-Za-z0-9_-]{43,128}\Z')
QUICK_URL=re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com(?=\s|\||$)')


def validate_config(d,symbol):
    require(isinstance(d,dict) and set(d)=={'symbol',*TOKEN_KEYS,'binding_key','binding'},'Invalid personal relay config')
    require(valid_symbol(symbol) and d['symbol']==symbol,'Personal relay belongs to another exact symbol; use explicit switch')
    require(all(isinstance(d[k],str) and TOKEN_RE.fullmatch(d[k]) for k in (*TOKEN_KEYS,'binding_key')),'Invalid scoped tokens')
    require(len({d[k] for k in (*TOKEN_KEYS,'binding_key')})==4,'Tokens must be independent')
    require(d['binding'] is None or (isinstance(d['binding'],str) and re.fullmatch('[a-f0-9]{64}',d['binding'])),'Invalid local binding')
    return d


def atomic_replace(path,d):
    fd,name=tempfile.mkstemp(prefix='.legends-config-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(d,f); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)


def binding_hash(key,identity):
    # Local config only: no account, server or terminal path sent to relay API.
    return hmac.new(key.encode('ascii'),json.dumps(identity,ensure_ascii=False,separators=(',',':')).encode('utf-8'),hashlib.sha256).hexdigest()


def load_config(state,symbol,identity=None,allow_switch=False,write=True):
    state=Path(state); require(valid_symbol(symbol),'Select the exact broker symbol')
    state.mkdir(parents=True,exist_ok=True)
    path=state/'private-config.json'; require(not path.is_symlink(),'Refusing symlink config')
    if path.exists():
        require(path.is_file() and path.stat().st_size<16384,'Invalid personal relay config')
        original=json.loads(path.read_text(encoding='utf-8')); d=dict(original) if isinstance(original,dict) else original
        require(isinstance(d,dict),'Invalid personal relay config')
        if set(d)=={'symbol','ai_token','desk_token'}: d['research_token']=secrets.token_urlsafe(32)
        if set(d)=={'symbol',*TOKEN_KEYS}: d.update(binding_key=secrets.token_urlsafe(32),binding=None)
        validate_config(d,d.get('symbol'))
        # A legacy config has no proven account binding: the first explicit UI pairing rotates its tokens.
        require(identity is not None or d['binding'] is None,'This relay is bound to a local account; start from Trade Desk')
        changed=d['symbol']!=symbol or (identity is not None and d['binding']!=binding_hash(d['binding_key'],identity))
        if changed:
            require(allow_switch,'Pairing differs; use explicit account / symbol switch')
            d.update({k:secrets.token_urlsafe(32) for k in TOKEN_KEYS}); d['symbol']=symbol
            d['binding']=binding_hash(d['binding_key'],identity) if identity is not None else None
    else:
        original=None
        d={'symbol':symbol,**{k:secrets.token_urlsafe(32) for k in (*TOKEN_KEYS,'binding_key')},'binding':None}
        if identity is not None: d['binding']=binding_hash(d['binding_key'],identity)
    validate_config(d,symbol)
    if write and d!=original: atomic_replace(path,d)
    return d


class ManagedRelay:
    def __init__(self,state=STATE,port=8765):
        self.state=Path(state); self.port=port; self.server=None; self.thread=None; self.config=None
    @property
    def url(self):
        require(self.server is not None,'Local relay is not running'); return f'http://127.0.0.1:{self.server.server_port}'
    def start(self,symbol,identity=None,allow_switch=False):
        require(self.server is None,'Local relay is already running')
        cfg=load_config(self.state,symbol,identity,allow_switch,write=False)
        db=self.state/'relay.sqlite3'; require(not db.is_symlink(),'Refusing symlink database')
        store=Store(db,symbol,allow_reconfigure=allow_switch)
        # Server binds first, then atomically closes the previous pairing and switches the DB symbol.
        server=Server(('127.0.0.1',self.port),store,cfg['ai_token'],cfg['desk_token'],cfg['research_token'])
        try:
            atomic_replace(self.state/'private-config.json',cfg)
            t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.1},daemon=True)
            t.start()
        except BaseException:
            server.server_close(); raise
        self.server=server; self.thread=t; self.config=cfg
        return self.url
    def stop(self):
        server=self.server; t=self.thread; self.server=None; self.thread=None; self.config=None
        if server is not None:
            try: server.store.close_session()
            finally:
                server.shutdown(); server.server_close()
                if t is not None: t.join(timeout=2)

    def rotate(self,symbol,identity=None):
        require(self.server is None,'Stop local relay before rotating')
        path=self.state/'private-config.json'
        d=load_config(self.state,symbol,identity,allow_switch=True,write=False)
        new={**d,**{k:secrets.token_urlsafe(32) for k in TOKEN_KEYS}}
        validate_config(new,symbol)
        with socket.socket() as probe:
            probe.bind(('127.0.0.1',self.port))
            # End the previous session on disk even if the old process was interrupted.
            db=self.state/'relay.sqlite3'
            require(not db.is_symlink(),'Refusing symlink database')
            if db.exists():
                # Use the saved prior symbol; the next explicit start switches it.
                import sqlite3
                with closing(sqlite3.connect(db)) as c: prior=c.execute('SELECT symbol FROM settings WHERE id=1').fetchone()[0]
                Store(db,prior).bind_server('revoked-'+secrets.token_hex(16))
            atomic_replace(path,new)


def verify_origin(base,instance_id,token,symbol):
    """Require correct public instance ID before sending scoped token to chosen origin.
    This prevents accidental cross-pairing, not malicious reverse-proxy impersonation.
    """
    c=Client(base,token)
    if not c.base.startswith('https://'): raise BridgeError('Remote pairing requires a verified HTTPS origin')
    try:
        with c.opener.open(Request(c.base+'/healthz',headers={'Accept':'application/json'}),timeout=5) as r:
            raw=r.read(4097)
        if len(raw)>4096: raise BridgeError('Health response too large')
        d=json.loads(raw)
        if not isinstance(d,dict) or d.get('ok') is not True or d.get('instance_id')!=instance_id: raise BridgeError('HTTPS origin does not point to this personal relay')
        result=c.call('GET','/v1/status')
        if result.get('symbol')!=symbol: raise BridgeError('Paired symbol mismatch')
        return c.base
    except (OSError,ValueError,TypeError,AttributeError) as e:
        raise BridgeError('Cannot verify HTTPS origin; check hostname, tunnel, DNS and TLS') from None


class QuickTunnel:
    """Optional development tunnel. Caller must explicitly consent first.
    No account/token required by cloudflared; no inbound firewall changes. Not for production.
    """
    def __init__(self,exe=None): self.exe=exe; self.process=None; self.reader=None; self.events=queue.Queue(); self.url=None
    def start(self,local_url):
        require(re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',local_url) is not None,'Quick Tunnel only accepts local relay')
        require(self.process is None,'Tunnel already started')
        exe=self.exe or shutil.which('cloudflared')
        require(exe is not None,'cloudflared not installed. Use Install-Cloudflare-Windows.cmd or official Cloudflare download, then reopen.')
        # Official executable supplied by user / PATH. No shell, downloads or credentials.
        self.events=queue.Queue(); self.url=None
        p=subprocess.Popen([str(exe),'tunnel','--url',local_url,'--no-autoupdate'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        self.process=p
        events=self.events
        def read():
            try:
                for line in p.stdout:
                    m=QUICK_URL.search(line)
                    if m: events.put(('url',m.group(0)))
                events.put(('exit',p.wait()))
            finally:
                if p.stdout: p.stdout.close()
        self.reader=threading.Thread(target=read,daemon=True); self.reader.start()
    def wait_url(self,timeout=45):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try: kind,value=self.events.get(timeout=max(.01,min(.3,deadline-time.monotonic())))
            except queue.Empty:
                if self.process is None or self.process.poll() is not None: break
                continue
            if kind=='url': self.url=value; return value
            if kind=='exit': break
        raise BridgeError('Temporary tunnel did not return a URL. Check cloudflared/network/config; no remote connection confirmed.')
    def stop(self):
        p=self.process; self.process=None; self.url=None
        if p is not None:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=3)
                except subprocess.TimeoutExpired: p.kill(); p.wait(timeout=3)
            if self.reader: self.reader.join(timeout=1)
        self.reader=None
