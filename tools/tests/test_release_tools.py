#!/usr/bin/env python3
"""Unit tests for release manifest generation and version bumping helpers."""

import json
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import _manifest
import build
import bump_version


class ReleaseToolsTest(unittest.TestCase):
    def test_verify_pe_executable_valid_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid = Path(tmp) / 'WoT_Mods_Manager.exe'
            valid.write_bytes(b'MZ' + b'\x00' * 64)
            self.assertEqual(_manifest.verify_pe_executable(valid), 66)

            bad_magic = Path(tmp) / 'not_pe.exe'
            bad_magic.write_bytes(b'NOPE')
            with self.assertRaises(RuntimeError):
                _manifest.verify_pe_executable(bad_magic)

            empty = Path(tmp) / 'empty.exe'
            empty.write_bytes(b'')
            with self.assertRaises(RuntimeError):
                _manifest.verify_pe_executable(empty)

    def test_load_manager_meta_valid(self):
        meta = _manifest.load_manager_meta()
        self.assertEqual(meta['asset_name'], 'Nosmall_WoT_Mods_Manager.exe')
        bump_version.parse_semver(meta['version'])

    def test_repo_mod_config_schemas_match_default_config(self):
        errors = _manifest.validate_mod_config_schemas()
        self.assertEqual(errors, [], f'Config schema drift detected: {errors}')

    def test_validate_mod_config_schemas_catches_missing_and_extra_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_dir = root / 'sample'
            init_dir = mod_dir / 'src' / 'gui' / 'mods' / 'sample'
            init_dir.mkdir(parents=True)
            (mod_dir / 'mod_meta.json').write_text('{"id":"nosmall.sample","version":"1.0.0"}', encoding='utf-8')
            (init_dir / '__init__.py').write_text(
                'SUB = {"a": True}\nDEFAULT_CONFIG = {"_comments": {}, "enabled": True, "sub": dict(SUB)}\n',
                encoding='utf-8',
            )
            (mod_dir / 'config_schema.json').write_text(json.dumps({
                'schema_version': 1,
                'sections': [{
                    'id': 'general',
                    'title_cs': 'Obecne',
                    'title_en': 'General',
                    'fields': [
                        {'path': ['enabled'], 'type': 'bool', 'default': True},
                        {'path': ['ghost'], 'type': 'bool', 'default': False},
                    ],
                }],
            }), encoding='utf-8')
            errs = _manifest.validate_mod_config_schemas(mods_root=root)
            joined = '\n'.join(errs)
            self.assertIn('sub.a', joined)
            self.assertIn('ghost', joined)

    def test_load_manager_meta_rejects_traversal_asset_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'manager_meta.json'
            bad.write_text(json.dumps({
                'id': 'nosmall.test',
                'name': 'Test',
                'version': '1.0.0',
                'asset_name': '../evil.exe',
            }), encoding='utf-8')
            with self.assertRaises(ValueError):
                _manifest.load_manager_meta(bad)

    def test_build_and_write_manifest_and_menu_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_file = root / 'nosmall.demo_1.2.3.wotmod'
            mod_file.write_bytes(b'fake-wotmod')

            menu_pkg = root / 'izeberg.modssettingsapi_1.0.0.wotmod'
            menu_pkg.write_bytes(b'fake-menu')

            exe_file = root / 'Nosmall_WoT_Mods_Manager.exe'
            exe_file.write_bytes(b'MZ' + b'payload')
            mgr_zip = root / 'Nosmall_WoT_Mods_Manager.zip'
            _manifest.write_manager_zip(mgr_zip, exe_file, '1.0.0', 'nosmall/WoT_Mods')
            with zipfile.ZipFile(mgr_zip, 'r') as zf:
                self.assertEqual(
                    sorted(zf.namelist()),
                    [
                        'Nosmall_WoT_Mods_Manager/Nosmall_WoT_Mods_Manager.exe',
                        'Nosmall_WoT_Mods_Manager/README_CZ_EN.txt',
                    ],
                )

            menu_files = [{
                'dep_name': 'ModsSettingsAPI',
                'author': 'izeberg',
                'repo': 'izeberg/modssettingsapi',
                'tag': '1.0.0',
                'license': 'None',
                'filename': menu_pkg.name,
                'path': menu_pkg,
            }]
            menu_zip = root / _manifest.MENU_BUNDLE_ZIP_NAME
            _manifest.write_menu_dependencies_zip(menu_zip, menu_files, 'NOTICE TEXT')
            with zipfile.ZipFile(menu_zip, 'r') as zf:
                self.assertEqual(
                    sorted(zf.namelist()),
                    ['THIRD_PARTY_NOTICES.txt', menu_pkg.name],
                )

            mods = [{
                'dir_name': 'demo',
                'meta': {
                    'id': 'nosmall.demo',
                    'name': 'Demo Mod',
                    'version': '1.2.3',
                    'verified_wot_version': '2.4.2.2',
                    'description': 'English description',
                    'summary_cs': 'Cesky popis',
                    'summary_en': 'English summary',
                },
            }]
            mgr_meta = {
                'version': '1.0.0',
                'min_manager_version': '1.0.0',
                'asset_name': 'Nosmall_WoT_Mods_Manager.exe',
                'zip_name': 'Nosmall_WoT_Mods_Manager.zip',
            }

            data = _manifest.build_manifest_dict(
                tag='wot-2.4.2.2-r9',
                wot_ver='2.4.2.2',
                repo_slug='nosmall/WoT_Mods',
                mods=mods,
                staged_mod_paths=[mod_file],
                menu_files=menu_files,
                menu_zip_path=menu_zip,
                manager_meta=mgr_meta,
                staged_manager_path=exe_file,
                staged_manager_zip_path=mgr_zip,
                published_at='2027-01-01T12:00:00Z',
            )
            out = _manifest.write_manifest(root, data)
            loaded = json.loads(out.read_text(encoding='utf-8'))

            self.assertEqual(loaded['schema_version'], 1)
            self.assertEqual(loaded['min_manager_version'], '1.0.0')
            self.assertEqual(loaded['manager']['version'], '1.0.0')
            self.assertEqual(loaded['manager']['asset_name'], 'Nosmall_WoT_Mods_Manager.zip')
            self.assertEqual(loaded['manager']['exe_name'], 'Nosmall_WoT_Mods_Manager.exe')
            self.assertEqual(loaded['manager']['exe_sha256'], _manifest.sha256_file(exe_file))
            self.assertEqual(
                loaded['manager']['download_url'],
                'https://github.com/nosmall/WoT_Mods/releases/download/wot-2.4.2.2-r9/Nosmall_WoT_Mods_Manager.zip',
            )
            self.assertEqual(len(loaded['mods']), 1)
            self.assertEqual(loaded['mods'][0]['summary_cs'], 'Cesky popis')
            self.assertEqual(loaded['mods'][0]['config_appdata_subpath'], ['mods', 'nosmall', 'demo'])
            self.assertEqual(loaded['menu_bundle']['asset_name'], 'menu_dependencies.zip')
            self.assertEqual(len(loaded['menu_bundle']['packages']), 1)
            self.assertEqual(
                loaded['mods'][0]['sha256'],
                _manifest.sha256_file(mod_file),
            )

    def test_bump_version_compute_next(self):
        self.assertEqual(bump_version.compute_next_version('1.2.3', 'patch'), '1.2.4')
        self.assertEqual(bump_version.compute_next_version('1.2.3', 'minor'), '1.3.0')
        self.assertEqual(bump_version.compute_next_version('1.2.3', 'major'), '2.0.0')
        self.assertEqual(bump_version.compute_next_version('1.2.3', '2.0.0'), '2.0.0')
        with self.assertRaises(ValueError):
            bump_version.compute_next_version('bad', 'patch')

    def test_package_wotmod_embeds_config_schema_stored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_dir = root / 'demo'
            mod_dir.mkdir()
            schema_bytes = b'{"schema_version":1,"sections":[]}\n'
            (mod_dir / 'config_schema.json').write_bytes(schema_bytes)
            pyc_root = root / 'pyc'
            entry_pyc = pyc_root / 'gui' / 'mods' / 'mod_demo.pyc'
            entry_pyc.parent.mkdir(parents=True)
            entry_pyc.write_bytes(b'\x03\xf3\x0d\x0a' + b'fake')
            meta = {
                'id': 'nosmall.demo',
                'version': '1.0.0',
                'name': 'Demo',
                'description': 'Demo mod',
                'entry_module': 'mod_demo',
            }
            fake_dist = root / 'dist'
            with mock.patch.object(build, 'DIST_DIR', fake_dist):
                out = build.package_wotmod('demo', mod_dir, meta, pyc_root, [entry_pyc])
            with zipfile.ZipFile(out, 'r') as zf:
                info = zf.getinfo('config_schema.json')
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(zf.read('config_schema.json'), schema_bytes)
            first_hash = _manifest.sha256_file(out)
            with mock.patch.object(build, 'DIST_DIR', fake_dist):
                out2 = build.package_wotmod('demo', mod_dir, meta, pyc_root, [entry_pyc])
            self.assertEqual(first_hash, _manifest.sha256_file(out2))


if __name__ == '__main__':
    unittest.main()
