#!/usr/bin/env python3
"""Zero-dependency scaffold generator for new WoT mods inside mods/."""

import json
import re
from pathlib import Path

MOD_NAME_RE = re.compile(r'^[a-z][a-z0-9_]{1,48}$')


def _to_title(mod_name):
    return ' '.join(part.capitalize() for part in mod_name.split('_'))


def _to_camel(mod_name):
    return ''.join(part.capitalize() for part in mod_name.split('_'))


def create_mod_scaffold(mods_dir, mod_name, author='nosmall'):
    """Create an isolated Python 2.7 mod project under mods/<mod_name>/."""
    if not MOD_NAME_RE.match(mod_name):
        raise ValueError(
            f"Invalid mod name '{mod_name}' (use lowercase snake_case, e.g. 'garage_clock')."
        )
    if not MOD_NAME_RE.match(author):
        raise ValueError(f"Invalid author prefix '{author}'.")

    mod_dir = Path(mods_dir) / mod_name
    if mod_dir.exists():
        raise RuntimeError(f'Mod directory already exists: {mod_dir}')

    title = _to_title(mod_name)
    camel = _to_camel(mod_name)
    mod_id = f'{author}.{mod_name}'
    entry_module = f'mod_{mod_name}'
    log_prefix = f'[{camel}]'

    pkg_dir = mod_dir / 'src' / 'gui' / 'mods' / mod_name
    tests_dir = mod_dir / 'tests'
    pkg_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)

    meta = {
        'id': mod_id,
        'version': '0.1.0',
        'verified_wot_version': 'unverified',
        'name': title,
        'description': f'TODO: describe {title}.',
        'summary_cs': f'TODO: kratky popis modu {title}.',
        'summary_en': f'TODO: short summary of {title}.',
        'author': author,
        'entry_module': entry_module,
    }
    (mod_dir / 'mod_meta.json').write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )

    config_schema = {
        'schema_version': 1,
        'sections': [
            {
                'id': 'general',
                'title_cs': 'Obecné',
                'title_en': 'General',
                'fields': [
                    {
                        'path': ['enabled'],
                        'type': 'bool',
                        'default': True,
                        'label_cs': f'Zapnout {title}',
                        'label_en': f'Enable {title}',
                        'help_cs': 'Hlavní vypínač celého modu.',
                        'help_en': 'Master switch for the entire mod.',
                    },
                    {
                        'path': ['debug_log'],
                        'type': 'bool',
                        'default': False,
                        'label_cs': 'Podrobné logování (debug_log)',
                        'label_en': 'Debug logging (debug_log)',
                        'help_cs': 'Zapisuje diagnostické údaje do game.log. Běžně nech vypnuté.',
                        'help_en': 'Writes diagnostic entries to game.log. Normally keep off.',
                    },
                ],
            }
        ],
    }
    (mod_dir / 'config_schema.json').write_text(
        json.dumps(config_schema, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )

    (mod_dir / 'README.md').write_text(
        f'# {title} (World of Tanks Mod)\n\n'
        f'[Česky](#česky) | [English](#english)\n\n'
        f'---\n\n'
        f'## Česky\n\n'
        f'TODO: krátký popis funkce modu.\n\n'
        f'### Build a nasazení\n\n'
        f'```powershell\n'
        f'python tools/build.py --mod {mod_name}\n'
        f'python tools/build.py --mod {mod_name} --deploy\n'
        f'```\n\n'
        f'### Konfigurace\n\n'
        f'`<WOT_DIR>/mods/configs/{author}/{mod_name}/config.json`\n\n'
        f'### Diagnostika\n\n'
        f'Záznamy hledej v `<WOT_DIR>/game.log` pod prefixem `{log_prefix}`.\n\n'
        f'---\n\n'
        f'## English\n\n'
        f'TODO: short description of what the mod does.\n\n'
        f'### Build & Deploy\n\n'
        f'```powershell\n'
        f'python tools/build.py --mod {mod_name}\n'
        f'python tools/build.py --mod {mod_name} --deploy\n'
        f'```\n\n'
        f'### Configuration\n\n'
        f'`<WOT_DIR>/mods/configs/{author}/{mod_name}/config.json`\n\n'
        f'### Diagnostics\n\n'
        f'Look for `{log_prefix}` entries in `<WOT_DIR>/game.log`.\n',
        encoding='utf-8',
    )

    compat_spec = {
        'checks': [
            {
                'path': 'scripts/client/gui/mods/__init__.pyc',
                'severity': 'critical',
                'feature': 'Mod loader',
                'symbols': ['init', 'fini', '_findValidMODs'],
            }
        ]
    }
    (mod_dir / 'compat_checks.json').write_text(
        json.dumps(compat_spec, indent=2) + '\n', encoding='utf-8'
    )

    (pkg_dir / '__init__.py').write_text(
        f'# -*- coding: utf-8 -*-\n'
        f'"""Shared constants for {title} (Single Source of Truth)."""\n\n'
        f'MOD_ID = \'{mod_id}\'\n'
        f'try:\n'
        f'    from ._build_meta import MOD_VERSION\n'
        f'except ImportError:\n'
        f'    MOD_VERSION = \'dev\'\n'
        f'LOG_PREFIX = \'{log_prefix}\'\n'
        f'CONFIG_PATH = \'mods/configs/{author}/{mod_name}/config.json\'\n\n'
        f'DEFAULT_CONFIG = {{\n'
        f'    \'enabled\': True,\n'
        f'    \'debug_log\': False,\n'
        f'}}\n',
        encoding='utf-8',
    )

    (pkg_dir / 'core.py').write_text(
        '# -*- coding: utf-8 -*-\n'
        '"""Pure Core logic (no WoT/BigWorld imports)."""\n\n'
        'from copy import deepcopy\n\n'
        'from . import DEFAULT_CONFIG\n\n\n'
        'def merge_and_validate_config(raw_data):\n'
        '    cfg = deepcopy(DEFAULT_CONFIG)\n'
        '    if not isinstance(raw_data, dict):\n'
        '        return cfg\n'
        '    if isinstance(raw_data.get(\'enabled\'), bool):\n'
        '        cfg[\'enabled\'] = raw_data[\'enabled\']\n'
        '    if isinstance(raw_data.get(\'debug_log\'), bool):\n'
        '        cfg[\'debug_log\'] = raw_data[\'debug_log\']\n'
        '    return cfg\n',
        encoding='utf-8',
    )

    (pkg_dir / 'controller.py').write_text(
        f'# -*- coding: utf-8 -*-\n'
        f'"""WoT runtime adapter for {title}."""\n\n'
        f'from . import LOG_PREFIX, MOD_VERSION\n\n\n'
        f'def _log(message):\n'
        f'    print(\'%s %s\' % (LOG_PREFIX, message))\n\n\n'
        f'class {camel}Controller(object):\n'
        f'    def __init__(self):\n'
        f'        self._started = False\n\n'
        f'    def start(self):\n'
        f'        if self._started:\n'
        f'            return\n'
        f'        self._started = True\n'
        f'        _log(\'Initialized v%s\' % MOD_VERSION)\n\n'
        f'    def stop(self):\n'
        f'        if not self._started:\n'
        f'            return\n'
        f'        self._started = False\n'
        f'        _log(\'Stopped\')\n',
        encoding='utf-8',
    )

    (mod_dir / 'src' / 'gui' / 'mods' / f'{entry_module}.py').write_text(
        f'# -*- coding: utf-8 -*-\n'
        f'"""World of Tanks mod loader entry point ({entry_module}.pyc)."""\n\n'
        f'import traceback\n\n'
        f'from gui.mods.{mod_name} import LOG_PREFIX\n'
        f'from gui.mods.{mod_name}.controller import {camel}Controller\n\n'
        f'_controller = None\n\n\n'
        f'def init():\n'
        f'    global _controller\n'
        f'    if _controller is not None:\n'
        f'        return\n'
        f'    try:\n'
        f'        _controller = {camel}Controller()\n'
        f'        _controller.start()\n'
        f'    except Exception:\n'
        f'        print(\'%s Failed to initialize:\\n%s\' % (LOG_PREFIX, traceback.format_exc()))\n'
        f'        _controller = None\n\n\n'
        f'def fini():\n'
        f'    global _controller\n'
        f'    if _controller is None:\n'
        f'        return\n'
        f'    try:\n'
        f'        _controller.stop()\n'
        f'    except Exception:\n'
        f'        print(\'%s Failed to finalize:\\n%s\' % (LOG_PREFIX, traceback.format_exc()))\n'
        f'    finally:\n'
        f'        _controller = None\n',
        encoding='utf-8',
    )

    (tests_dir / 'test_core.py').write_text(
        f'# -*- coding: utf-8 -*-\n'
        f'"""Python 2.7 unit tests for {title}."""\n\n'
        f'import os\n'
        f'import sys\n'
        f'import unittest\n\n'
        f'SRC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), \'..\', \'src\'))\n'
        f'sys.path.insert(0, os.path.join(SRC_ROOT, \'gui\', \'mods\'))\n\n'
        f'from {mod_name} import DEFAULT_CONFIG  # noqa: E402\n'
        f'from {mod_name}.core import merge_and_validate_config  # noqa: E402\n\n\n'
        f'class TestConfig(unittest.TestCase):\n'
        f'    def test_defaults(self):\n'
        f'        self.assertEqual(merge_and_validate_config(None), DEFAULT_CONFIG)\n\n'
        f'    def test_overrides_bools(self):\n'
        f'        cfg = merge_and_validate_config({{\'enabled\': False, \'debug_log\': \'bad\'}})\n'
        f'        self.assertFalse(cfg[\'enabled\'])\n'
        f'        self.assertFalse(cfg[\'debug_log\'])\n\n\n'
        f'if __name__ == \'__main__\':\n'
        f'    unittest.main()\n',
        encoding='utf-8',
    )

    return mod_dir
