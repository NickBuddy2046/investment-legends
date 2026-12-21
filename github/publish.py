#!/usr/bin/env python3
"""Owner-operated GitHub publication. Create a separate repo or explicitly upgrade exact v6/v7 RC1.
Never changes an unrelated repository or visibility of an existing one.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
TAG='v7.4-rc9.5.1'; ASSET='Investment-Legends-v7.4-RC9.5.1-One-Click-Installer.zip'
PREVIOUS_MANIFEST_SHA='3cdde34389150e158340fc0f549604d4d4b40220b8ad3baa585e20308712311d'


RC1_MANIFEST_SHA='8eea2f6199a6c33e398bbda94ad2c29dda31291c06a6c219f870d8115d223720'

def command(args,cwd=None,capture=False):
    return subprocess.run(args,cwd=cwd,check=True,text=True,stdout=subprocess.PIPE if capture else None).stdout


def sha256(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_paths(root):
    root=Path(root).resolve(); lines=(root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines(); seen=set(); out=[]
    for line in lines:
        m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line)
        if not m: raise ValueError('Malformed SHA256 manifest')
        digest,name=m.groups(); path=PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or name in seen or name=='SHA256SUMS.txt': raise ValueError('Unsafe or duplicate path')
        if any(x in ('.git','__pycache__','dist','bridge-state','private-config.json','mt5-venv','.venv') or (x.startswith('.env') and x!='.env.example') or x.endswith(('.sqlite3','.sqlite','.db','.key','.pem','.pyc')) for x in path.parts): raise ValueError('Secret or local state path refused')
        f=root.joinpath(*path.parts)
        if not f.is_file() or any(x.is_symlink() for x in (f,*[q for q in f.parents if q!=root and root in q.parents])) or sha256(f)!=digest: raise ValueError('Checksum mismatch: '+name)
        seen.add(name); out.append(f.relative_to(root))
    if not {'README.md','install.py','bridge/relay.py'}<=seen: raise ValueError('Incomplete package')
    return sorted(out)+[Path('SHA256SUMS.txt')]


def copy_paths(root,staging,paths):
    for rel in paths:
        target=staging/rel; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/rel,target)


def build(root,staging,asset):
    paths=verified_paths(root)
    # The outer bootstrap and distribution archive depend on the bundle hash.
    exclude={'ai_setup.py','AI-SETUP.md','qa/test_ai_setup.py','SHA256SUMS.txt'}
    paths=[p for p in paths if p.as_posix() not in exclude and p.parts[0]!='downloads']
    copy_paths(root,staging,paths)
    manifest=Path('SHA256SUMS.txt')
    (staging/manifest).write_bytes(''.join(sha256(staging/p)+'  '+p.as_posix()+'\n' for p in paths).encode())
    paths.append(manifest)
    # Canonical ordering, stable metadata; executable flags for launchers on Unix.
    with zipfile.ZipFile(asset,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for rel in paths:
            info=zipfile.ZipInfo(rel.as_posix(),(2026,12,19,0,0,0)); info.create_system=3
            info.external_attr=(0o100755 if rel.suffix in ('.sh','.command') else 0o100644)<<16
            z.writestr(info,(staging/rel).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return sha256(asset)


def tracked_paths(clone):
    raw=subprocess.run(['git','-c','core.quotepath=false','ls-files','-z'],cwd=clone,check=True,stdout=subprocess.PIPE).stdout
    return {Path(s.decode('utf-8')) for s in raw.split(b'\0') if s}


def verify_existing_checkout(clone,expected_manifest_sha):
    clone=Path(clone)
    if not (clone/'SHA256SUMS.txt').is_file() or sha256(clone/'SHA256SUMS.txt')!=expected_manifest_sha:
        raise ValueError('Existing repo is not the exact approved package; no overwrite.')
    paths=verified_paths(clone)
    if set(paths)!=tracked_paths(clone): raise ValueError('Existing repo contains additional or missing tracked files; no overwrite.')
    if command(['git','status','--porcelain'],clone,True).strip(): raise ValueError('Existing checkout is not clean; no overwrite.')
    return paths


def authenticate(guided):
    if not shutil.which('gh') or not shutil.which('git'):
        raise ValueError('Install official GitHub CLI and Git first. Windows users can run github/Setup-Publisher-Windows.cmd.')
    r=subprocess.run(['gh','auth','status','--hostname','github.com'])
    if r.returncode!=0:
        if not guided or input('Open GitHub browser sign-in? [y/N]: ').strip().lower()!='y': raise ValueError('Sign in using gh auth login on your own computer.')
        command(['gh','auth','login','--hostname','github.com','--web','--git-protocol','https'])
    login=command(['gh','api','user','--jq','.login'],capture=True).strip()
    if not re.fullmatch(r'[A-Za-z0-9-]+',login): raise ValueError('Could not verify signed-in GitHub account')
    return login


def commit(clone,login):
    command(['git','-c','core.autocrlf=false','add','--all'],clone)
    command(['git','-c',f'user.name={login}','-c',f'user.email={login}@users.noreply.github.com','commit','-m','Investment Legends v7.4 RC9'],clone)
    return command(['git','rev-parse','HEAD'],clone,True).strip()


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--repo',default='investment-legends'); p.add_argument('--public',action='store_true',help='Explicitly expose new repo source and release to everyone.'); p.add_argument('--update',action='store_true',help='Upgrade only exact unmodified v6/v7 RC1 repository; visibility stays unchanged.'); p.add_argument('--resume',action='store_true',help='Release an exact already-pushed RC2 source if previous release upload failed.'); p.add_argument('--guided',action='store_true'); p.add_argument('--check-only',action='store_true'); a=p.parse_args()
    try:
        if sum([a.update,a.resume,a.public])>1: raise ValueError('Choose create-public, update or resume only')
        with tempfile.TemporaryDirectory(prefix='legends-publish-') as d:
            temp=Path(d); staging=temp/'source'; staging.mkdir(); asset=temp/ASSET; digest=build(ROOT,staging,asset)
            copy_paths(ROOT,staging,verified_paths(ROOT))
            if a.check_only: print('Source and deterministic release ZIP verified. No GitHub changes.'); return 0
            if a.guided and not (a.update or a.resume or a.public):
                print('1. Create new PRIVATE repository (default)\n2. Create new PUBLIC repository (anyone can copy)\n3. Upgrade exact v6/v7 RC1 repository\n4. Resume exact v7.4 RC9 release\n5. Cancel')
                choice=input('Choose [1-5]: ').strip() or '1'
                if choice not in ('1','2','3','4'): print('Cancelled.'); return 0
                a.public=choice=='2'; a.update=choice=='3'; a.resume=choice=='4'
            if not re.fullmatch(r'(?:[A-Za-z0-9-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]{0,99}',a.repo): raise ValueError('Invalid repo name')
            login=authenticate(a.guided)
            repo=a.repo if '/' in a.repo else login+'/'+a.repo
            if repo.split('/')[0].lower()!=login.lower(): raise ValueError('Publisher only works under the signed-in personal account.')
            # Default names and existing visibility checked before any source or release mutation.
            probe=subprocess.run(['gh','repo','view',repo,'--json','nameWithOwner,visibility,defaultBranchRef'],capture_output=True,text=True)
            existing=probe.returncode==0
            if a.update or a.resume:
                if not existing: raise ValueError('Existing repository not found or not accessible')
                meta=json.loads(probe.stdout)
                if meta.get('nameWithOwner','').lower()!=repo.lower() or (meta.get('defaultBranchRef') or {}).get('name')!='main': raise ValueError('Repository identity or main branch mismatch')
                clone=temp/'existing'; command(['gh','repo','clone',repo,str(clone),'--','--branch','main','--single-branch','--no-tags','-c','core.autocrlf=false'])
                prev=sha256(clone/'SHA256SUMS.txt') if a.update and (clone/'SHA256SUMS.txt').is_file() else sha256(ROOT/'SHA256SUMS.txt')
                if a.update and prev not in ('6f387309cf74b53575ff7327d6e439dcb23c20650f1d7895ef54982ef38abb41','23ecc4370b1a1fe9217f36efa51127e15d55b12cff8b26fb153c106259d0f75a','c63fb2bca853e967a00f8dbb25cd9fe11ab8438787c69f9e359aed4fad84514f',PREVIOUS_MANIFEST_SHA,RC1_MANIFEST_SHA,'5769451a5147ecc0e5612e940741efef2cebf3d17a04df13589c7176bff4fc6a','cfcc3414acb9e102f7ee82fb5890bff06e346245569535892ea6c8cc718a6094','f9fefa253a542d29da5a65f3305fd2e4cb41b4f014eb365a1a45686542f373f4'): raise ValueError('Not the exact approved v6 or v7 RC1 package')
                prior_paths=verify_existing_checkout(clone,prev)
                tag_check=subprocess.run(['git','ls-remote','--tags','origin','refs/tags/'+TAG],cwd=clone,stdout=subprocess.PIPE,text=True,check=True)
                if tag_check.stdout.strip(): raise ValueError('Release tag already exists; inspect it manually. Never overwrite a tag.')
                action='UPDATE' if a.update else 'RESUME'; vis=meta.get('visibility','UNKNOWN')
                print(f'{action} exact Investment Legends repository {repo} ({vis}); visibility unchanged.')
                if input(f'Type {action} to continue: ').strip()!=action: print('Cancelled.'); return 0
                if a.update:
                    new_paths=verified_paths(staging)
                    for rel in set(prior_paths)-set(new_paths): (clone/rel).unlink()
                    copy_paths(staging,clone,new_paths)
                    verified_paths(clone)
                    target=commit(clone,login)
                    command(['git','push','origin','HEAD:main'],clone)
                else: target=command(['git','rev-parse','HEAD'],clone,True).strip()
            else:
                if existing: raise ValueError('Repository already exists. Use explicit --update / --resume only for an exact prior product repo. No modification made.')
                vis='PUBLIC' if a.public else 'PRIVATE'
                print(f'Create NEW {vis} GitHub repository {repo}.\n'+('Anyone can access and copy the entire product.' if a.public else 'Only authorized collaborators can access the repository and release.'))
                if input(f'Type {vis} to continue: ').strip()!=vis: print('Cancelled. No GitHub changes.'); return 0
                command(['git','init','-b','main'],staging); command(['git','config','core.autocrlf','false'],staging)
                target=commit(staging,login)
                command(['gh','repo','create',repo,'--public' if a.public else '--private','--source',str(staging),'--remote','origin','--push'])
            if not re.fullmatch(r'[0-9a-f]{40,64}',target): raise ValueError('Commit identity not verified')
            sha=temp/(ASSET+'.sha256'); sha.write_text(digest+'  '+ASSET+'\n',encoding='ascii')
            command(['gh','release','create',TAG,str(asset),str(sha),'--repo',repo,'--target',target,'--title','Investment Legends v7.4 RC9','--notes','Six independent AI skills, opt-in MT5 approval links, Demo default and explicit local Live activation. See START-HERE.md and qa/SELF-REVIEW.md. Candidate: real Windows broker and remote-host validation still required.','--prerelease'])
            print('\nREPOSITORY:',f'https://github.com/{repo}','\nRELEASE CREATED:',f'https://github.com/{repo}/releases/tag/{TAG}')
            print(f'AI CLI (check host support and permissions first): npx skills add {repo}@{TAG} --skill \'legends-*\'')
            print('Private repos require recipient GitHub access. Share after real-world acceptance.')
            return 0
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        print('Publishing incomplete:',e,'\nNo force-push or tag deletion attempted. Inspect repository and release if creation partly succeeded.',file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
