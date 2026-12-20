#!/usr/bin/env python3
"""Install local, portable skills. No network, no credential/config mutation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
VERSION = '7.4-rc9'
SKILLS = ('legends-buffett', 'legends-livermore', 'legends-dalio', 'legends-simons', 'legends-council', 'legends-execution')
LOCAL = ('codex', 'claude', 'hermes', 'openclaw')
TARGETS = ('auto', 'all-local', 'portable', *LOCAL, 'openbot', 'zo', 'generic')

class InstallError(Exception):
    pass

def files_hash(directory):
    result = {}
    for base, dirs, names in os.walk(directory, followlinks=False):
        p = Path(base)
        for name in dirs + names:
            if (p / name).is_symlink():
                raise InstallError(f'Symlink not supported: {p / name}')
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for name in names:
            f = p / name
            if name.endswith('.pyc') or name == '.DS_Store':
                continue
            if not f.is_file():
                raise InstallError(f'Not a regular file: {f}')
            result[f.relative_to(directory).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return result

def verify_source(root=ROOT):
    manifest = json.loads((root/'install-manifest.json').read_text(encoding='utf-8'))
    if manifest['version'] != VERSION or set(manifest['skills']) != set(SKILLS):
        raise InstallError('Manifest version or role list mismatch')
    for slug in SKILLS:
        d = root/'skills'/slug
        if d.is_symlink() or not (d/'SKILL.md').is_file() or files_hash(d) != manifest['skills'][slug]:
            raise InstallError(f'Source hash mismatch: {slug}. Re-download the original ZIP.')
    return manifest

def roots_for(targets, home, workspace=None, generic=None, detect=True):
    paths = {'portable': home/'.investment-legends'/'skills', 'codex': home/'.agents'/'skills',
             'claude': home/'.claude'/'skills', 'hermes': home/'.hermes'/'skills',
             'openclaw': home/'.openclaw'/'skills'}
    # Portable is always populated; OpenBot CLI can use -s, or explicit workspace.
    selected = {'portable'}
    messages = []
    for t in targets:
        if t == 'auto':
            for host, command, config in [('codex','codex','.codex'), ('claude','claude','.claude'),
                    ('hermes','hermes','.hermes'), ('openclaw','openclaw','.openclaw')]:
                if detect and (shutil.which(command) or (home/config).is_dir() or paths[host].is_dir()):
                    selected.add(host)
            if detect and shutil.which('openbot'):
                messages.append('OpenBot CLI detected: use the portable path with openbot -s (see README).')
            if len(selected) == 1:
                messages.append('No local host confirmed. Portable copy only; select an explicit target or follow the cloud guide.')
        elif t == 'all-local':
            selected.update(LOCAL)
        elif t == 'openbot':
            if workspace:
                if not workspace.is_dir():
                    raise InstallError('OpenBot workspace must already exist.')
                paths['openbot-agents'] = workspace/'.agents'/'skills'
                paths['openbot-claude'] = workspace/'.claude'/'skills'
                selected.update(('openbot-agents','openbot-claude'))
                messages.append('OpenBot workspace folders prepared; verify that your OpenBot edition scans them. CLI -s remains available.')
            else:
                messages.append('OpenBot portable copy: start CLI with -s; desktop workspace needs --workspace.')
        elif t == 'zo':
            if not workspace or not workspace.is_dir():
                raise InstallError('Zo requires --workspace pointing to the verified actual Zo workspace root (not your local computer).')
            paths['zo'] = workspace/'Skills'; selected.add('zo')
            messages.append('Zo legacy workspace Skills layout prepared; verify via Zo skill list. Current Zo Cloud may use a different workflow.')
        elif t == 'generic':
            if not generic:
                raise InstallError('Generic target needs --skills-dir for a confirmed skill load path.')
            paths[t] = generic; selected.add(t)
        else:
            selected.add(t)
    # Deduplicate destination paths, without following a symlink in the last component.
    destinations = {}
    for t in sorted(selected):
        p = paths[t].absolute()
        destinations.setdefault(p, []).append(t)
    return destinations, messages

def install_one(src, dest, expected, verify=False, upgrade_hash=None, upgrade_candidates=None):
    if dest.is_symlink():
        raise InstallError(f'Refusing to overwrite symlink: {dest}')
    upgrade = False
    previous_label = None
    previous_hash = None
    candidates = dict(upgrade_candidates or {})
    if upgrade_hash is not None: candidates['v5'] = upgrade_hash
    if dest.exists():
        hashes = files_hash(dest) if dest.is_dir() else None
        if hashes == expected:
            return 'VERIFIED' if verify else 'ALREADY INSTALLED'
        matches = [label for label,h in candidates.items() if hashes == h]
        if not verify and matches:
            upgrade = True; previous_label=matches[0]; previous_hash=candidates[previous_label]
        else:
            raise InstallError(f'CONFLICT: {dest}. Existing files kept unchanged. Use --upgrade for exact unmodified v5/v6/v7 RC1/RC2 or v7.1 RC1/RC2/RC3 or v7.2/v7.3/v7.4 RC1, otherwise back up manually.')
    if verify:
        raise InstallError(f'MISSING: {dest}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.legends-stage-', dir=dest.parent))
    try:
        shutil.copytree(src, staging/'skill', ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store'))
        if files_hash(staging/'skill') != expected:
            raise InstallError(f'Copy verification failed: {dest}')
        if upgrade:
            if not dest.is_dir() or dest.is_symlink() or files_hash(dest) != previous_hash:
                raise InstallError(f'Destination changed during upgrade: {dest}')
            # Keep prior exact version outside the scanned skill directory.
            backup_dir = dest.parent.parent / ('investment-legends-'+previous_label+'-backups')
            backup_dir.mkdir(parents=True,exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix=dest.name+'-',dir=backup_dir))/'skill'
            dest.rename(backup)
            try:
                if dest.exists() or dest.is_symlink(): raise InstallError('Destination appeared during upgrade')
                (staging/'skill').rename(dest)
            except Exception:
                if not dest.exists() and not dest.is_symlink(): backup.rename(dest)
                raise
        else:
            if dest.exists() or dest.is_symlink():
                raise InstallError(f'Destination appeared during copy: {dest}')
            (staging/'skill').rename(dest)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return f'UPGRADED ({previous_label} backup retained)' if upgrade else 'INSTALLED'

def run(targets, home, workspace=None, generic=None, verify=False, detect=True, root=ROOT, upgrade_v5=False, upgrade_v6=False, upgrade_v7=False):
    manifest = verify_source(root)
    old = {}
    for label,enabled in [('v5',upgrade_v5),('v6',upgrade_v6),('v7',upgrade_v7),('v7rc2',upgrade_v7),('v71rc1',upgrade_v7),('v71rc2',upgrade_v7),('v71rc3',upgrade_v7),('v72rc1',upgrade_v7),('v73rc1',upgrade_v7),('v74rc1',upgrade_v7),('v74rc2',upgrade_v7),('v74rc3',upgrade_v7),('v74rc4',upgrade_v7),('v74rc5',upgrade_v7),('v74rc6',upgrade_v7),('v74rc7',upgrade_v7),('v74rc8',upgrade_v7)]:
        if enabled and not verify: old[label]=json.loads((root/'github'/f'{label}-install-manifest.json').read_text(encoding='utf-8'))['skills']
    destinations, messages = roots_for(targets, home, workspace, generic, detect)
    rows = []
    for path, names in destinations.items():
        for slug in SKILLS:
            dest = path/slug
            try:
                state = install_one(root/'skills'/slug, dest, manifest['skills'][slug], verify, upgrade_candidates={label:m[slug] for label,m in old.items()})
                rows.append({'target': ','.join(names), 'skill': slug, 'status': state, 'path': str(dest)})
            except (OSError, InstallError) as e:
                rows.append({'target': ','.join(names), 'skill': slug, 'status': 'ERROR', 'path': str(dest), 'error': str(e)})
    return rows, messages

def main():
    p = argparse.ArgumentParser(description='Investment Legends v7.4 RC9 offline skill installer')
    p.add_argument('--target', choices=TARGETS, action='append', help='Repeat to install multiple targets.')
    p.add_argument('--workspace', type=Path, help='Verified existing OpenBot or legacy Zo workspace root.')
    p.add_argument('--skills-dir', type=Path, help='Confirmed skill folder for generic host.')
    p.add_argument('--upgrade-v5', action='store_true', help='Replace only exact unmodified v5 RC1 with backup retained.')
    p.add_argument('--upgrade-v6', action='store_true', help='Replace only exact unmodified v6 RC1 with backup retained.')
    p.add_argument('--upgrade-v7', action='store_true', help='Replace only exact unmodified v7 RC1 with backup retained.')
    p.add_argument('--upgrade', action='store_true', help='Allow upgrades of exact unmodified v5, v6 or v7 RC1 with backups.')
    p.add_argument('--verify', action='store_true', help='Check exact files, no writes.')
    p.add_argument('--interactive', action='store_true')
    p.add_argument('--json', action='store_true', help='Output machine-readable installation report.')
    args=p.parse_args()
    targets = args.target or ['auto']
    if args.interactive and not args.target:
        print('Investment Legends v7.4 RC9\nSix skills: four masters, council, MT5 operator.\n')
        print('1. Auto-detect installed local agents (default)\n2. All local: Codex / Claude Code / Hermes / OpenClaw\n3. Codex\n4. Claude Code\n5. Hermes\n6. OpenClaw\n7. OpenBot (CLI or existing workspace)\n8. Portable only / cloud upload\n9. Cancel')
        choice=input('Select [1-9]: ').strip() or '1'
        options={'1':'auto','2':'all-local','3':'codex','4':'claude','5':'hermes','6':'openclaw','7':'openbot','8':'portable'}
        if choice not in options:
            print('Cancelled. No files changed.'); return 1
        targets=[options[choice]]
        if not (args.upgrade or args.upgrade_v5 or args.upgrade_v6 or args.upgrade_v7 or args.verify):
            args.upgrade=input('Upgrade exact unmodified v5/v6/v7 RC1/RC2 or v7.1 RC1/RC2/RC3 or v7.2/v7.3/v7.4 RC1 (with backup) if found? [y/N]: ').strip().lower()=='y'
        if choice=='7' and not args.workspace:
            path=input('Existing OpenBot workspace root (leave blank for CLI -s portable mode): ').strip().strip('"')
            if path: args.workspace=Path(path)
    try:
        rows,messages=run(targets,Path.home(),args.workspace.absolute() if args.workspace else None,
                          args.skills_dir.absolute() if args.skills_dir else None,args.verify,upgrade_v5=args.upgrade_v5 or args.upgrade,upgrade_v6=args.upgrade_v6 or args.upgrade,upgrade_v7=args.upgrade_v7 or args.upgrade)
    except (OSError, ValueError, KeyError, InstallError) as e:
        print(f'ERROR: {e}',file=sys.stderr); return 1
    success=all(r['status']!='ERROR' for r in rows)
    report={'version':VERSION,'files_ok':success,'host_runtime_verified':False,'results':rows,'notes':messages}
    if args.json:
        print(json.dumps(report,ensure_ascii=False,indent=2))
    else:
        for row in rows:
            print(f"{row['status']:17} {row['target']:18} {row['skill']}: {row.get('error',row['path'])}")
        for msg in messages: print('NOTE:',msg)
        print('\nFile installation check:', 'OK' if success else 'INCOMPLETE')
        print('Restart your AI and ask it to list the six skills. File copy does NOT prove host activation.')
        print('For the optional MT5 desk (default Demo): run Connect-MT5-Windows.cmd on the MT5 Windows PC.')
    return 0 if success else 1

if __name__=='__main__':
    if sys.version_info < (3,9):
        print('Python 3.9+ required.'); sys.exit(1)
    sys.exit(main())
