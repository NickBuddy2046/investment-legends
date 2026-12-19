"""A transient Windows DPAPI record for the draft client only. No approval key."""
import ctypes
import json
import os
from pathlib import Path
import re
import tempfile
import time

LOCAL = 'http://127.0.0.1:18766'

class Blob(ctypes.Structure):
    _fields_ = [('length', ctypes.c_uint32), ('data', ctypes.c_void_p)]

def protect(data, *, decrypt=False):
    if os.name != 'nt':
        raise OSError('Local pairing requires native Windows')
    raw = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.addressof(raw))
    out = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(Blob)]
    fn.restype = ctypes.c_int
    # Current-user scope only, CRYPTPROTECT_UI_FORBIDDEN.
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(out.data, out.length)
    finally:
        free = ctypes.WinDLL('kernel32').LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(out.data)

def record():
    parent = Path(os.environ['LOCALAPPDATA']) / 'InvestmentLegends'
    if not parent.is_absolute() or parent.is_symlink():
        raise ValueError('Invalid local state directory')
    return parent / 'draft-session.dpapi'

def save(instance, token):
    path = record()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = protect(json.dumps({'session':instance,'draft':token,'until':time.time()+28800}).encode())
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name,path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)

def load():
    path = record()
    if path.is_symlink() or path.stat().st_size > 8192:
        raise ValueError('Invalid session file')
    obj = json.loads(protect(path.read_bytes(),decrypt=True))
    if (obj['until'] <= time.time() or not re.fullmatch(r'[A-Za-z0-9_-]{32}',obj['session'])
            or not re.fullmatch(r'[A-Za-z0-9_-]{43}',obj['draft'])):
        raise ValueError('Local session is expired or invalid')
    return obj['session'],obj['draft']

def clear(instance):
    try:
        if load()[0] == instance:
            record().unlink(missing_ok=True)
    except (OSError,ValueError,KeyError):
        # The in-memory session still stops. A stale record cannot start a new one.
        pass
