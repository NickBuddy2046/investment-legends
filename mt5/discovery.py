"""Local-only discovery; no automatic login or account switching."""
import os
from pathlib import Path
import subprocess


def running_terminals():
    if os.name!='nt': return []
    try:
        # Only executable paths, not command lines or account data.
        r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
            "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path"],
            capture_output=True,encoding='utf-8',errors='replace',timeout=6,check=False)
        if r.returncode!=0: return []
        paths={}
        for line in r.stdout.splitlines():
            p=Path(line.strip())
            if p.name.lower()=='terminal64.exe' and p.is_absolute() and p.is_file(): paths[str(p).casefold()]=str(p)
        return sorted(paths.values(),key=str.casefold)
    except (OSError,subprocess.SubprocessError): return []


def visible_gold_symbols(api):
    # Only Market Watch items. Never guess suffix or change visibility for user.
    items=api.symbols_get()
    if items is None: return []
    out=set()
    for item in items:
        name=getattr(item,'name','')
        if isinstance(name,str) and getattr(item,'visible',False) and ('XAU' in name.upper() or 'GOLD' in name.upper()): out.add(name)
    return sorted(out,key=str.casefold)
