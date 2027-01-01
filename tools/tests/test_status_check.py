#!/usr/bin/env python3
"""Unit tests for tools/_status_core.py and check_compat Docker handling."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import _manifest
import _status_core as core
import check_compat
import scaffold


def _base_snapshot():
    return {
        'game': {
            'available': True,
            'wot_dir_configured': True,
            'game_version': '2.4.2.2',
            'config_wot_version': '2.4.2.2',
            'installed_wotmods': {'nosmall.demo': ['1.0.0']},
            'error': None,
        },
        'compat': {
            'status': 'ok',
            'reason': '',
            'mods': {
                'demo': {
                    'has_checks': True,
                    'verified_wot_version': '2.4.2.2',
                    'ok': True,
                    'critical_failures': [],
                    'feature_warnings': [],
                    'checks': [],
                    'skipped_optional': [],
                }
            },
        },
        'git': {
            'base_tag': 'wot-2.4.2.2-r1',
            'commits_since_tag': 0,
            'dirty_files': [],
            'branch': 'main',
            'repo_slug': 'nosmall/WoT_Mods',
        },
        'mods': [
            {
                'name': 'demo',
                'id': 'nosmall.demo',
                'version': '1.0.0',
                'verified_wot_version': '2.4.2.2',
                'base_version': '1.0.0',
                'changed_code_files': [],
                'changed_schema': False,
                'deployed_versions': ['1.0.0'],
                'is_new': False,
            }
        ],
        'manager': {
            'present': True,
            'version': '1.1.1',
            'base_version': '1.1.1',
            'changed_files': [],
            'winres_errors': [],
            'is_new': False,
        },
        'extras': [{'name': 'wot_antispy', 'changed_files': []}],
        'metadata_errors': {
            'readme_errors': [],
            'schema_errors': [],
            'meta_errors': [],
        },
        'github': {
            'checked': True,
            'error': None,
            'latest_tag': 'wot-2.4.2.2-r1',
            'latest_published_at': '2027-01-01T00:00:00Z',
            'manifest_loaded': True,
            'manifest_mods': {'demo': {'version': '1.0.0'}},
            'manifest_manager_version': '1.1.1',
            'manifest_menu_packages': [],
        },
        'upstream_deps': {
            'checked': True,
            'error': None,
            'items': [
                {
                    'name': 'ModsSettingsAPI (izeberg.modssettingsapi)',
                    'repo': 'izeberg/modssettingsapi',
                    'configured_tag': 'latest',
                    'latest_tag': '1.7.2',
                    'latest_asset': 'izeberg.modssettingsapi_1.7.2.wotmod',
                    'published_tag': '1.7.2',
                    'published_asset': 'izeberg.modssettingsapi_1.7.2.wotmod',
                    'outdated': False,
                }
            ],
        },
        'game_log': {'checked': True, 'path_found': True, 'issues': [], 'error': None},
    }


class StatusCheckTest(unittest.TestCase):
    def test_up_to_date_verdict(self):
        ev = core.evaluate_status(_base_snapshot())
        self.assertEqual(ev['overall_status'], core.STATUS_UP_TO_DATE)
        self.assertEqual(ev['exit_code'], core.EXIT_UP_TO_DATE)
        self.assertEqual(ev['action_items'], [])
        self.assertEqual(ev['release_reasons'], [])
        self.assertEqual(
            core.format_ai_brief(ev),
            'STATUS: UP_TO_DATE (no AI action needed)',
        )

    def test_release_needed_bumped_mod(self):
        snap = _base_snapshot()
        snap['mods'][0]['version'] = '0.4.0'
        snap['mods'][0]['base_version'] = '0.3.2'
        snap['mods'][0]['changed_code_files'] = ['mods/demo/src/a.py']
        snap['mods'][0]['deployed_versions'] = ['0.4.0']
        snap['github']['manifest_mods'] = {'demo': {'version': '0.3.2'}}
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_RELEASE_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_RELEASE_NEEDED)
        self.assertIn('python tools/bump_version.py --check-release', ev['recommended_commands'])
        self.assertTrue(any('release:' in c for c in ev['recommended_commands']))

    def test_release_needed_new_wot_patch_compat_ok(self):
        snap = _base_snapshot()
        snap['game']['game_version'] = '2.5.0.0'
        snap['game']['config_wot_version'] = '2.5.0.0'
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_RELEASE_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_RELEASE_NEEDED)
        self.assertIn('python tools/check_compat.py --all --update-verified', ev['recommended_commands'])

    def test_release_needed_upstream_menu_outdated(self):
        snap = _base_snapshot()
        snap['upstream_deps']['items'][0]['latest_tag'] = '1.7.3'
        snap['upstream_deps']['items'][0]['latest_asset'] = 'izeberg.modssettingsapi_1.7.3.wotmod'
        snap['upstream_deps']['items'][0]['outdated'] = True
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_RELEASE_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_RELEASE_NEEDED)
        self.assertIn(
            'gh workflow run release.yml -f allow_unchanged_version=true',
            ev['recommended_commands'],
        )

    def test_action_needed_compat_critical_and_feature_failure(self):
        snap = _base_snapshot()
        snap['compat']['status'] = 'failed'
        snap['compat']['mods']['demo']['ok'] = False
        snap['compat']['mods']['demo']['critical_failures'] = [
            {
                'feature': 'Mod loader',
                'path': 'scripts/client/gui/mods/__init__.pyc',
                'errors': ['missing symbol: _findValidMODs'],
            }
        ]
        snap['compat']['mods']['demo']['feature_warnings'] = [
            {
                'feature': 'Variant A',
                'path': 'scripts/client/gui/impl/lobby/page/prebattle_presenter.pyc',
                'errors': ['signature changed'],
            }
        ]
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_ACTION_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_ACTION_NEEDED)
        brief = core.format_ai_brief(ev)
        self.assertIn('scripts/client/gui/mods/__init__.pyc', brief)
        self.assertIn('missing symbol: _findValidMODs', brief)
        self.assertIn('prebattle_presenter.pyc', brief)
        self.assertIn('python tools/check_compat.py --mod demo', ev['recommended_commands'])

    def test_action_needed_forgot_version_bump(self):
        snap = _base_snapshot()
        snap['mods'][0]['changed_code_files'] = ['mods/demo/src/core.py']
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_ACTION_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_ACTION_NEEDED)
        self.assertIn('python tools/bump_version.py demo patch', ev['recommended_commands'])

    def test_action_needed_schema_or_readme_drift(self):
        snap = _base_snapshot()
        snap['metadata_errors']['readme_errors'] = [
            "Root README.md out of sync for 'demo': README has (0.9.0, WoT 2.4.2.2)."
        ]
        snap['metadata_errors']['schema_errors'] = [
            '[demo] config_schema.json is missing key(s) from DEFAULT_CONFIG: extra'
        ]
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_ACTION_NEEDED)
        self.assertEqual(ev['exit_code'], core.EXIT_ACTION_NEEDED)
        self.assertIn('python tools/bump_version.py --sync-only', ev['recommended_commands'])

    def test_scan_game_log_lines(self):
        lines = [
            '2027-01-01 10:00:00.000: INFO: WoT Client version 2.4.2.2',
            '2027-01-01 10:00:01.000: INFO: [OtherMod] ERROR: unrelated problem',
            'Traceback (most recent call last):',
            '  File "mods/auto_collector/core.py", line 10, in run',
            '2027-01-01 10:00:02.000: ERROR: [AutoCollector] Failed to collect reward',
        ]
        result = core.scan_game_log_lines(lines, ['AutoCollector', 'auto_collector'])
        self.assertEqual(result['client_version'], '2.4.2.2')
        self.assertEqual(len(result['issues']), 1)
        self.assertIn('AutoCollector', result['issues'][0]['text'])
        self.assertTrue(any('Traceback' in ctx for ctx in result['issues'][0].get('context', [])))

    def test_parse_repo_slug_from_remote(self):
        self.assertEqual(
            core.parse_repo_slug_from_remote('https://github.com/nosmall/WoT_Mods.git'),
            'nosmall/WoT_Mods',
        )
        self.assertEqual(
            core.parse_repo_slug_from_remote('https://github.com/user/repo/'),
            'user/repo',
        )
        self.assertEqual(
            core.parse_repo_slug_from_remote('git@github.com:user/repo.git'),
            'user/repo',
        )
        self.assertEqual(
            core.parse_repo_slug_from_remote(''),
            'nosmall/WoT_Mods',
        )

    def test_check_compat_docker_unavailable_handling(self):
        fake_res = subprocess.CompletedProcess(
            args=['docker'],
            returncode=1,
            stdout='',
            stderr='error during connect: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.',
        )
        with mock.patch.object(check_compat.subprocess, 'run', return_value=fake_res):
            with self.assertRaises(check_compat.DockerUnavailableError):
                check_compat._run_docker_inspector('demo', Path('.'))

        with mock.patch.object(check_compat.subprocess, 'run', side_effect=FileNotFoundError('docker')):
            with self.assertRaises(check_compat.DockerUnavailableError):
                check_compat._run_docker_inspector('demo', Path('.'))

    def test_warning_when_compat_checks_missing(self):
        snap = _base_snapshot()
        snap['compat']['mods']['demo']['has_checks'] = False
        ev = core.evaluate_status(snap)
        self.assertEqual(ev['overall_status'], core.STATUS_UP_TO_DATE)
        self.assertTrue(
            any('compat_checks.json' in w and 'demo' in w for w in ev['warnings']),
            f"Expected missing compat_checks.json warning, got: {ev['warnings']}",
        )

    def test_scaffold_generates_valid_schema_and_compat(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_mods = Path(tmp)
            mod_dir = scaffold.create_mod_scaffold(tmp_mods, 'sample_mod')
            schema_errors = _manifest.validate_mod_config_schemas(mods_root=tmp_mods)
            self.assertEqual(schema_errors, [], f'Scaffold schema drift: {schema_errors}')

            meta = json.loads((mod_dir / 'mod_meta.json').read_text(encoding='utf-8'))
            self.assertTrue(meta.get('summary_cs'))
            self.assertTrue(meta.get('summary_en'))

            compat = json.loads((mod_dir / 'compat_checks.json').read_text(encoding='utf-8'))
            self.assertIsInstance(compat.get('checks'), list)
            self.assertTrue(compat['checks'])


if __name__ == '__main__':
    unittest.main()
