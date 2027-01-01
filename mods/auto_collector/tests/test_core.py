# -*- coding: utf-8 -*-
"""Unit tests for Auto Collector pure core logic (Python 2.7)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'gui', 'mods')))

from auto_collector import (
    DEFAULT_COLLECTOR_MODES,
    DEFAULT_CONFIG,
    DEFAULT_REMINDERS,
    safe_log,
)
from auto_collector.core import (
    CollectItem,
    CollectResult,
    ReminderItem,
    SessionGuard,
    build_interactive_message_spec,
    build_reminders_text,
    build_startup_status_text,
    build_summary_text,
    get_collector_mode,
    is_reminder_enabled,
    merge_and_validate_config,
    parse_notification_action,
    plan_scan_actions,
)
from auto_collector.config_io import load_config, resolve_config_path
from auto_collector.i18n import STRINGS, format_error_count, resolve_language, tr


class TestConfigValidation(unittest.TestCase):
    def test_defaults_when_empty(self):
        cfg = merge_and_validate_config({})
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['language'], 'auto')
        self.assertTrue(cfg['notify_on_startup'])
        self.assertTrue(cfg['startup_show_inactive'])
        self.assertTrue(cfg['notify_reminders'])
        self.assertFalse(cfg['ho_sacks_only_level1'])
        self.assertEqual(cfg['collectors'], DEFAULT_COLLECTOR_MODES)
        self.assertEqual(cfg['reminders'], DEFAULT_REMINDERS)
        self.assertEqual(cfg['collectors']['ho_friends'], 'auto')
        self.assertEqual(cfg['collectors']['crew_post_progression'], 'auto')
        self.assertEqual(cfg['collectors']['advent_calendar'], 'auto')
        self.assertEqual(cfg['collectors']['grinch_progression'], 'auto')
        self.assertEqual(cfg['collectors']['ho_sacks'], 'auto')
        self.assertEqual(cfg['collectors']['ho_gift_machine'], 'off')

    def test_invalid_values_are_clamped_and_sanitized(self):
        cfg = merge_and_validate_config({
            'enabled': 'yes',
            'language': 'sk',
            'notify_on_startup': 'nope',
            'startup_show_inactive': False,
            'notify_reminders': 'bad',
            'ho_sacks_only_level1': True,
            'initial_delay_sec': -5,
            'step_delay_sec': 999,
            'friend_step_delay_sec': True,
            'error_cooldown_sec': 5,
            'collectors': {
                'advent_calendar': 'AUTO',
                'ho_friends': 'invalid_mode',
                'future_event': 'notify',
            },
            'reminders': {
                'battle_pass_choice': False,
                'seniority_awards': 'nope',
                'future_reminder': True,
            },
            'custom_future_key': 123,
        })
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['language'], 'auto')
        self.assertTrue(cfg['notify_on_startup'])
        self.assertFalse(cfg['startup_show_inactive'])
        self.assertTrue(cfg['notify_reminders'])
        self.assertTrue(cfg['ho_sacks_only_level1'])
        self.assertEqual(cfg['initial_delay_sec'], 0.5)
        self.assertEqual(cfg['step_delay_sec'], 15.0)
        self.assertEqual(cfg['friend_step_delay_sec'], DEFAULT_CONFIG['friend_step_delay_sec'])
        self.assertEqual(cfg['error_cooldown_sec'], 30.0)
        self.assertEqual(cfg['collectors']['advent_calendar'], 'auto')
        self.assertEqual(cfg['collectors']['ho_friends'], 'auto')
        self.assertEqual(cfg['collectors']['future_event'], 'notify')
        self.assertFalse(cfg['reminders']['battle_pass_choice'])
        self.assertTrue(cfg['reminders']['seniority_awards'])
        self.assertTrue(cfg['reminders']['future_reminder'])
        self.assertEqual(cfg['custom_future_key'], 123)


class TestPlanningAndGuard(unittest.TestCase):
    def test_plan_splits_auto_notify_off_and_cooldown(self):
        cfg = merge_and_validate_config({
            'collectors': {
                'advent_calendar': 'auto',
                'ho_friends': 'notify',
                'pet_synergy': 'off',
                'clan_supply': 'auto',
            }
        })
        guard = SessionGuard()
        guard.mark_error('clan_supply', now=100.0, cooldown_sec=300.0)
        items = [
            CollectItem('advent_calendar', u'Advent', count=1),
            CollectItem('ho_friends', u'Friends', count=2),
            CollectItem('pet_synergy', u'Pet', count=1),
            CollectItem('clan_supply', u'Clan', count=1),
        ]
        auto_list, notify_list = plan_scan_actions(cfg, items, guard, now=200.0)
        self.assertEqual([i.collector_id for i in auto_list], ['advent_calendar'])
        self.assertEqual([i.collector_id for i in notify_list], ['ho_friends'])

        auto_after, _ = plan_scan_actions(cfg, items, guard, now=500.0)
        self.assertEqual([i.collector_id for i in auto_after], ['advent_calendar', 'clan_supply'])

    def test_disabled_mod_returns_off_and_empty_plan(self):
        cfg = merge_and_validate_config({'enabled': False})
        self.assertEqual(get_collector_mode(cfg, 'advent_calendar'), 'off')
        items = [CollectItem('advent_calendar', u'Advent')]
        self.assertEqual(plan_scan_actions(cfg, items, SessionGuard(), now=0.0), ([], []))

    def test_dismiss_and_shown_dedupe(self):
        guard = SessionGuard()
        items = [CollectItem('ho_friends', u'Friends', count=2, detail=u'd')]
        self.assertFalse(guard.is_dismissed(items))
        guard.mark_dismissed(items)
        self.assertTrue(guard.is_dismissed(items))
        self.assertFalse(guard.is_dismissed([CollectItem('ho_friends', u'Friends', count=3, detail=u'd')]))
        guard.clear_dismissed()
        self.assertFalse(guard.is_dismissed(items))


class TestNotificationsAndActions(unittest.TestCase):
    def test_parse_notification_action(self):
        self.assertEqual(
            parse_notification_action('ac:collect:all'),
            {'type': 'collect_all', 'collector_id': None},
        )
        self.assertEqual(
            parse_notification_action('ac:collect:ho_friends'),
            {'type': 'collect_one', 'collector_id': 'ho_friends'},
        )
        self.assertEqual(
            parse_notification_action('ac:dismiss'),
            {'type': 'dismiss', 'collector_id': None},
        )
        self.assertIsNone(parse_notification_action('securityLink'))
        self.assertIsNone(parse_notification_action('ac:collect:'))
        self.assertIsNone(parse_notification_action('ac:collect:a:b'))
        self.assertIsNone(parse_notification_action(None))

    def test_build_interactive_spec_single_and_multi(self):
        single = [CollectItem('ho_friends', u'Přátelé', count=2, detail=u'návrat do hangáru')]
        spec_one = build_interactive_message_spec(single, is_busy=False, lang='cs')
        self.assertEqual(len(spec_one['buttonsLayout']), 2)
        self.assertEqual(spec_one['buttonsLayout'][0]['type'], 'submit')
        self.assertEqual(spec_one['buttonsLayout'][0]['action'], 'ac:collect:ho_friends')
        self.assertEqual(spec_one['buttonsLayout'][0]['label'], u'Sebrat (2)')
        self.assertEqual(spec_one['buttonsLayout'][1]['type'], 'cancel')
        # Total width of both buttons must fit cleanly inside WoT Notification Center (~220px).
        total_one = spec_one['buttonsLayout'][0]['width'] + spec_one['buttonsLayout'][1]['width']
        self.assertLessEqual(total_one, 210)
        self.assertNotIn(u'href=', spec_one['message'])

        multi = single + [CollectItem('crew_post_progression', u'Posádka <X>', count=1)]
        spec_multi = build_interactive_message_spec(multi, is_busy=False, lang='cs')
        self.assertEqual(len(spec_multi['buttonsLayout']), 2)
        self.assertEqual(spec_multi['buttonsLayout'][0]['action'], 'ac:collect:all')
        self.assertIn(u'Sebrat vše (2)', spec_multi['buttonsLayout'][0]['label'])
        total_multi = spec_multi['buttonsLayout'][0]['width'] + spec_multi['buttonsLayout'][1]['width']
        self.assertLessEqual(total_multi, 210)
        self.assertIn(u'&lt;X&gt;', spec_multi['message'])
        self.assertIn(u'event:ac:collect:ho_friends', spec_multi['message'])

        spec_en = build_interactive_message_spec(multi, is_busy=False, lang='en')
        self.assertIn(u'Collect all (2)', spec_en['buttonsLayout'][0]['label'])
        self.assertEqual(spec_en['buttonsLayout'][1]['label'], u'Close')

        spec_busy = build_interactive_message_spec(multi, is_busy=True, lang='cs')
        self.assertNotIn(u'href=', spec_busy['message'])
        self.assertIn(u'Sbírám', spec_busy['buttonsLayout'][0]['label'])

    def test_resolve_language_cz_en(self):
        self.assertEqual(resolve_language('cs', lambda: 'en'), 'cs')
        self.assertEqual(resolve_language('en', lambda: 'cs'), 'en')
        self.assertEqual(resolve_language('auto', lambda: 'cs'), 'cs')
        self.assertEqual(resolve_language('auto', lambda: 'cs_CZ'), 'cs')
        self.assertEqual(resolve_language('auto', lambda: 'en'), 'en')
        self.assertEqual(resolve_language('auto', lambda: 'de'), 'en')

        def boom():
            raise RuntimeError('no helpers')

        self.assertEqual(resolve_language('auto', boom), 'en')
        self.assertEqual(tr('unknown_lang', 'btn.close'), u'Close')

    def test_build_startup_status_text_all_states_and_merged_results(self):
        statuses = [
            ('advent_calendar', u'Adventní kalendář', 'auto', True),
            ('ho_friends', u'Holiday Ops — přátelé', 'notify', True),
            ('grinch_progression', u'Zimní nájezd', 'auto', False),
            ('ho_sacks', u'Pytle', 'off', True),
            ('clan_supply', u'Klan — Mise turnusu', 'auto', True),
        ]
        results = [CollectResult('advent_calendar', u'Adventní kalendář', 'ok', summary=u'Okénko 30')]
        cs_text = build_startup_status_text(statuses, results=results, lang='cs', show_inactive=True)

        # Group order: permanent -> holiday_ops -> seasonal.
        idx_perm = cs_text.index(u'<b>Stálé</b>')
        idx_ho = cs_text.index(u'<b>Holiday Ops</b>')
        idx_seas = cs_text.index(u'<b>Sezónní akce</b>')
        self.assertLess(idx_perm, idx_ho)
        self.assertLess(idx_ho, idx_seas)

        # Only native Scaleform bullet U+2022 is allowed (no broken circle/cross glyphs).
        self.assertIn(u'•', cs_text)
        self.assertNotIn(u'●', cs_text)
        self.assertNotIn(u'○', cs_text)
        self.assertNotIn(u'✕', cs_text)

        self.assertIn(u'#69B84E', cs_text)
        self.assertIn(u'#F2C94C', cs_text)
        self.assertIn(u'#8C8C8C', cs_text)
        self.assertIn(u'#D9534F', cs_text)
        self.assertIn(u'automat', cs_text)
        self.assertIn(u'na klik', cs_text)
        self.assertIn(u'neaktivní', cs_text)
        self.assertIn(u'vypnuto', cs_text)
        self.assertIn(u'<b>Sebráno</b>', cs_text)
        self.assertIn(u'Okénko 30', cs_text)
        self.assertNotIn(u'Sebráno:', cs_text)

        # show_inactive=False hides inactive items and omits groups that become empty.
        cs_active_only = build_startup_status_text(
            [('grinch_progression', u'Zimní nájezd', 'auto', False),
             ('clan_supply', u'Klan', 'auto', True)],
            lang='cs',
            show_inactive=False,
        )
        self.assertIn(u'<b>Stálé</b>', cs_active_only)
        self.assertNotIn(u'<b>Sezónní akce</b>', cs_active_only)
        self.assertNotIn(u'Zimní nájezd', cs_active_only)

        en_text = build_startup_status_text(statuses, results=None, lang='en', show_inactive=True)
        self.assertIn(u'<b>Permanent</b>', en_text)
        self.assertIn(u'<b>Seasonal events</b>', en_text)
        self.assertIn(u'auto', en_text)
        self.assertIn(u'on click', en_text)
        self.assertIn(u'inactive', en_text)
        self.assertIn(u'off', en_text)
        self.assertNotIn(u'Collected:', en_text)

    def test_reminders_helpers_and_guard_dedupe(self):
        cfg = merge_and_validate_config({
            'reminders': {'battle_pass_choice': True, 'personal_missions': False}
        })
        self.assertTrue(is_reminder_enabled(cfg, 'battle_pass_choice'))
        self.assertFalse(is_reminder_enabled(cfg, 'personal_missions'))
        cfg_global_off = merge_and_validate_config({'notify_reminders': False})
        self.assertFalse(is_reminder_enabled(cfg_global_off, 'battle_pass_choice'))
        cfg_mod_off = merge_and_validate_config({'enabled': False})
        self.assertFalse(is_reminder_enabled(cfg_mod_off, 'battle_pass_choice'))

        self.assertIsNone(build_reminders_text([], lang='cs'))
        items = [ReminderItem('battle_pass_choice', u'Battle Pass <1>', dedupe_key=u'bp:1')]
        rendered = build_reminders_text(items, lang='cs')
        self.assertNotIn(u'Vyžaduje tvůj výběr', rendered)
        self.assertEqual(rendered, u'• Battle Pass &lt;1&gt;')

        guard = SessionGuard()
        self.assertFalse(guard.was_reminders_shown(items))
        guard.mark_reminders_shown(items)
        self.assertTrue(guard.was_reminders_shown(items))
        self.assertFalse(guard.was_reminders_shown([ReminderItem('battle_pass_choice', u'BP 2', dedupe_key=u'bp:2')]))
        guard.clear_reminders_shown()
        self.assertFalse(guard.was_reminders_shown(items))

    def test_build_summary_text(self):
        self.assertIsNone(build_summary_text([CollectResult('a', u'A', 'skipped')]))
        text = build_summary_text([
            CollectResult('a', u'A', 'ok', summary=u'Hotovo A'),
            CollectResult('ho_friends', u'Přátelé', 'error', error=u'timeout'),
        ], lang='cs')
        self.assertNotIn(u'Auto Collector', text)
        self.assertIn(u'<b>Sebráno</b>', text)
        self.assertIn(u'<b>Nepodařilo se</b>', text)
        self.assertIn(u'• Hotovo A', text)
        self.assertIn(u'• Přátelé — timeout', text)
        self.assertNotIn(u':', text)

    def test_notification_width_and_style_audit_all_languages(self):
        import re

        tag_re = re.compile(r'<[^>]+>')
        forbidden_glyphs = (u'●', u'○', u'✕')

        for lang in ('cs', 'en'):
            table = STRINGS[lang]
            for err_count in (1, 2, 5):
                sample_kwargs = {
                    'count': 99,
                    'ok': 9,
                    'err_text': format_error_count(lang, err_count),
                    'remaining': 99,
                    'days': u'30, 31',
                }
                lines = []
                for key, tmpl in table.items():
                    if key.startswith('tree.'):
                        # Worst-case startup tree line (2 leading spaces + bullet + inactive label).
                        lines.append((key, u'  • %s — %s' % (tmpl, tr(lang, 'status.inactive'))))
                        # Worst-case interactive multi line with [Collect] link.
                        lines.append(
                            (
                                key + ':interactive',
                                u'• %s (2) %s' % (tmpl, tr(lang, 'btn.collect_inline')),
                            )
                        )
                    elif key.startswith('ok.'):
                        rendered = tmpl.format(**sample_kwargs)
                        lines.append((key, u'• %s' % rendered))
                    elif key.startswith('reminder.'):
                        rendered = tmpl.format(**sample_kwargs)
                        lines.append((key, u'• %s' % rendered))
                    elif key in ('manual.nothing_found', 'summary.collected', 'summary.failed'):
                        lines.append((key, tmpl))

                for key, raw_line in lines:
                    plain = tag_re.sub(u'', raw_line)
                    self.assertLessEqual(
                        len(plain),
                        35,
                        '[%s] %s exceeds 35 chars (%d): %s' % (lang, key, len(plain), plain),
                    )
                    self.assertNotIn(
                        u':',
                        plain,
                        '[%s] %s must not contain colon: %s' % (lang, key, plain),
                    )
                    self.assertLessEqual(
                        plain.count(u'—'),
                        1,
                        '[%s] %s has multiple em-dashes: %s' % (lang, key, plain),
                    )
                    for glyph in forbidden_glyphs:
                        self.assertNotIn(glyph, plain, '[%s] %s contains broken glyph' % (lang, key))

    def test_format_error_count_pluralization(self):
        self.assertEqual(format_error_count('cs', 1), u'1 chyba')
        self.assertEqual(format_error_count('cs', 2), u'2 chyby')
        self.assertEqual(format_error_count('cs', 4), u'4 chyby')
        self.assertEqual(format_error_count('cs', 5), u'5 chyb')
        self.assertEqual(format_error_count('cs', 0), u'0 chyb')
        self.assertEqual(format_error_count('en', 1), u'1 err')
        self.assertEqual(format_error_count('en', 3), u'3 err')

    def test_safe_log_handles_czech_unicode_without_error(self):
        import StringIO
        old_stdout = sys.stdout
        buf = StringIO.StringIO()
        sys.stdout = buf
        try:
            safe_log(u'Adventní kalendář — Měšec')
            safe_log('plain ascii message')
            safe_log(12345)
        finally:
            sys.stdout = old_stdout
        out = buf.getvalue()
        self.assertIsInstance(out, str)
        self.assertIn(u'Adventní kalendář — Měšec'.encode('utf-8'), out)
        self.assertIn('plain ascii message', out)
        self.assertIn('12345', out)


class TestConfigPathAndMigration(unittest.TestCase):
    def test_resolve_config_path_unicode_and_fallback(self):
        prefs_utf8 = u'/tmp/Jiří/Wargaming.net/WorldOfTanks/preferences.xml'.encode('utf-8')
        resolved = resolve_config_path(prefs_path_fn=lambda: prefs_utf8, fallback_path=u'fallback.json')
        self.assertIsInstance(resolved, unicode)
        self.assertTrue(resolved.endswith(os.path.join(u'mods', u'nosmall', u'auto_collector', u'config.json')))
        self.assertIn(u'Jiří', resolved)

        def boom():
            raise RuntimeError('no prefs')

        self.assertEqual(resolve_config_path(prefs_path_fn=boom, fallback_path=u'fallback.json'), u'fallback.json')
        self.assertEqual(resolve_config_path(prefs_path_fn=lambda: None, fallback_path=u'fallback.json'), u'fallback.json')

    def test_migrates_legacy_config_once_without_overwriting_primary(self):
        import io
        import json
        import shutil
        import tempfile

        tmpdir = tempfile.mkdtemp()
        try:
            legacy = os.path.join(tmpdir, 'legacy', 'config.json')
            primary = os.path.join(tmpdir, 'appdata', 'config.json')
            os.makedirs(os.path.dirname(legacy))
            with io.open(legacy, 'w', encoding='utf-8') as fh:
                fh.write(u'{"debug_log": true, "collectors": {"ho_gift_machine": "auto"}}\n')

            logs = []
            cfg = load_config(primary, logger=logs.append, legacy_path=legacy)
            self.assertTrue(os.path.isfile(primary))
            self.assertTrue(cfg['debug_log'])
            self.assertEqual(cfg['collectors']['ho_gift_machine'], 'auto')
            self.assertTrue(any(u'Migrated config from legacy path' in m for m in logs))

            # Subsequent load keeps primary even if legacy changes.
            with io.open(legacy, 'w', encoding='utf-8') as fh:
                fh.write(u'{"debug_log": false, "collectors": {"ho_gift_machine": "off"}}\n')
            cfg2 = load_config(primary, logger=logs.append, legacy_path=legacy)
            self.assertTrue(cfg2['debug_log'])
            self.assertEqual(cfg2['collectors']['ho_gift_machine'], 'auto')
        finally:
            shutil.rmtree(tmpdir)


if __name__ == '__main__':
    unittest.main()
