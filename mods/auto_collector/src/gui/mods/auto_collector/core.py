# -*- coding: utf-8 -*-
"""Pure Python 2.7 core logic for Auto Collector (zero WoT dependencies)."""

from __future__ import unicode_literals

import copy

from . import (
    ACTION_COLLECT_ALL,
    ACTION_COLLECT_PREFIX,
    ACTION_DISMISS,
    DEFAULT_COLLECTOR_MODES,
    DEFAULT_CONFIG,
    DEFAULT_REMINDERS,
    MAX_ERROR_COOLDOWN_SEC,
    MAX_INITIAL_DELAY_SEC,
    MAX_STEP_DELAY_SEC,
    MIN_ERROR_COOLDOWN_SEC,
    MIN_INITIAL_DELAY_SEC,
    MIN_STEP_DELAY_SEC,
    VALID_LANGUAGES,
    VALID_MODES,
)
from .formatting import (
    _escape_html,
    _estimate_button_width,
    _format_startup_item_line,
    _to_unicode,
    build_interactive_message_spec,
    build_reminders_text,
    build_startup_status_text,
    build_summary_text,
    short_collector_name,
)


def _clamp_float(value, default, min_val, max_val):
    if isinstance(value, bool):
        return float(default)
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return float(default)
    if parsed < min_val:
        return float(min_val)
    if parsed > max_val:
        return float(max_val)
    return parsed


def _as_bool(value, default):
    if isinstance(value, bool):
        return value
    return bool(default)


def _as_mode(value, default):
    if isinstance(value, basestring):
        normalized = str(value).strip().lower()
        if normalized in VALID_MODES:
            return normalized
    return str(default)


def _as_language(value, default):
    if isinstance(value, basestring):
        normalized = str(value).strip().lower()
        if normalized in VALID_LANGUAGES:
            return normalized
    return str(default)


def merge_and_validate_config(raw):
    """Merge user config dict into defaults while preserving unknown future keys."""
    result = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return result

    for key in (
        'enabled',
        'notify_on_startup',
        'startup_show_inactive',
        'notify_on_auto_collect',
        'notify_interactive',
        'notify_reminders',
        'ho_sacks_only_level1',
        'debug_log',
    ):
        if key in raw:
            result[key] = _as_bool(raw[key], DEFAULT_CONFIG[key])

    if 'language' in raw:
        result['language'] = _as_language(raw['language'], DEFAULT_CONFIG['language'])

    result['initial_delay_sec'] = _clamp_float(
        raw.get('initial_delay_sec', DEFAULT_CONFIG['initial_delay_sec']),
        DEFAULT_CONFIG['initial_delay_sec'],
        MIN_INITIAL_DELAY_SEC,
        MAX_INITIAL_DELAY_SEC,
    )
    result['step_delay_sec'] = _clamp_float(
        raw.get('step_delay_sec', DEFAULT_CONFIG['step_delay_sec']),
        DEFAULT_CONFIG['step_delay_sec'],
        MIN_STEP_DELAY_SEC,
        MAX_STEP_DELAY_SEC,
    )
    result['friend_step_delay_sec'] = _clamp_float(
        raw.get('friend_step_delay_sec', DEFAULT_CONFIG['friend_step_delay_sec']),
        DEFAULT_CONFIG['friend_step_delay_sec'],
        MIN_STEP_DELAY_SEC,
        MAX_STEP_DELAY_SEC,
    )
    result['error_cooldown_sec'] = _clamp_float(
        raw.get('error_cooldown_sec', DEFAULT_CONFIG['error_cooldown_sec']),
        DEFAULT_CONFIG['error_cooldown_sec'],
        MIN_ERROR_COOLDOWN_SEC,
        MAX_ERROR_COOLDOWN_SEC,
    )

    raw_collectors = raw.get('collectors')
    merged_collectors = {}
    for cid, default_mode in DEFAULT_COLLECTOR_MODES.items():
        if isinstance(raw_collectors, dict) and cid in raw_collectors:
            merged_collectors[cid] = _as_mode(raw_collectors[cid], default_mode)
        else:
            merged_collectors[cid] = default_mode
    if isinstance(raw_collectors, dict):
        for cid, val in raw_collectors.items():
            if cid not in merged_collectors:
                merged_collectors[cid] = _as_mode(val, 'off')
    result['collectors'] = merged_collectors

    raw_reminders = raw.get('reminders')
    merged_reminders = {}
    for rid, default_enabled in DEFAULT_REMINDERS.items():
        if isinstance(raw_reminders, dict) and rid in raw_reminders:
            merged_reminders[rid] = _as_bool(raw_reminders[rid], default_enabled)
        else:
            merged_reminders[rid] = bool(default_enabled)
    if isinstance(raw_reminders, dict):
        for rid, val in raw_reminders.items():
            if rid not in merged_reminders:
                merged_reminders[rid] = _as_bool(val, False)
    result['reminders'] = merged_reminders

    # Preserve unknown top-level keys (except stale _comments which we always refresh).
    for key, val in raw.items():
        if key not in result and key != '_comments':
            result[key] = copy.deepcopy(val)

    return result


class CollectItem(object):
    """Describes a pending free reward detected by a collector probe."""

    def __init__(self, collector_id, label, count=1, detail=u'', dedupe_key=None):
        self.collector_id = str(collector_id)
        self.label = _to_unicode(label)
        try:
            self.count = max(1, int(count))
        except (TypeError, ValueError):
            self.count = 1
        self.detail = _to_unicode(detail)
        if dedupe_key is None:
            self.dedupe_key = '%s:%d:%s' % (self.collector_id, self.count, self.detail)
        else:
            self.dedupe_key = _to_unicode(dedupe_key)

    def signature(self):
        return (self.collector_id, self.count, self.dedupe_key)


class CollectResult(object):
    """Outcome of executing a single collector."""

    def __init__(self, collector_id, label, status, summary=u'', error=u''):
        self.collector_id = str(collector_id)
        self.label = _to_unicode(label)
        # status in ('ok', 'skipped', 'error')
        self.status = str(status)
        self.summary = _to_unicode(summary)
        self.error = _to_unicode(error)


class ReminderItem(object):
    """Read-only reminder about a reward requiring manual player choice."""

    def __init__(self, reminder_id, text, dedupe_key=None):
        self.reminder_id = str(reminder_id)
        self.text = _to_unicode(text)
        if dedupe_key is None:
            self.dedupe_key = u'%s:%s' % (self.reminder_id, self.text)
        else:
            self.dedupe_key = _to_unicode(dedupe_key)

    def signature(self):
        return (self.reminder_id, self.dedupe_key)


class SessionGuard(object):
    """Tracks retry cooldowns, dismissed notifications, and busy lock."""

    def __init__(self):
        self._error_until = {}
        self._dismissed_signature = None
        self._last_shown_signature = None
        self._last_reminder_signature = None
        self.is_busy = False

    def reset(self):
        self._error_until = {}
        self._dismissed_signature = None
        self._last_shown_signature = None
        self._last_reminder_signature = None
        self.is_busy = False

    def is_on_cooldown(self, collector_id, now):
        until = self._error_until.get(str(collector_id), 0.0)
        return float(now) < float(until)

    def mark_error(self, collector_id, now, cooldown_sec):
        self._error_until[str(collector_id)] = float(now) + max(0.0, float(cooldown_sec))

    def clear_error(self, collector_id):
        self._error_until.pop(str(collector_id), None)

    def items_signature(self, items):
        return tuple(sorted(item.signature() for item in items))

    def mark_dismissed(self, items):
        if items:
            self._dismissed_signature = self.items_signature(items)

    def is_dismissed(self, items):
        if not items or self._dismissed_signature is None:
            return False
        return self.items_signature(items) == self._dismissed_signature

    def clear_dismissed(self):
        self._dismissed_signature = None

    def mark_shown(self, items):
        self._last_shown_signature = self.items_signature(items) if items else None

    def was_already_shown(self, items):
        if not items or self._last_shown_signature is None:
            return False
        return self.items_signature(items) == self._last_shown_signature

    def reminders_signature(self, items):
        return tuple(sorted(item.signature() for item in items))

    def mark_reminders_shown(self, items):
        self._last_reminder_signature = self.reminders_signature(items) if items else None

    def was_reminders_shown(self, items):
        if not items or self._last_reminder_signature is None:
            return False
        return self.reminders_signature(items) == self._last_reminder_signature

    def clear_reminders_shown(self):
        self._last_reminder_signature = None


def should_suppress_reminder(config, reminder_id):
    """Suppress read-only reminder when its matching collector is active (not 'off')."""
    if str(reminder_id) == 'ho_gift_machine':
        return get_collector_mode(config, 'ho_gift_machine') != 'off'
    return False


def is_reminder_enabled(config, reminder_id):
    """Return True iff mod, global reminders toggle, and specific reminder are enabled."""
    if not isinstance(config, dict) or not config.get('enabled', False):
        return False
    if not config.get('notify_reminders', True):
        return False
    if should_suppress_reminder(config, reminder_id):
        return False
    reminders = config.get('reminders', {})
    if not isinstance(reminders, dict):
        return False
    return bool(reminders.get(str(reminder_id), False))


def get_collector_mode(config, collector_id):
    if not isinstance(config, dict) or not config.get('enabled', False):
        return 'off'
    collectors = config.get('collectors', {})
    return _as_mode(collectors.get(str(collector_id), 'off'), 'off')


def detect_newly_activated_collectors(old_config, new_config):
    """Compare validated old vs new configs and report whether an immediate rescan is needed.

    Returns tuple (should_rescan, newly_activated_ids).
    """
    old_cfg = old_config if isinstance(old_config, dict) else {}
    new_cfg = new_config if isinstance(new_config, dict) else {}
    if not new_cfg.get('enabled', False):
        return False, []

    old_enabled = bool(old_cfg.get('enabled', False))
    old_cols = old_cfg.get('collectors', {}) if isinstance(old_cfg.get('collectors'), dict) else {}
    new_cols = new_cfg.get('collectors', {}) if isinstance(new_cfg.get('collectors'), dict) else {}

    newly_activated = []
    for cid in sorted(new_cols.keys()):
        new_mode = _as_mode(new_cols.get(cid, 'off'), 'off')
        if new_mode not in ('auto', 'notify'):
            continue
        if not old_enabled:
            newly_activated.append(str(cid))
        else:
            old_mode = _as_mode(old_cols.get(cid, 'off'), 'off')
            if new_mode != old_mode:
                newly_activated.append(str(cid))

    sacks_expanded = (
        bool(old_cfg.get('ho_sacks_only_level1', False))
        and not bool(new_cfg.get('ho_sacks_only_level1', False))
        and get_collector_mode(new_cfg, 'ho_sacks') in ('auto', 'notify')
    )

    old_rem_global = old_enabled and bool(old_cfg.get('notify_reminders', True))
    new_rem_global = bool(new_cfg.get('notify_reminders', True))
    reminders_activated = False
    if new_rem_global:
        if not old_rem_global:
            reminders_activated = True
        else:
            old_rems = old_cfg.get('reminders', {}) if isinstance(old_cfg.get('reminders'), dict) else {}
            new_rems = new_cfg.get('reminders', {}) if isinstance(new_cfg.get('reminders'), dict) else {}
            for rid in new_rems:
                if (
                    bool(new_rems.get(rid, False))
                    and not bool(old_rems.get(rid, False))
                    and not should_suppress_reminder(new_cfg, rid)
                ):
                    reminders_activated = True
                    break

    should_rescan = (
        (not old_enabled)
        or bool(newly_activated)
        or sacks_expanded
        or reminders_activated
    )
    return should_rescan, newly_activated


def plan_scan_actions(config, pending_items, guard, now):
    """Split detected pending items into (auto_items, notify_items)."""
    auto_items = []
    notify_items = []
    if not config.get('enabled', False):
        return auto_items, notify_items

    for item in pending_items:
        mode = get_collector_mode(config, item.collector_id)
        if mode == 'off':
            continue
        if guard is not None and guard.is_on_cooldown(item.collector_id, now):
            continue
        if mode == 'auto':
            auto_items.append(item)
        elif mode == 'notify':
            notify_items.append(item)

    if not config.get('notify_interactive', True):
        notify_items = []

    return auto_items, notify_items


def parse_notification_action(action):
    """Parse an action string from NotificationMVC.

    Returns dict {'type': 'collect_all' | 'collect_one' | 'dismiss', 'collector_id': str|None}
    or None if the action does not belong to Auto Collector.
    """
    if action is None or not isinstance(action, basestring):
        return None
    raw = str(action).strip()
    if raw == ACTION_COLLECT_ALL:
        return {'type': 'collect_all', 'collector_id': None}
    if raw == ACTION_DISMISS:
        return {'type': 'dismiss', 'collector_id': None}
    if raw.startswith(ACTION_COLLECT_PREFIX):
        cid = raw[len(ACTION_COLLECT_PREFIX):].strip()
        if cid and ':' not in cid and '/' not in cid and ' ' not in cid:
            return {'type': 'collect_one', 'collector_id': cid}
    return None
