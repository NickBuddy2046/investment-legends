import unittest
from pathlib import Path
import tempfile
import sys
import os
import re
import shutil
import subprocess
import json
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import install

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.home=Path(self.tmp.name)/'home'; self.home.mkdir()
    def run_install(self,targets,**kw): return install.run(targets,self.home,detect=False,**kw)
    def test_manifest_all_roles(self):
        m=install.verify_source(); self.assertEqual(len(m['skills']),6)
    def test_all_local(self):
        rows,_=self.run_install(['all-local']); self.assertEqual(len(rows),30); self.assertTrue(all(x['status']=='INSTALLED' for x in rows))
        for p in ['.agents/skills','.claude/skills','.hermes/skills','.openclaw/skills','.investment-legends/skills']:
            for skill in install.SKILLS: self.assertTrue((self.home/p/skill/'SKILL.md').is_file())
    def test_each_explicit_target(self):
        for t in install.LOCAL:
            rows,_=self.run_install([t]); self.assertEqual(len(rows),12); self.assertFalse(any(r['status']=='ERROR' for r in rows))
    def test_idempotent(self):
        self.run_install(['claude']); rows,_=self.run_install(['claude']); self.assertTrue(all(r['status']=='ALREADY INSTALLED' for r in rows))
    def test_verify_readonly(self):
        rows,_=self.run_install(['portable'],verify=True); self.assertTrue(all(r['status']=='ERROR' for r in rows)); self.assertFalse((self.home/'.investment-legends').exists())
        self.run_install(['portable']); rows,_=self.run_install(['portable'],verify=True); self.assertTrue(all(r['status']=='VERIFIED' for r in rows))
    def test_conflict_preserves(self):
        d=self.home/'.claude/skills/legends-buffett'; d.mkdir(parents=True); (d/'SKILL.md').write_text('customer work')
        rows,_=self.run_install(['claude']); self.assertEqual(sum(r['status']=='ERROR' for r in rows),1); self.assertEqual((d/'SKILL.md').read_text(),'customer work')
    def test_unrelated_skill_preserved(self):
        d=self.home/'.agents/skills/custom'; d.mkdir(parents=True); (d/'SKILL.md').write_text('keep me')
        self.run_install(['codex']); self.assertEqual((d/'SKILL.md').read_text(),'keep me')
    def test_verify_modified(self):
        self.run_install(['portable']); p=self.home/'.investment-legends/skills/legends-council/SKILL.md'; p.write_text('different'); rows,_=self.run_install(['portable'],verify=True); self.assertEqual(sum(r['status']=='ERROR' for r in rows),1)
    def test_zo_workspace(self):
        ws=Path(self.tmp.name)/'Zo workspace'; ws.mkdir(); rows,_=self.run_install(['zo'],workspace=ws); self.assertEqual(len(rows),12); self.assertTrue((ws/'Skills/legends-execution/SKILL.md').is_file())
    def test_zo_no_workspace(self):
        with self.assertRaises(install.InstallError): self.run_install(['zo'])
        self.assertFalse((self.home/'.investment-legends').exists())
    def test_openbot_both_workspace_dirs(self):
        ws=Path(self.tmp.name)/'workspace with spaces'; ws.mkdir(); rows,_=self.run_install(['openbot'],workspace=ws); self.assertEqual(len(rows),18); self.assertTrue((ws/'.agents/skills/legends-council/SKILL.md').is_file()); self.assertTrue((ws/'.claude/skills/legends-council/SKILL.md').is_file()); self.assertFalse((ws/'.openbot/skills-lock.json').exists())
    def test_openbot_cli_portable(self):
        rows,msg=self.run_install(['openbot']); self.assertEqual(len(rows),6); self.assertTrue(any('OpenBot portable' in m for m in msg))
    def test_generic(self):
        custom=Path(self.tmp.name)/'my skill load path'; rows,_=self.run_install(['generic'],generic=custom); self.assertEqual(len(rows),12); self.assertTrue((custom/'legends-buffett/SKILL.md').exists())
    def test_auto_no_host(self):
        rows,msg=self.run_install(['auto']); self.assertEqual(len(rows),6); self.assertTrue(any('No local host confirmed' in m for m in msg))
    def test_auto_detect_config(self):
        (self.home/'.hermes').mkdir()
        with patch.object(install.shutil,'which',return_value=None): rows,_=install.run(['auto'],self.home)
        self.assertEqual(len(rows),12); self.assertTrue((self.home/'.hermes/skills/legends-execution/SKILL.md').exists())
    def test_source_tamper(self):
        copy=Path(self.tmp.name)/'package'; shutil.copytree(ROOT/'skills',copy/'skills'); shutil.copy2(ROOT/'install-manifest.json',copy/'install-manifest.json'); (copy/'skills/legends-buffett/SKILL.md').write_text('tampered')
        with self.assertRaises(install.InstallError): self.run_install(['portable'],root=copy)
        self.assertFalse((self.home/'.investment-legends').exists())
    @unittest.skipIf(os.name=='nt','Symlink creation may require Windows developer mode')
    def test_symlink_destination_refused(self):
        d=self.home/'.agents/skills'; d.mkdir(parents=True); other=self.home/'other'; other.mkdir(); (d/'legends-council').symlink_to(other,target_is_directory=True)
        rows,_=self.run_install(['codex']); self.assertTrue(any(r['status']=='ERROR' for r in rows)); self.assertEqual(list(other.iterdir()),[])
    def test_cli_json_actual_process(self):
        if os.name=='nt': self.skipTest('Windows home environment not isolated by HOME')
        p=subprocess.run([sys.executable,str(ROOT/'install.py'),'--target','hermes','--json'],env={**os.environ,'HOME':str(self.home)},capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr); r=json.loads(p.stdout); self.assertTrue(r['files_ok']); self.assertFalse(r['host_runtime_verified']); self.assertEqual(len(r['results']),12)
    def test_skill_metadata_links(self):
        for slug in install.SKILLS:
            d=ROOT/'skills'/slug; s=(d/'SKILL.md').read_text(encoding='utf-8'); header,body=s.split('---',2)[1:]
            self.assertEqual(re.search(r'^name: (.+)$',header,re.M)[1],slug)
            self.assertLessEqual(len(re.search(r'^description: (.+)$',header,re.M)[1]),1024)
            self.assertLess(len(s.splitlines()),500); self.assertNotIn('allowed-tools:',header)
            for link in re.findall(r'\]\(([^)]+)\)',body):
                if not link.startswith('http'): self.assertTrue((d/link).is_file(),f'{slug}: {link}')
    def test_expired_sample_not_current(self):
        d=json.loads((ROOT/'skills/legends-execution/assets/example-expired.json').read_text()); self.assertEqual(d['expires_at'],'2000-01-01T00:05:00Z'); self.assertEqual(d['mode'],'DEMO')
    def test_portable_independent_and_combined(self):
        all_in=(ROOT/'portable/ALL-IN-ONE.md').read_text()
        for slug in install.SKILLS:
            self.assertTrue((ROOT/'portable'/f'{slug}.md').is_file()); self.assertIn(slug,all_in)
        self.assertIn('沒有自動安裝',all_in)
