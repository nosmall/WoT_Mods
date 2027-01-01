# -*- coding: utf-8 -*-
"""Optional soft-import adapter for ModsSettingsAPI (zero hard dependency).

If ModsSettingsAPI is absent or incompatible with a future WoT patch,
Auto Collector silently continues running from config.json alone.
"""

from __future__ import unicode_literals

from . import (
    COLLECTOR_GROUPS,
    DEFAULT_COLLECTOR_MODES,
    DEFAULT_REMINDERS,
    MOD_ID,
)
from .core import merge_and_validate_config
from .i18n import tr

MODE_TO_INDEX = {
    'auto': 0,
    'notify': 1,
    'off': 2,
}
INDEX_TO_MODE = ('auto', 'notify', 'off')

COLLECTOR_KEY_PREFIX = 'col__'
REMINDER_KEY_PREFIX = 'rem__'

BOOL_OPTION_KEYS = (
    'enabled',
    'notify_on_startup',
    'startup_show_inactive',
    'notify_on_auto_collect',
    'notify_interactive',
    'notify_reminders',
    'ho_sacks_only_level1',
    'debug_log',
)

REMINDER_ORDER = (
    'battle_pass_choice',
    'seniority_awards',
    'ho_gift_machine',
    'personal_missions',
    'depot_offers',
    'pet_bonus_unset',
)

SCAN_BUTTON_VAR = 'notify_on_startup'


def config_to_msa_settings(config):
    """Flatten validated Auto Collector config into a ModsSettingsAPI settings dict."""
    flat = {}
    for key in BOOL_OPTION_KEYS:
        flat[key] = bool(config.get(key, False))

    collectors = config.get('collectors', {}) if isinstance(config.get('collectors'), dict) else {}
    for cid in DEFAULT_COLLECTOR_MODES:
        mode = str(collectors.get(cid, DEFAULT_COLLECTOR_MODES[cid])).strip().lower()
        flat[COLLECTOR_KEY_PREFIX + cid] = MODE_TO_INDEX.get(mode, 0)

    reminders = config.get('reminders', {}) if isinstance(config.get('reminders'), dict) else {}
    for rid in DEFAULT_REMINDERS:
        flat[REMINDER_KEY_PREFIX + rid] = bool(reminders.get(rid, DEFAULT_REMINDERS[rid]))

    return flat


def apply_msa_settings_to_config(current_config, msa_settings):
    """Apply flat ModsSettingsAPI values onto config.json structure while preserving extra keys."""
    candidate = merge_and_validate_config(current_config)
    if not isinstance(msa_settings, dict):
        return candidate

    for key in BOOL_OPTION_KEYS:
        if key in msa_settings and isinstance(msa_settings[key], bool):
            candidate[key] = msa_settings[key]

    collectors = dict(candidate.get('collectors', {}))
    reminders = dict(candidate.get('reminders', {}))

    for var_name, value in msa_settings.items():
        if not isinstance(var_name, basestring):
            continue
        name = str(var_name)
        if name.startswith(COLLECTOR_KEY_PREFIX):
            cid = name[len(COLLECTOR_KEY_PREFIX):]
            if cid in DEFAULT_COLLECTOR_MODES and not isinstance(value, bool):
                try:
                    idx = int(value)
                except (TypeError, ValueError):
                    continue
                if 0 <= idx < len(INDEX_TO_MODE):
                    collectors[cid] = INDEX_TO_MODE[idx]
        elif name.startswith(REMINDER_KEY_PREFIX):
            rid = name[len(REMINDER_KEY_PREFIX):]
            if rid in DEFAULT_REMINDERS and isinstance(value, bool):
                reminders[rid] = value

    candidate['collectors'] = collectors
    candidate['reminders'] = reminders
    return merge_and_validate_config(candidate)


def _fmt_tooltip(header, body):
    return u'{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _spacer(templates, height=10):
    empty_fn = getattr(templates, 'createEmpty', None)
    if callable(empty_fn):
        return empty_fn(height=height)
    return None


def _make_collector_dropdown(templates, collectors, cid, mode_options, mode_help, lang):
    mode = str(collectors.get(cid, DEFAULT_COLLECTOR_MODES.get(cid, 'auto'))).strip().lower()
    idx = MODE_TO_INDEX.get(mode, 0)
    label_txt = tr(lang, 'tree.' + cid)
    tip_body = u'%s\n%s' % (tr(lang, 'ui.tip.' + cid), mode_help)
    return templates.createDropdown(
        label_txt,
        COLLECTOR_KEY_PREFIX + cid,
        mode_options,
        idx,
        tooltip=_fmt_tooltip(label_txt, tip_body),
        width=130,
    )


def _build_template(templates, config, lang):
    mode_options = [
        tr(lang, 'ui.mode_auto'),
        tr(lang, 'ui.mode_notify'),
        tr(lang, 'ui.mode_off'),
    ]
    collectors = config.get('collectors', {}) if isinstance(config.get('collectors'), dict) else {}
    reminders = config.get('reminders', {}) if isinstance(config.get('reminders'), dict) else {}
    mode_help = tr(lang, 'ui.tip.mode_help')

    groups_by_key = dict(COLLECTOR_GROUPS)
    left_collectors = (
        tuple(groups_by_key.get('permanent', ()))
        + tuple(groups_by_key.get('seasonal', ()))
    )
    right_collectors = tuple(groups_by_key.get('holiday_ops', ()))

    left_header = tr(lang, 'ui.section_col_left')
    column1 = [
        templates.createLabel(
            left_header,
            tooltip=_fmt_tooltip(left_header, mode_help),
        ),
    ]
    for cid in left_collectors:
        column1.append(
            _make_collector_dropdown(templates, collectors, cid, mode_options, mode_help, lang)
        )
    sp_left = _spacer(templates, 6)
    if sp_left is not None:
        column1.append(sp_left)

    scan_button = templates.createButton(
        width=145,
        height=24,
        text=tr(lang, 'ui.btn_scan_now'),
    )
    column1.extend([
        templates.createLabel(tr(lang, 'ui.section_notifications')),
        templates.createCheckbox(
            tr(lang, 'ui.opt_notify_on_startup'),
            SCAN_BUTTON_VAR,
            bool(config.get('notify_on_startup', True)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_notify_on_startup'),
                tr(lang, 'ui.tip.notify_on_startup'),
            ),
            button=scan_button,
        ),
        templates.createCheckbox(
            tr(lang, 'ui.opt_startup_show_inactive'),
            'startup_show_inactive',
            bool(config.get('startup_show_inactive', True)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_startup_show_inactive'),
                tr(lang, 'ui.tip.startup_show_inactive'),
            ),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.opt_notify_on_auto_collect'),
            'notify_on_auto_collect',
            bool(config.get('notify_on_auto_collect', True)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_notify_on_auto_collect'),
                tr(lang, 'ui.tip.notify_on_auto_collect'),
            ),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.opt_notify_interactive'),
            'notify_interactive',
            bool(config.get('notify_interactive', True)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_notify_interactive'),
                tr(lang, 'ui.tip.notify_interactive'),
            ),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.opt_debug_log'),
            'debug_log',
            bool(config.get('debug_log', False)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_debug_log'),
                tr(lang, 'ui.tip.debug_log'),
            ),
        ),
    ])

    right_header = tr(lang, 'ui.section_col_right')
    column2 = [
        templates.createLabel(
            right_header,
            tooltip=_fmt_tooltip(right_header, mode_help),
        ),
    ]
    for cid in right_collectors:
        column2.append(
            _make_collector_dropdown(templates, collectors, cid, mode_options, mode_help, lang)
        )
    column2.append(
        templates.createCheckbox(
            tr(lang, 'ui.opt_ho_sacks_only_level1'),
            'ho_sacks_only_level1',
            bool(config.get('ho_sacks_only_level1', False)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_ho_sacks_only_level1'),
                tr(lang, 'ui.tip.ho_sacks_only_level1'),
            ),
        )
    )
    sp_right = _spacer(templates, 6)
    if sp_right is not None:
        column2.append(sp_right)
    column2.extend([
        templates.createLabel(
            tr(lang, 'ui.section_reminders'),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.section_reminders'),
                tr(lang, 'ui.tip.notify_reminders'),
            ),
        ),
        templates.createCheckbox(
            tr(lang, 'ui.opt_notify_reminders'),
            'notify_reminders',
            bool(config.get('notify_reminders', True)),
            tooltip=_fmt_tooltip(
                tr(lang, 'ui.opt_notify_reminders'),
                tr(lang, 'ui.tip.notify_reminders'),
            ),
        ),
    ])
    for rid in REMINDER_ORDER:
        r_label = tr(lang, 'ui.rem_' + rid)
        column2.append(
            templates.createCheckbox(
                r_label,
                REMINDER_KEY_PREFIX + rid,
                bool(reminders.get(rid, DEFAULT_REMINDERS[rid])),
                tooltip=_fmt_tooltip(r_label, tr(lang, 'ui.tip.rem_' + rid)),
            )
        )

    return {
        'modDisplayName': tr(lang, 'ui.mod_title'),
        'enabled': bool(config.get('enabled', True)),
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
        self._on_scan_now = None
        self._get_config = None

    def register(self, config, lang, on_config_updated, on_scan_now, get_config=None):
        self._on_config_updated = on_config_updated
        self._on_scan_now = on_scan_now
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
                    self._on_button,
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
        self._on_scan_now = None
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

    def _on_button(self, linkage, var_name, _value):
        if linkage != MOD_ID or self._on_scan_now is None:
            return
        if var_name == SCAN_BUTTON_VAR:
            try:
                self._on_scan_now()
            except Exception as exc:
                self._logger('Error running manual scan from ModsSettingsAPI: %s' % exc)
