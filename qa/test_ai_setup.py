"""Run with LEGENDS_TEST_ZIP pointing to the published RC5 installer ZIP, no broker."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_setup as setup


class OfflineChecks(unittest.TestCase):
    def test_bad_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'wrong.zip'
            p.write_bytes(b'x'*setup.SIZE)
            with self.assertRaisesRegex(ValueError, 'verification'):
                setup.archive(p)

    def test_ambiguous_host(self):
        with tempfile.TemporaryDirectory() as d, patch('pathlib.Path.home', return_value=Path(d)):
            class Args:
                target='auto'
                skills_dir=workspace=None
            with patch('shutil.which', return_value=None):
                with self.assertRaises(ValueError):
                    setup.host_target(Args)
                (Path(d)/'.hermes').mkdir()
                self.assertEqual(setup.host_target(Args), 'hermes')
                (Path(d)/'.codex').mkdir()
                with self.assertRaises(ValueError):
                    setup.host_target(Args)

    def test_bad_environment_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'mt5-venv'
            p.mkdir()
            (p/'readme').write_text('preserve')
            with self.assertRaisesRegex(ValueError, 'incompatible'):
                setup.dependencies(Path(d))
            self.assertEqual((p/'readme').read_text(),'preserve')

    def test_dependency_and_version_checks(self):
        with tempfile.TemporaryDirectory() as d, patch.object(setup,'run_quiet',return_value=0) as runner:
            setup.dependencies(Path(d))
            commands = [' '.join(x.args[0]) for x in runner.call_args_list]
            self.assertEqual(len(commands),3)
            self.assertIn('MetaTrader5==5.0.6231',commands[1])
            self.assertIn('waitress==3.0.2',commands[1])
            self.assertNotIn('initialize(',commands[2])

    def test_failure_can_retry(self):
        with tempfile.TemporaryDirectory() as d, patch.object(setup,'run_quiet',side_effect=[0,1]):
            with self.assertRaises(ValueError):
                setup.dependencies(Path(d))
            self.assertFalse((Path(d)/'mt5-venv').exists())


@unittest.skipUnless(sys.platform=='win32' and os.environ.get('LEGENDS_TEST_ZIP'), 'needs Windows and official ZIP')
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)/'AI 測試'
        self.home.mkdir()
        self.zip = Path(os.environ['LEGENDS_TEST_ZIP']).resolve()
        self.env = dict(os.environ, USERPROFILE=str(self.home), LOCALAPPDATA=str(self.home), HOME=str(self.home))

    def call(self,*args,ok=True):
        p = subprocess.run([sys.executable,'-I','-B',str(ROOT/'ai_setup.py'),'--archive',str(self.zip),
                            '--skills-only',*args], env=self.env, cwd=self.home, capture_output=True,
                           text=True, encoding='utf8', stdin=subprocess.DEVNULL, timeout=90)
        self.assertEqual(p.returncode, 0 if ok else 1, (p.stdout,p.stderr))
        data = json.loads(p.stdout)
        self.assertEqual(data['ok'],ok)
        self.assertFalse(data['broker_tested'] or data['host_runtime_verified'] or data['desk_dependencies_verified'])
        return data

    def test_download_fixture(self):
        payload = self.zip.read_bytes()
        with patch.object(setup.urllib.request,'urlopen') as fn:
            f=fn.return_value.__enter__.return_value
            f.geturl.return_value=setup.URL
            f.read.return_value=payload
            self.assertEqual(setup.archive(None),payload)
            f.read.return_value=payload[:-1]
            with self.assertRaises(ValueError):
                setup.archive(None)

    def test_hosts(self):
        for target in setup.HOSTS:
            result=self.call('--target',target)
            self.assertEqual(len(result['skills']),6)
            self.assertTrue(result['skills_verified'])
            self.assertEqual(len(result['skill_folders']),2)
        self.assertTrue(self.call('--target','openbot')['portable_only'])
        ws=self.home/'workspace'
        ws.mkdir()
        self.assertEqual(len(self.call('--target','openbot','--workspace',str(ws))['skill_folders']),3)
        self.assertEqual(len(self.call('--target','generic','--skills-dir',str(ws))['skill_folders']),2)

    def test_rerun_and_conflict(self):
        args=['--target','hermes','--upgrade']
        self.call(*args)
        self.assertEqual(self.call(*args)['upgraded'],[])
        skill=self.home/'.hermes/skills/legends-council/SKILL.md'
        skill.write_bytes(b'custom')
        self.assertIn('CONFLICT',str(self.call(*args,ok=False)['issues']))
        self.assertEqual(skill.read_bytes(),b'custom')

    def test_changed_app_not_executed(self):
        self.call('--target','codex')
        p=self.home/'InvestmentLegends'/'apps'/setup.TAG/'install.py'
        p.write_bytes(b'custom')
        self.assertEqual(self.call('--target','codex',ok=False)['phase'],'deploy')
        self.assertEqual(p.read_bytes(),b'custom')

