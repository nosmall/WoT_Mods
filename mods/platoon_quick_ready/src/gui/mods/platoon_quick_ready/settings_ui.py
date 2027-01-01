# -*- coding: utf-8 -*-
"""Optional soft-import adapter for ModsSettingsAPI (zero hard dependency).

If ModsSettingsAPI is absent or incompatible with a future WoT patch,
Platoon Quick Ready silently continues running from config.json alone.
"""

from __future__ import unicode_literals

from . import MOD_ID
from .core import merge_and_validate_config, parse_hotkey_combo
from .i18n import tr


def _fmt_tooltip(header, body):
    return u'{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _spacer(templates, height=10):
    empty_fn = getattr(templates, 'createEmpty', None)
    if callable(empty_fn):
        return empty_fn(height=height)
    return None


def config_to_msa_settings(config):
    """Flatten validated Platoon Quick Ready config into ModsSettingsAPI values."""
    auto = config.get('auto_open_window', {})
    hk = config.get('hotkey', {})
    smart = config.get('smart_battle_button', {})
    return {
        'enabled': bool(config.get('enabled', True)),
        'debug_log': bool(config.get('debug_log', False)),
        'auto__enabled': bool(auto.get('enabled', True)),
        'auto__after_battle': bool(auto.get('after_battle', True)),
        'auto__on_lobby_enter': bool(auto.get('on_lobby_enter', False)),
        'auto__only_when_not_ready': bool(auto.get('only_when_not_ready', True)),
        'auto__only_when_commander': bool(auto.get('only_when_commander', True)),
        'auto__delay_ms': int(round(float(auto.get('delay_seconds', 0.8)) * 1000.0)),
        'auto__retry_ms': int(round(float(auto.get('retry_delay_seconds', 0.5)) * 1000.0)),
        'auto__max_retries': int(auto.get('max_retries', 6)),
        'hk__enabled': bool(hk.get('enabled', True)),
        'hk__combo': unicode(hk.get('combo', u'ALT+Q')),
        'hk__only_set_ready': bool(hk.get('only_set_ready', False)),
        'hk__skip_ammo_check': bool(hk.get('skip_ammo_check', False)),
        'smart__enabled': bool(smart.get('enabled', False)),
        'smart__one_click_battle': bool(smart.get('one_click_battle', False)),
        'smart__require_all_ready': bool(smart.get('require_all_ready', False)),
        'smart__skip_ammo_check': bool(smart.get('skip_ammo_check', False)),
    }


def apply_msa_settings_to_config(current_config, msa_settings):
    """Apply flat ModsSettingsAPI values onto config.json structure safely."""
    candidate = merge_and_validate_config(current_config)
    if not isinstance(msa_settings, dict):
        return candidate

    if isinstance(msa_settings.get('enabled'), bool):
        candidate['enabled'] = msa_settings['enabled']
    if isinstance(msa_settings.get('debug_log'), bool):
        candidate['debug_log'] = msa_settings['debug_log']

    auto = dict(candidate['auto_open_window'])
    for flat_key, cfg_key in (
        ('auto__enabled', 'enabled'),
        ('auto__after_battle', 'after_battle'),
        ('auto__on_lobby_enter', 'on_lobby_enter'),
        ('auto__only_when_not_ready', 'only_when_not_ready'),
        ('auto__only_when_commander', 'only_when_commander'),
    ):
        if isinstance(msa_settings.get(flat_key), bool):
            auto[cfg_key] = msa_settings[flat_key]
    if 'auto__delay_ms' in msa_settings and not isinstance(msa_settings['auto__delay_ms'], bool):
        try:
            auto['delay_seconds'] = float(msa_settings['auto__delay_ms']) / 1000.0
        except (TypeError, ValueError):
            pass
    if 'auto__retry_ms' in msa_settings and not isinstance(msa_settings['auto__retry_ms'], bool):
        try:
            auto['retry_delay_seconds'] = float(msa_settings['auto__retry_ms']) / 1000.0
        except (TypeError, ValueError):
            pass
    if 'auto__max_retries' in msa_settings and not isinstance(msa_settings['auto__max_retries'], bool):
        auto['max_retries'] = msa_settings['auto__max_retries']
    candidate['auto_open_window'] = auto

    hk = dict(candidate['hotkey'])
    if isinstance(msa_settings.get('hk__enabled'), bool):
        hk['enabled'] = msa_settings['hk__enabled']
    if isinstance(msa_settings.get('hk__only_set_ready'), bool):
        hk['only_set_ready'] = msa_settings['hk__only_set_ready']
    if isinstance(msa_settings.get('hk__skip_ammo_check'), bool):
        hk['skip_ammo_check'] = msa_settings['hk__skip_ammo_check']
    if isinstance(msa_settings.get('hk__combo'), basestring):
        raw_combo = msa_settings['hk__combo'].strip()
        if raw_combo == '' or parse_hotkey_combo(raw_combo) is not None:
            hk['combo'] = raw_combo.upper()
    candidate['hotkey'] = hk

    smart = dict(candidate['smart_battle_button'])
    for flat_key, cfg_key in (
        ('smart__enabled', 'enabled'),
        ('smart__one_click_battle', 'one_click_battle'),
        ('smart__require_all_ready', 'require_all_ready'),
        ('smart__skip_ammo_check', 'skip_ammo_check'),
    ):
        if isinstance(msa_settings.get(flat_key), bool):
            smart[cfg_key] = msa_settings[flat_key]
    candidate['smart_battle_button'] = smart

    return merge_and_validate_config(candidate)


def _build_template(templates, config, lang):
    flat = config_to_msa_settings(config)

    column1 = [
        templates.createLabel(tr(lang, 'ui.sec_auto_open')),
        templates.createCheckbox(
            tr(lang, 'ui.auto_enabled'),
            'auto__enabled',
            flat['auto__enabled'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_enabled'), tr(lang, 'tip.auto_enabled')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.auto_after_battle'),
            'auto__after_battle',
            flat['auto__after_battle'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_after_battle'), tr(lang, 'tip.auto_after_battle')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.auto_lobby_enter'),
            'auto__on_lobby_enter',
            flat['auto__on_lobby_enter'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_lobby_enter'), tr(lang, 'tip.auto_lobby_enter')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.auto_only_not_ready'),
            'auto__only_when_not_ready',
            flat['auto__only_when_not_ready'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_only_not_ready'), tr(lang, 'tip.auto_only_not_ready')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.auto_only_commander'),
            'auto__only_when_commander',
            flat['auto__only_when_commander'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_only_commander'), tr(lang, 'tip.auto_only_commander')),
        ),
    ]
    sp1 = _spacer(templates, 10)
    if sp1 is not None:
        column1.append(sp1)
    column1.extend([
        templates.createSlider(
            tr(lang, 'ui.auto_delay_ms'),
            'auto__delay_ms',
            flat['auto__delay_ms'],
            0,
            10000,
            100,
            format='{{value}} ms',
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_delay_ms'), tr(lang, 'tip.auto_delay_ms')),
            width=220,
        ),
        templates.createSlider(
            tr(lang, 'ui.auto_retry_ms'),
            'auto__retry_ms',
            flat['auto__retry_ms'],
            100,
            5000,
            100,
            format='{{value}} ms',
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_retry_ms'), tr(lang, 'tip.auto_retry_ms')),
            width=220,
        ),
        templates.createSlider(
            tr(lang, 'ui.auto_max_retries'),
            'auto__max_retries',
            flat['auto__max_retries'],
            0,
            20,
            1,
            format='{{value}}x',
            tooltip=_fmt_tooltip(tr(lang, 'ui.auto_max_retries'), tr(lang, 'tip.auto_max_retries')),
            width=220,
        ),
    ])

    column2 = [
        templates.createLabel(tr(lang, 'ui.sec_hotkey')),
        templates.createCheckbox(
            tr(lang, 'ui.hk_enabled'),
            'hk__enabled',
            flat['hk__enabled'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.hk_enabled'), tr(lang, 'tip.hk_enabled')),
        ),
        templates.createInput(
            tr(lang, 'ui.hk_combo'),
            'hk__combo',
            flat['hk__combo'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.hk_combo'), tr(lang, 'tip.hk_combo')),
            width=150,
        ),
        templates.createCheckbox(
            tr(lang, 'ui.hk_only_ready'),
            'hk__only_set_ready',
            flat['hk__only_set_ready'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.hk_only_ready'), tr(lang, 'tip.hk_only_ready')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.hk_skip_ammo'),
            'hk__skip_ammo_check',
            flat['hk__skip_ammo_check'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.hk_skip_ammo'), tr(lang, 'tip.hk_skip_ammo')),
        ),
    ]
    sp2 = _spacer(templates, 12)
    if sp2 is not None:
        column2.append(sp2)
    column2.extend([
        templates.createLabel(tr(lang, 'ui.sec_smart_btn')),
        templates.createCheckbox(
            tr(lang, 'ui.smart_enabled'),
            'smart__enabled',
            flat['smart__enabled'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.smart_enabled'), tr(lang, 'tip.smart_enabled')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.smart_one_click'),
            'smart__one_click_battle',
            flat['smart__one_click_battle'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.smart_one_click'), tr(lang, 'tip.smart_one_click')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.smart_require_all'),
            'smart__require_all_ready',
            flat['smart__require_all_ready'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.smart_require_all'), tr(lang, 'tip.smart_require_all')),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.smart_skip_ammo'),
            'smart__skip_ammo_check',
            flat['smart__skip_ammo_check'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.smart_skip_ammo'), tr(lang, 'tip.smart_skip_ammo')),
        ),
    ])
    sp3 = _spacer(templates, 12)
    if sp3 is not None:
        column2.append(sp3)
    column2.append(
        templates.createCheckbox(
            tr(lang, 'ui.debug_log'),
            'debug_log',
            flat['debug_log'],
            tooltip=_fmt_tooltip(tr(lang, 'ui.debug_log'), tr(lang, 'tip.debug_log')),
        )
    )

    return {
        'modDisplayName': tr(lang, 'ui.mod_title'),
        'enabled': flat['enabled'],
        'column1': column1,
        'column2': column2,
    }


class OptionalModsSettingsAdapter(object):
    """Soft-import bridge to ModsSettingsAPI where config.json stays authoritative."""

    def __init__(self, logger=None, debug_logger=None):
        self._logger = logger or (lambda msg: None)
        self._debug = debug_logger or (lambda msg: None)
        self._api = None
        self._registered = False
        self._syncing = False
        self._on_config_updated = None
        self._get_config = None

    def register(self, config, lang, on_config_updated, get_config=None):
        self._on_config_updated = on_config_updated
        self._get_config = get_config or (lambda: config)
        try:
            from gui.modsSettingsApi import g_modsSettingsApi, templates
        except Exception as exc:
            self._debug('ModsSettingsAPI not available (optional): %s' % exc)
            return False

        if g_modsSettingsApi is None:
            return False

        try:
            template = _build_template(templates, config, lang)
            self._api = g_modsSettingsApi
            self._syncing = True
            try:
                g_modsSettingsApi.setModTemplate(
                    MOD_ID,
                    template,
                    self._on_apply,
                    None,
                )
                g_modsSettingsApi.updateModSettings(
                    MOD_ID,
                    config_to_msa_settings(config),
                )
            finally:
                self._syncing = False
            self._registered = True
            self._debug('Registered optional ModsSettingsAPI UI')
            return True
        except Exception as exc:
            self._api = None
            self._registered = False
            self._debug('Optional ModsSettingsAPI registration skipped: %s' % exc)
            return False

    def sync_from_config(self, config):
        if not self._registered or self._api is None:
            return
        self._syncing = True
        try:
            self._api.updateModSettings(MOD_ID, config_to_msa_settings(config))
        except Exception as exc:
            self._debug('ModsSettingsAPI sync skipped: %s' % exc)
        finally:
            self._syncing = False

    def unregister(self):
        self._on_config_updated = None
        self._get_config = None
        self._api = None
        self._registered = False
        self._syncing = False

    def _on_apply(self, linkage, new_settings):
        if self._syncing or linkage != MOD_ID or self._on_config_updated is None:
            return
        try:
            current = self._get_config() if self._get_config is not None else {}
            updated = apply_msa_settings_to_config(current, new_settings)
            self._on_config_updated(updated)
        except Exception as exc:
            self._logger('Error applying ModsSettingsAPI settings: %s' % exc)
