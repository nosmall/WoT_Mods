# -*- coding: utf-8 -*-
"""Python 2.7 unit tests for Platoon Quick Ready optional ModsSettingsAPI UI."""

import os
import sys
import types
import unittest

SRC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(SRC_ROOT, 'gui', 'mods'))

from platoon_quick_ready import MOD_ID
from platoon_quick_ready.core import merge_and_validate_config
from platoon_quick_ready.i18n import resolve_language
from platoon_quick_ready.settings_ui import (
    OptionalModsSettingsAdapter,
    apply_msa_settings_to_config,
    config_to_msa_settings,
)


def _ensure_pkg(name):
    if name not in sys.modules:
        mod = types.ModuleType(name)
        mod.__path__ = []
        sys.modules[name] = mod
    return sys.modules[name]


class _FakeTemplates(object):
    @staticmethod
    def createEmpty(height=20):
        return {'type': 'Empty', 'height': height}

    @staticmethod
    def createLabel(text, tooltip=None, tooltipIcon=None):
        return {'type': 'Label', 'text': text, 'tooltip': tooltip}

    @staticmethod
    def createCheckbox(text, varName, value, tooltip=None, tooltipIcon=None, button=None):
        return {'type': 'Checkbox', 'text': text, 'varName': varName, 'value': value, 'tooltip': tooltip}

    @staticmethod
    def createSlider(text, varName, value, min_v, max_v, interval, format='{{value}}', tooltip=None, width=None):
        return {
            'type': 'Slider',
            'text': text,
            'varName': varName,
            'value': value,
            'min': min_v,
            'max': max_v,
            'interval': interval,
            'format': format,
            'tooltip': tooltip,
            'width': width,
        }

    @staticmethod
    def createNumericStepper(text, varName, value, min_v, max_v, interval, tooltip=None, manual=False):
        return {
            'type': 'NumericStepper',
            'text': text,
            'varName': varName,
            'value': value,
            'min': min_v,
            'max': max_v,
            'interval': interval,
            'tooltip': tooltip,
            'manual': manual,
        }

    @staticmethod
    def createInput(text, varName, value, tooltip=None, width=None):
        return {'type': 'Input', 'text': text, 'varName': varName, 'value': value, 'tooltip': tooltip, 'width': width}


class _FakeMsaApi(object):
    def __init__(self):
        self.registered = None
        self.updated = []
        self.callback = None

    def setModTemplate(self, linkage, template, callback, buttonHandler):
        self.registered = (linkage, template)
        self.callback = callback

    def updateModSettings(self, linkage, newSettings):
        self.updated.append((linkage, newSettings))
        if self.callback is not None:
            self.callback(linkage, newSettings)


class TestPlatoonSettingsUI(unittest.TestCase):
    def tearDown(self):
        sys.modules.pop('gui.modsSettingsApi', None)

    def test_language_detection_cz_en(self):
        self.assertEqual(resolve_language(lambda: 'cs'), 'cs')
        self.assertEqual(resolve_language(lambda: 'cs_CZ'), 'cs')
        self.assertEqual(resolve_language(lambda: 'en'), 'en')
        self.assertEqual(resolve_language(lambda: 'de'), 'en')

    def test_roundtrip_conversion_and_invalid_hotkey_rejected(self):
        cfg = merge_and_validate_config({
            'auto_open_window': {'delay_seconds': 1.2, 'retry_delay_seconds': 0.7, 'max_retries': 4},
            'hotkey': {'combo': 'ALT+Q', 'only_set_ready': True},
            'smart_battle_button': {'enabled': True},
        })
        flat = config_to_msa_settings(cfg)
        self.assertTrue(flat['auto__only_when_commander'])
        self.assertEqual(flat['auto__delay_ms'], 1200)
        self.assertEqual(flat['auto__retry_ms'], 700)
        self.assertEqual(flat['auto__max_retries'], 4)
        self.assertEqual(flat['hk__combo'], u'ALT+Q')
        self.assertTrue(flat['smart__enabled'])
        self.assertFalse(flat['smart__one_click_battle'])
        self.assertFalse(flat['smart__require_all_ready'])

        # Valid change applies; invalid hotkey keeps previous valid combo.
        flat['auto__delay_ms'] = 2500
        flat['hk__combo'] = u'ctrl+shift+f9'
        flat['smart__one_click_battle'] = True
        flat['smart__require_all_ready'] = True
        updated = apply_msa_settings_to_config(cfg, flat)
        self.assertEqual(updated['auto_open_window']['delay_seconds'], 2.5)
        self.assertEqual(updated['hotkey']['combo'], 'CTRL+SHIFT+F9')
        self.assertTrue(updated['smart_battle_button']['one_click_battle'])
        self.assertTrue(updated['smart_battle_button']['require_all_ready'])

        bad = apply_msa_settings_to_config(updated, {'hk__combo': u'ALT+R+T'})
        self.assertEqual(bad['hotkey']['combo'], 'CTRL+SHIFT+F9')

        cleared = apply_msa_settings_to_config(updated, {'hk__combo': u'  '})
        self.assertEqual(cleared['hotkey']['combo'], '')

    def test_silent_fallback_when_api_missing(self):
        sys.modules.pop('gui.modsSettingsApi', None)
        adapter = OptionalModsSettingsAdapter()
        self.assertFalse(adapter.register(merge_and_validate_config({}), 'cs', lambda _c: None))

    def test_register_sync_guard_tooltips_and_apply(self):
        _ensure_pkg('gui')
        msa_mod = types.ModuleType('gui.modsSettingsApi')
        fake_api = _FakeMsaApi()
        msa_mod.g_modsSettingsApi = fake_api
        msa_mod.templates = _FakeTemplates
        sys.modules['gui.modsSettingsApi'] = msa_mod

        applied = []
        cfg = merge_and_validate_config({})
        adapter = OptionalModsSettingsAdapter()
        ok = adapter.register(cfg, 'cs', on_config_updated=applied.append, get_config=lambda: cfg)
        self.assertTrue(ok)
        self.assertEqual(fake_api.registered[0], MOD_ID)
        tpl = fake_api.registered[1]
        self.assertEqual(tpl['modDisplayName'], u'nosmall — Platoon Quick Ready')
        self.assertTrue(any(c.get('type') == 'Empty' for c in tpl['column1']))
        self.assertTrue(any(c.get('type') == 'Empty' for c in tpl['column2']))
        col1_sliders = [c.get('varName') for c in tpl['column1'] if c.get('type') == 'Slider']
        self.assertEqual(col1_sliders, ['auto__delay_ms', 'auto__retry_ms', 'auto__max_retries'])
        self.assertTrue(any(c.get('tooltip', '').startswith(u'{HEADER}') for c in tpl['column1'] if c.get('tooltip')))
        self.assertTrue(any(c.get('tooltip', '').startswith(u'{HEADER}') for c in tpl['column2'] if c.get('tooltip')))
        col2_checks = [c.get('varName') for c in tpl['column2'] if c.get('type') == 'Checkbox']
        self.assertIn('smart__one_click_battle', col2_checks)
        self.assertIn('smart__require_all_ready', col2_checks)
        self.assertEqual(applied, [])

        fake_api.callback('other.mod', {'enabled': False})
        self.assertEqual(applied, [])

        fake_api.callback(
            MOD_ID,
            {
                'smart__enabled': True,
                'smart__one_click_battle': True,
                'smart__require_all_ready': True,
                'hk__combo': u'alt+q',
                'auto__delay_ms': 1500,
            },
        )
        self.assertEqual(len(applied), 1)
        self.assertTrue(applied[0]['smart_battle_button']['enabled'])
        self.assertTrue(applied[0]['smart_battle_button']['one_click_battle'])
        self.assertTrue(applied[0]['smart_battle_button']['require_all_ready'])
        self.assertEqual(applied[0]['hotkey']['combo'], 'ALT+Q')
        self.assertEqual(applied[0]['auto_open_window']['delay_seconds'], 1.5)

        adapter.unregister()
        fake_api.callback(MOD_ID, {'enabled': False})
        self.assertEqual(len(applied), 1)


if __name__ == '__main__':
    unittest.main()
