"""Non-interactive Windows setup for the immutable v7.4 RC9 release.
Run from an ordinary, non-elevated user's native Windows Python with -I -B.
No broker login, account inspection, permission changes, pairing or trading.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

TAG = 'v7.4-rc9.6.1'
ASSET = 'Investment-Legends-v7.4-RC9.6.1-One-Click-Installer.zip'
URL = f'https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/{ASSET}'
DIGEST = 'd624b12e1bd0868dfb52c21deba25e090627351228f9ff31b2d4fabfa7c845a8'
SIZE = 755165
HOSTS = ('codex', 'claude', 'hermes', 'openclaw')
CHECK = """import tkinter, MetaTrader5, waitress
from importlib.metadata import version
if version('MetaTrader5') != '5.0.6231' or version('waitress') != '3.0.2':
    raise RuntimeError('Unexpected dependency version')
"""


def plain(path):
    """Avoid writing through junctions/symlinks, including parent directories."""
    for p in [path, *path.parents]:
        try:
            st = p.lstat()
        except FileNotFoundError:
            continue
        if getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or stat.S_ISLNK(st.st_mode):
            raise ValueError(f'Unexpected link or reparse point: {p}')
    return path


def archive(local):
    if local:
        with local.open('rb') as f:
            data = f.read(SIZE + 1)
    else:
        with urllib.request.urlopen(URL, timeout=60) as f:
            if not f.geturl().startswith('https://'):
                raise ValueError('HTTPS required')
            data = f.read(SIZE + 1)
    if len(data) != SIZE or hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('ZIP verification failed. No code run from this archive.')
    return data


def deploy(data, base):
    parent = plain(base / 'apps')
    parent.mkdir(parents=True, exist_ok=True)
    dest = plain(parent / TAG)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if not dest.exists():
            stage = Path(tempfile.mkdtemp(prefix='stage-', dir=parent))
            try:
                z.extractall(stage)
                stage.rename(dest)
            finally:
                if stage.exists():
                    shutil.rmtree(stage)
        # Do not reuse modified app files or an injected local Python module.
        expected = set(z.namelist())
        for root, dirs, files in os.walk(dest):
            for name in dirs + files:
                p = plain(Path(root) / name)
                if p.is_file() and p.relative_to(dest).as_posix() not in expected:
                    if not (p.suffix == '.pyc' and p.parent.name == '__pycache__'):
                        raise ValueError(f'Unexpected file in app folder: {p}')
        for name in expected:
            p = plain(dest / name)
            if not p.is_file() or p.read_bytes() != z.read(name):
                raise ValueError(f'App conflict, original preserved: {p}')
    return dest


def host_target(args):
    target = args.target
    if target == 'auto':
        found = [h for h in HOSTS if shutil.which(h) or (Path.home() / ('.' + h)).is_dir()]
        if len(found) != 1:
            raise ValueError('Select the actual host with --target. Never install into every host.')
        target = found[0]
    if args.workspace and target != 'openbot':
        raise ValueError('--workspace requires --target openbot')
    if (target == 'generic') != bool(args.skills_dir):
        raise ValueError('Use --target generic with --skills-dir')
    for p in (args.workspace, args.skills_dir):
        if p and (not p.is_absolute() or '..' in p.parts or not plain(p).is_dir()):
            raise ValueError('Specify an existing absolute host directory')
    roots = [Path.home()/'.investment-legends'/'skills']
    if target in HOSTS:
        roots.append(Path.home()/('.agents' if target == 'codex' else '.' + target)/'skills')
    if args.workspace:
        roots.extend(args.workspace / n / 'skills' for n in ('.agents', '.claude'))
    if args.skills_dir:
        roots.append(args.skills_dir)
    for root in roots:
        plain(root)
        if root.is_dir():
            for p in root.glob('legends-*'):
                plain(p)
    return target


def install_skills(args, app, target, report):
    command = [sys.executable, '-I', '-B', '-X', 'utf8', str(app/'install.py'),
               '--target', target, '--json']
    if args.workspace:
        command.extend(['--workspace', str(args.workspace)])
    if args.skills_dir:
        command.extend(['--skills-dir', str(args.skills_dir)])
    for phase in ('install', 'verify'):
        report['phase'] = phase
        opts = ['--verify'] if phase == 'verify' else (['--upgrade'] if args.upgrade else [])
        r = subprocess.run(command + opts, cwd=app, stdout=subprocess.PIPE, encoding='utf-8',
                           stdin=subprocess.DEVNULL, timeout=120)
        if not r.stdout:
            raise ValueError('Skill installer failed. Check stderr.')
        result = json.loads(r.stdout)
        if r.returncode or not result.get('files_ok'):
            report['issues'] = [x.get('error') for x in result['results'] if x['status']=='ERROR']
            raise ValueError('Incomplete. Keep existing files and review conflicts.')
        if phase == 'install':
            report['upgraded'] = [x['path'] for x in result['results'] if x['status'].startswith('UPGRADED')]
    groups = {}
    for row in result['results']:
        if row['status'] != 'VERIFIED':
            raise ValueError('Skill verification incomplete')
        groups.setdefault(str(Path(row['path']).parent), []).append(row['skill'])
    if not groups or any(len(set(names)) != 6 for names in groups.values()):
        raise ValueError('Expected six verified skills in every destination')
    report.update(skills_verified=True, skill_folders=list(groups), skills=sorted(next(iter(groups.values()))),
                  notes=result['notes'], portable_only=target=='openbot' and not args.workspace)


def run_quiet(cmd, timeout=240):
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=sys.stderr, timeout=timeout).returncode


def dependencies(base):
    env = plain(base / 'mt5-venv')
    exe = plain(env / 'Scripts' / 'python.exe')
    check = [str(exe), '-I', '-B', '-c', CHECK]
    if env.exists():
        if not exe.is_file() or run_quiet(check):
            raise ValueError('Existing MT5 environment incompatible. Kept intact. Use the manual setup guide.')
        return exe
    # Fresh venv at its final path. Do not modify an existing environment.
    env.mkdir()
    try:
        if run_quiet([sys.executable, '-I', '-m', 'venv', str(env)]):
            raise ValueError('Cannot create private Python environment')
        if run_quiet([str(exe), '-I', '-m', 'pip', '--isolated', '--disable-pip-version-check',
                      'install', '--no-input', '--only-binary=:all:', '--index-url', 'https://pypi.org/simple',
                      'MetaTrader5==5.0.6231', 'waitress==3.0.2']) or run_quiet(check):
            raise ValueError('MT5 dependency install/import failed. Check PyPI access and Windows Python.')
        return exe
    except Exception:
        backup = env.with_name('mt5-venv-incomplete-' + str(time.time_ns()))
        env.rename(backup)
        raise


def open_desk(exe, app, classroom=False, demo_orders=False, workstation=False):
    # Launch the normal unpaired GUI. No action in the MT5 terminal.
    proc = subprocess.Popen([str(exe), '-E', '-s', '-B', str(app/'mt5'/('workstation.py' if workstation else 'demo_launcher.py' if demo_orders else 'classroom.py' if classroom else 'TradeDesk.py'))],
                            cwd=app, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        return proc.pid
    raise ValueError('Desk closed during launch. Use the launcher to diagnose.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target', choices=(*HOSTS, 'auto', 'generic', 'openbot'), default='auto')
    p.add_argument('--skills-dir', type=Path)
    p.add_argument('--workspace', type=Path)
    p.add_argument('--archive', type=Path, help='Optional verified offline RC9 ZIP')
    p.add_argument('--upgrade', action='store_true', help='Back up and update exact known previous versions')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--skills-only', action='store_true')
    mode.add_argument('--classroom', action='store_true', help='Open the Demo-only classroom preview panel')
    mode.add_argument('--demo-orders',action='store_true',help='Open Demo-only order desk, no automatic approval')
    mode.add_argument('--workstation',action='store_true',help='Open the MT5 workstation without enabling any account')
    mode.add_argument('--open', action='store_true', help='Launch the unpaired Desk after setup')
    args = p.parse_args()
    report = dict(ok=False, version=TAG, phase='preflight', skills_verified=False,
                  desk_dependencies_verified=False, host_runtime_verified=False, broker_tested=False)
    try:
        if (sys.platform != 'win32' or sys.implementation.name != 'cpython' or
                not (3,10) <= sys.version_info[:2] <= (3,14) or struct.calcsize('P') != 8 or
                sys.platform == 'win32' and 'arm' in sys.version.lower()):
            raise ValueError('Use native Windows x64 CPython 3.10-3.14')
        if not args.skills_only:
            import tkinter, venv, ensurepip
        base = Path(os.environ['LOCALAPPDATA'])/'InvestmentLegends'
        if not base.is_absolute():
            raise ValueError('LOCALAPPDATA must be absolute')
        target = report['target'] = host_target(args)
        report['phase'] = 'download'
        data = archive(args.archive)
        report['phase'] = 'deploy'
        app = deploy(data, base)
        install_skills(args, app, target, report)
        if not args.skills_only:
            report['phase'] = 'dependencies'
            exe = dependencies(base)
            report.update(desk_dependencies_verified=True, python=str(exe),
                          launcher=str(app/('MT5-Workspace-Windows.cmd' if args.workstation else 'Demo-Trading-Windows.cmd' if args.demo_orders else 'Classroom-Windows.cmd' if args.classroom else 'Connect-MT5-Windows.cmd')), classroom=args.classroom)
            if args.open or args.classroom or args.demo_orders or args.workstation:
                report['phase'] = 'open'
                report['desk_process'] = open_desk(exe, app, args.classroom, args.demo_orders, args.workstation)
        report.update(ok=True, phase='complete')
    except Exception as exc:
        report['error'] = str(exc)
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

