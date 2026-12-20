"""Read-only diagnostics. Never initialize MT5 or open a network connection."""
import importlib
from importlib.metadata import version
import struct
import sys
from discovery import running_terminals
from guidance import explain,issue


def environment():
    checks=['四大天王    /    7.4 RC9    ·    本機環境檢查']
    ok=(3,10)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8 and sys.platform=='win32'
    checks.append('Python    '+('符合 Windows x64 要求' if ok else '請安裝 Windows x64 Python 3.10–3.14'))
    for name,pinned in [('tkinter',None),('MetaTrader5','5.0.6231'),('waitress','3.0.2')]:
        try:
            importlib.import_module(name)
            fits=not pinned or version(name)==pinned
        except Exception:
            fits=False
        checks.append(name+'    '+('版本符合' if pinned and fits else '可以載入' if fits else
                      '請修復 Python 的 Tk 組件' if not pinned else '請用 Classroom-Windows.cmd 設定 '+pinned))
    n=len(running_terminals())
    checks.append('MT5    '+('未偵測到，請開啟專用 Demo' if not n else
                            '已偵測到單一終端' if n==1 else '多個終端，請核對正確路徑'))
    checks.append('未連接帳戶。請在啟用合約後按「連線檢查」核對行情及插件。')
    return '\n\n'.join(checks)


def session(g):
    if not g:
        return '請先掃描並啟用合約。'
    with g.lock:
        q=g.quick
        result=['課堂 Demo' if q.classroom else q.b.mode]
        try:
            q.market()
            result.append('已核對終端、帳戶、合約、M15、報價時間及點差。')
        except Exception as e:
            result.append(explain(issue(e)))
        try:
            q.journal.check_clear()
            result.append('本機送單紀錄沒有未解決狀態。')
        except Exception as e:
            result.append(explain(issue(e)))
        result.append('MCP    '+('已收到掃描端請求' if 'chair' in g.seen else
                                 '未收到主持憑證請求，請核對同機 Server、端點及授權' if g.token else '未啟用'))
        if g.ballot:
            if 'trader' in g.seats:
                result.append('首席投資官    '+('已連線' if 'chair' in g.seen else '未連線')+
                              '    首席交易官    '+('已連線' if 'trader' in g.seen else '未連線'))
            result.append('本次配對曾連線的研究席位    '+('、'.join(sorted(g.seen-{'chair','trader'})) or '無'))
            result.append('本輪已投票    '+('、'.join(g.ballot.votes) or '無'))
        if q.log_failed:
            result.append('覆盤寫入失敗，請檢查本機磁碟及權限。')
        result.append('只反映本次檢查及曾收到的憑證，不保證持續連線或成交。')
        return '\n\n'.join(result)


if __name__=='__main__':
    info=environment()
    try:
        import tkinter as tk
        from tkinter import messagebox
        root=tk.Tk()
        root.withdraw()
        messagebox.showinfo('課前自檢',info,parent=root)
        root.destroy()
    except Exception:
        print(info)
        sys.exit(2)
