# -*- coding: utf-8 -*-
"""Python 2.7 unit tests for Pure Core and config_io."""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest

SRC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(SRC_ROOT, 'gui', 'mods'))

from platoon_quick_ready import DEFAULT_CONFIG, safe_log  # noqa: E402
from platoon_quick_ready.config_io import load_config, resolve_config_path  # noqa: E402
from platoon_quick_ready.core import (  # noqa: E402
    BUTTON_MODE_NATIVE,
    BUTTON_MODE_ONE_CLICK_BATTLE,
    BUTTON_MODE_READY_ACTIVE,
    BUTTON_MODE_READY_COOLDOWN,
    BUTTON_MODE_WAIT_FOR_MEMBERS,
    evaluate_battle_button_mode,
    is_not_ready_restriction,
    merge_and_validate_config,
    parse_hotkey_combo,
    should_auto_open,
    should_match_hotkey,
    should_override_battle_button,
    should_toggle_ready,
)


class TestConfigValidation(unittest.TestCase):
    def test_defaults_on_invalid_root(self):
        self.assertEqual(merge_and_validate_config(None), DEFAULT_CONFIG)
        self.assertEqual(merge_and_validate_config([]), DEFAULT_CONFIG)
        self.assertNotIn('bypass_ready_cooldown', DEFAULT_CONFIG)
        self.assertEqual(DEFAULT_CONFIG['hotkey']['combo'], 'ALT+Q')
        self.assertFalse(DEFAULT_CONFIG['hotkey']['only_set_ready'])
        self.assertTrue(DEFAULT_CONFIG['auto_open_window']['only_when_commander'])
        self.assertFalse(DEFAULT_CONFIG['smart_battle_button']['enabled'])
        self.assertFalse(DEFAULT_CONFIG['smart_battle_button']['one_click_battle'])
        self.assertFalse(DEFAULT_CONFIG['smart_battle_button']['require_all_ready'])

    def test_clamps_out_of_range_values(self):
        cfg = merge_and_validate_config({
            'auto_open_window': {
                'delay_seconds': 999,
                'retry_delay_seconds': -1,
                'max_retries': 500,
                'enabled': 'not-a-bool',
            },
            'hotkey': {
                'combo': '  ctrl+r  ',
                'only_set_ready': True,
            },
            'smart_battle_button': {
                'enabled': True,
                'one_click_battle': True,
                'require_all_ready': True,
                'skip_ammo_check': True,
            },
        })
        self.assertEqual(cfg['auto_open_window']['delay_seconds'], 10.0)
        self.assertEqual(cfg['auto_open_window']['retry_delay_seconds'], 0.1)
        self.assertEqual(cfg['auto_open_window']['max_retries'], 20)
        self.assertTrue(cfg['auto_open_window']['enabled'])
        self.assertEqual(cfg['hotkey']['combo'], 'ctrl+r')
        self.assertTrue(cfg['hotkey']['only_set_ready'])
        self.assertTrue(cfg['smart_battle_button']['enabled'])
        self.assertTrue(cfg['smart_battle_button']['one_click_battle'])
        self.assertTrue(cfg['smart_battle_button']['require_all_ready'])
        self.assertTrue(cfg['smart_battle_button']['skip_ammo_check'])

    def test_bool_is_not_coerced_to_float_or_int(self):
        cfg = merge_and_validate_config({
            'auto_open_window': {
                'delay_seconds': True,
                'max_retries': False,
            },
        })
        self.assertEqual(
            cfg['auto_open_window']['delay_seconds'],
            DEFAULT_CONFIG['auto_open_window']['delay_seconds'],
        )
        self.assertEqual(
            cfg['auto_open_window']['max_retries'],
            DEFAULT_CONFIG['auto_open_window']['max_retries'],
        )

    def test_nan_and_inf_fallback_to_defaults(self):
        for bad in (float('nan'), 'nan', float('inf'), '-inf'):
            cfg = merge_and_validate_config({
                'auto_open_window': {
                    'delay_seconds': bad,
                    'retry_delay_seconds': bad,
                },
            })
            self.assertEqual(
                cfg['auto_open_window']['delay_seconds'],
                DEFAULT_CONFIG['auto_open_window']['delay_seconds'],
            )
            self.assertEqual(
                cfg['auto_open_window']['retry_delay_seconds'],
                DEFAULT_CONFIG['auto_open_window']['retry_delay_seconds'],
            )


class TestHotkeyParsingAndMatching(unittest.TestCase):
    def test_parse_valid_combos(self):
        self.assertEqual(
            parse_hotkey_combo('ALT+Q'),
            {'alt': True, 'ctrl': False, 'shift': False, 'key_attr': 'KEY_Q'},
        )
        self.assertEqual(
            parse_hotkey_combo('ctrl + shift + f8'),
            {'alt': False, 'ctrl': True, 'shift': True, 'key_attr': 'KEY_F8'},
        )
        self.assertEqual(
            parse_hotkey_combo('KEY_F9'),
            {'alt': False, 'ctrl': False, 'shift': False, 'key_attr': 'KEY_F9'},
        )

    def test_parse_invalid_or_empty_combos(self):
        self.assertIsNone(parse_hotkey_combo(''))
        self.assertIsNone(parse_hotkey_combo('ALT+CTRL'))
        self.assertIsNone(parse_hotkey_combo('ALT+R+T'))
        self.assertIsNone(parse_hotkey_combo('ALT+;rm'))

    def test_match_hotkey(self):
        combo = parse_hotkey_combo('ALT+Q')
        self.assertTrue(
            should_match_hotkey(combo, 16, 16, True, False, True, False, False)
        )
        # Czech AltGr sends CTRL+ALT and must not match ALT+Q.
        self.assertFalse(
            should_match_hotkey(combo, 16, 16, True, False, True, True, False)
        )
        self.assertFalse(
            should_match_hotkey(combo, 16, 16, True, True, True, False, False)
        )
        self.assertFalse(
            should_match_hotkey(combo, 16, 16, False, False, True, False, False)
        )


class TestDecisionLogic(unittest.TestCase):
    def test_auto_open_after_battle_when_not_ready(self):
        cfg = merge_and_validate_config({})
        self.assertTrue(
            should_auto_open(cfg, 'after_battle', True, False, False, False, True, False, True)
        )
        self.assertFalse(
            should_auto_open(cfg, 'after_battle', True, False, False, False, True, True, True)
        )
        self.assertFalse(
            should_auto_open(cfg, 'after_battle', True, False, False, True, True, False, True)
        )
        self.assertFalse(
            should_auto_open(cfg, 'lobby_enter', True, False, False, False, True, False, True)
        )
        # Skip when alone in platoon or while post-battle results are visible
        self.assertFalse(
            should_auto_open(
                cfg, 'after_battle', True, False, False, False, True, False, True, occupied_slots=1
            )
        )
        self.assertFalse(
            should_auto_open(
                cfg, 'after_battle', True, False, False, False, True, False, True, in_post_battle=True
            )
        )

    def test_auto_open_commander_filter(self):
        cfg_default = merge_and_validate_config({})
        self.assertFalse(
            should_auto_open(cfg_default, 'after_battle', True, False, False, False, True, False, False)
        )
        self.assertTrue(
            should_auto_open(cfg_default, 'after_battle', True, False, False, False, True, False, True)
        )
        cfg_member = merge_and_validate_config({
            'auto_open_window': {'only_when_commander': False},
        })
        self.assertTrue(
            should_auto_open(cfg_member, 'after_battle', True, False, False, False, True, False, False)
        )

    def test_hotkey_toggle_guards(self):
        cfg = merge_and_validate_config({})
        self.assertTrue(
            should_toggle_ready(cfg, True, False, True, False, False, False, True, False)
        )
        self.assertTrue(
            should_toggle_ready(cfg, True, False, True, False, False, False, True, True)
        )
        # Always respect server/client 5s cooldown
        self.assertFalse(
            should_toggle_ready(cfg, True, False, True, False, False, True, True, False)
        )
        self.assertFalse(
            should_toggle_ready(cfg, True, True, True, False, False, False, True, False)
        )
        self.assertFalse(
            should_toggle_ready(cfg, True, False, True, True, False, False, True, False)
        )

        only_ready = merge_and_validate_config({'hotkey': {'only_set_ready': True}})
        self.assertFalse(
            should_toggle_ready(only_ready, True, False, True, False, False, False, True, True)
        )
        # Setting ready requires valid vehicle, slot, and not in arena; unreadying ignores vehicle_ready
        self.assertFalse(
            should_toggle_ready(
                cfg, True, False, True, False, False, False, True, False, vehicle_ready=False
            )
        )
        self.assertTrue(
            should_toggle_ready(
                cfg, True, False, True, False, False, False, True, True, vehicle_ready=False
            )
        )
        self.assertFalse(
            should_toggle_ready(
                cfg, True, False, True, False, False, False, True, False, in_slot=False
            )
        )
        self.assertFalse(
            should_toggle_ready(
                cfg, True, False, True, False, False, False, True, False, in_arena=True
            )
        )

    def test_smart_battle_button_override(self):
        cfg_off = merge_and_validate_config({})
        self.assertFalse(
            should_override_battle_button(
                cfg_off, True, False, False, True, False, True, False, True, False, True
            )
        )

        cfg_on = merge_and_validate_config({
            'smart_battle_button': {'enabled': True},
        })
        # Commander/member not ready, tank valid, blocked by NOT_READY_IN_SLOTS -> override
        self.assertTrue(
            should_override_battle_button(
                cfg_on, True, False, False, True, False, True, False, True, False, True
            )
        )
        # Respect cooldown
        self.assertFalse(
            should_override_battle_button(
                cfg_on, True, False, False, True, True, True, False, True, False, True
            )
        )
        # Already ready -> leave native Battle button
        self.assertFalse(
            should_override_battle_button(
                cfg_on, True, False, False, True, False, True, True, True, False, True
            )
        )
        # Native button already valid (e.g. commander ready to start battle) -> leave native
        self.assertFalse(
            should_override_battle_button(
                cfg_on, True, False, False, True, False, True, False, True, True, False
            )
        )
        # Own vehicle invalid -> keep disabled
        self.assertFalse(
            should_override_battle_button(
                cfg_on, True, False, False, True, False, True, False, False, False, True
            )
        )
        # Different restriction -> keep native
        self.assertFalse(
            should_override_battle_button(
                cfg_on, True, False, False, True, False, True, False, True, False, False
            )
        )

    def test_evaluate_battle_button_modes(self):
        cfg_basic = merge_and_validate_config({
            'smart_battle_button': {'enabled': True},
        })
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_basic, True, False, False, True, True, True, True, False, True, False, True
            ),
            BUTTON_MODE_READY_COOLDOWN,
        )
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_basic, True, False, False, True, False, True, True, False, True, False, True,
                all_others_ready=True,
            ),
            BUTTON_MODE_READY_ACTIVE,
        )

        cfg_full = merge_and_validate_config({
            'smart_battle_button': {
                'enabled': True,
                'one_click_battle': True,
                'require_all_ready': True,
            },
        })
        # Commander not ready, all others ready -> one-click battle
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_full, True, False, False, True, False, True, True, False, True, False, True,
                is_unit_not_full=False, occupied_slots=2, all_others_ready=True, any_other_in_arena=False,
            ),
            BUTTON_MODE_ONE_CLICK_BATTLE,
        )
        # UNIT_NOT_FULL blocks one-click battle -> ready_active only
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_full, True, False, False, True, False, True, True, False, True, False, True,
                is_unit_not_full=True, occupied_slots=2, all_others_ready=True, any_other_in_arena=False,
            ),
            BUTTON_MODE_READY_ACTIVE,
        )
        # Other member still in arena blocks one-click battle
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_full, True, False, False, True, False, True, True, False, True, False, True,
                is_unit_not_full=False, occupied_slots=2, all_others_ready=True, any_other_in_arena=True,
            ),
            BUTTON_MODE_READY_ACTIVE,
        )
        # Commander already ready while member not ready -> wait_for_members
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_full, True, False, False, True, False, True, True, True, True, True, False,
                occupied_slots=2, all_others_ready=False, any_other_in_arena=False,
            ),
            BUTTON_MODE_WAIT_FOR_MEMBERS,
        )
        # Commander ready and all members ready -> native Battle!
        self.assertEqual(
            evaluate_battle_button_mode(
                cfg_full, True, False, False, True, False, True, True, True, True, True, False,
                occupied_slots=2, all_others_ready=True, any_other_in_arena=False,
            ),
            BUTTON_MODE_NATIVE,
        )

    def test_is_not_ready_restriction(self):
        # NOT_READY_IN_SLOTS (1) applies to both commander and member
        self.assertTrue(is_not_ready_restriction(1, True, 1, 33, 43))
        self.assertTrue(is_not_ready_restriction(1, False, 1, 33, 43))
        # UNIT_NOT_FULL (43) applies to both commander and member
        self.assertTrue(is_not_ready_restriction(43, True, 1, 33, 43))
        self.assertTrue(is_not_ready_restriction(43, False, 1, 33, 43))
        # COMMANDER_VEHICLE_NOT_SELECTED (33) applies only to commander
        self.assertTrue(is_not_ready_restriction(33, True, 1, 33, 43))
        self.assertFalse(is_not_ready_restriction(33, False, 1, 33, 43))
        # Other restriction codes never match
        self.assertFalse(is_not_ready_restriction(2, True, 1, 33, 43))
        self.assertFalse(is_not_ready_restriction(None, True, 1, 33, 43))


class TestConfigIO(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir)

    def test_creates_readable_utf8_default_and_migrates_old_config(self):
        cfg_path = os.path.join(self.tmpdir, 'nested', 'config.json')
        loaded = load_config(cfg_path)
        self.assertEqual(loaded, DEFAULT_CONFIG)
        with io.open(cfg_path, 'r', encoding='utf-8') as handle:
            text = handle.read()
        self.assertIn(u'Připraven', text)
        self.assertIn(u'_comments', text)

        # Simulate older v0.2.0 config preserving user combo while dropping removed bypass_ready_cooldown
        with io.open(cfg_path, 'w', encoding='utf-8') as handle:
            handle.write(u'{"enabled": true, "bypass_ready_cooldown": true, "hotkey": {"combo": "ALT+Q"}}\n')
        migrated = load_config(cfg_path)
        self.assertEqual(migrated['hotkey']['combo'], 'ALT+Q')
        self.assertNotIn('bypass_ready_cooldown', migrated)
        self.assertFalse(migrated['hotkey']['only_set_ready'])
        self.assertFalse(migrated['smart_battle_button']['enabled'])
        self.assertIn('_comments', migrated)

        # Recovers safely from broken JSON
        with io.open(cfg_path, 'w', encoding='utf-8') as handle:
            handle.write(u'{invalid json')
        recovered = load_config(cfg_path)
        self.assertEqual(recovered, DEFAULT_CONFIG)

    def test_resolve_config_path_unicode_and_legacy_migration(self):
        prefs_utf8 = u'/tmp/Jiří/Wargaming.net/WorldOfTanks/preferences.xml'.encode('utf-8')
        resolved = resolve_config_path(prefs_path_fn=lambda: prefs_utf8, fallback_path=u'fallback.json')
        self.assertIsInstance(resolved, unicode)
        self.assertTrue(resolved.endswith(os.path.join(u'mods', u'nosmall', u'platoon_quick_ready', u'config.json')))
        self.assertIn(u'Jiří', resolved)

        def boom():
            raise RuntimeError('no prefs')

        self.assertEqual(resolve_config_path(prefs_path_fn=boom, fallback_path=u'fallback.json'), u'fallback.json')

        legacy = os.path.join(self.tmpdir, 'legacy', 'config.json')
        primary = os.path.join(self.tmpdir, 'appdata', 'config.json')
        os.makedirs(os.path.dirname(legacy))
        with io.open(legacy, 'w', encoding='utf-8') as handle:
            handle.write(u'{"enabled": true, "hotkey": {"combo": "F8"}}\n')

        logs = []
        migrated = load_config(primary, logger=logs.append, legacy_path=legacy)
        self.assertTrue(os.path.isfile(primary))
        self.assertEqual(migrated['hotkey']['combo'], 'F8')
        self.assertTrue(any(u'Migrated config from legacy path' in m for m in logs))

        # Primary is never overwritten by legacy on later loads.
        with io.open(legacy, 'w', encoding='utf-8') as handle:
            handle.write(u'{"enabled": false, "hotkey": {"combo": "F9"}}\n')
        second = load_config(primary, logger=logs.append, legacy_path=legacy)
        self.assertTrue(second['enabled'])
        self.assertEqual(second['hotkey']['combo'], 'F8')

    def test_safe_log_handles_unicode_paths(self):
        import StringIO
        old_stdout = sys.stdout
        buf = StringIO.StringIO()
        sys.stdout = buf
        try:
            safe_log(u'Migrated config -> C:\\Users\\Jiří\\AppData\\config.json')
        finally:
            sys.stdout = old_stdout
        out = buf.getvalue()
        self.assertIsInstance(out, str)
        self.assertIn(u'Jiří'.encode('utf-8'), out)


if __name__ == '__main__':
    unittest.main()
