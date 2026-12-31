# -*- coding: utf-8 -*-
"""Pure Core logic for Platoon Quick Ready (no WoT/BigWorld imports)."""

from copy import deepcopy
import math

from . import (
    DEFAULT_CONFIG,
    MAX_DELAY_SECONDS,
    MAX_MAX_RETRIES,
    MAX_RETRY_DELAY_SECONDS,
    MIN_DELAY_SECONDS,
    MIN_MAX_RETRIES,
    MIN_RETRY_DELAY_SECONDS,
)

_MODIFIER_ALIASES = {
    'ALT': 'alt',
    'CTRL': 'ctrl',
    'CONTROL': 'ctrl',
    'SHIFT': 'shift',
}


def _to_bool(value, fallback):
    if isinstance(value, bool):
        return value
    return fallback


def _to_clamped_float(value, fallback, low, high):
    if isinstance(value, bool):
        return fallback
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return fallback
    if math.isnan(parsed) or math.isinf(parsed):
        return fallback
    if parsed < low:
        return low
    if parsed > high:
        return high
    return parsed


def _to_clamped_int(value, fallback, low, high):
    if isinstance(value, bool):
        return fallback
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return fallback
    if parsed < low:
        return low
    if parsed > high:
        return high
    return parsed


def _to_combo_string(value, fallback):
    if isinstance(value, basestring):
        return value.strip()
    return fallback


def merge_and_validate_config(raw_data):
    """Merge untrusted user config dictionary onto defaults safely."""
    cfg = deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw_data, dict):
        return cfg

    cfg['enabled'] = _to_bool(raw_data.get('enabled'), cfg['enabled'])
    cfg['debug_log'] = _to_bool(raw_data.get('debug_log'), cfg['debug_log'])

    raw_auto = raw_data.get('auto_open_window')
    if isinstance(raw_auto, dict):
        auto = cfg['auto_open_window']
        auto['enabled'] = _to_bool(raw_auto.get('enabled'), auto['enabled'])
        auto['after_battle'] = _to_bool(
            raw_auto.get('after_battle'), auto['after_battle']
        )
        auto['on_lobby_enter'] = _to_bool(
            raw_auto.get('on_lobby_enter'), auto['on_lobby_enter']
        )
        auto['only_when_not_ready'] = _to_bool(
            raw_auto.get('only_when_not_ready'), auto['only_when_not_ready']
        )
        auto['only_when_commander'] = _to_bool(
            raw_auto.get('only_when_commander'), auto['only_when_commander']
        )
        auto['delay_seconds'] = _to_clamped_float(
            raw_auto.get('delay_seconds'),
            auto['delay_seconds'],
            MIN_DELAY_SECONDS,
            MAX_DELAY_SECONDS,
        )
        auto['retry_delay_seconds'] = _to_clamped_float(
            raw_auto.get('retry_delay_seconds'),
            auto['retry_delay_seconds'],
            MIN_RETRY_DELAY_SECONDS,
            MAX_RETRY_DELAY_SECONDS,
        )
        auto['max_retries'] = _to_clamped_int(
            raw_auto.get('max_retries'),
            auto['max_retries'],
            MIN_MAX_RETRIES,
            MAX_MAX_RETRIES,
        )

    raw_hotkey = raw_data.get('hotkey')
    if isinstance(raw_hotkey, dict):
        hk = cfg['hotkey']
        hk['enabled'] = _to_bool(raw_hotkey.get('enabled'), hk['enabled'])
        hk['combo'] = _to_combo_string(raw_hotkey.get('combo'), hk['combo'])
        hk['only_set_ready'] = _to_bool(
            raw_hotkey.get('only_set_ready'), hk['only_set_ready']
        )
        hk['skip_ammo_check'] = _to_bool(
            raw_hotkey.get('skip_ammo_check'), hk['skip_ammo_check']
        )

    raw_smart = raw_data.get('smart_battle_button')
    if isinstance(raw_smart, dict):
        smart = cfg['smart_battle_button']
        smart['enabled'] = _to_bool(raw_smart.get('enabled'), smart['enabled'])
        smart['skip_ammo_check'] = _to_bool(
            raw_smart.get('skip_ammo_check'), smart['skip_ammo_check']
        )

    return cfg


def parse_hotkey_combo(combo_str):
    """Parse hotkey string like 'ALT+Q' or 'CTRL+SHIFT+F8' into structured dict.

    Returns None when disabled/empty or invalid.
    """
    if not isinstance(combo_str, basestring):
        return None
    cleaned = combo_str.strip().upper()
    if not cleaned:
        return None

    parts = [p.strip() for p in cleaned.split('+') if p.strip()]
    if not parts:
        return None

    parsed = {
        'alt': False,
        'ctrl': False,
        'shift': False,
        'key_attr': None,
    }
    for token in parts:
        if token in _MODIFIER_ALIASES:
            parsed[_MODIFIER_ALIASES[token]] = True
            continue
        if parsed['key_attr'] is not None:
            return None
        key_token = token if token.startswith('KEY_') else 'KEY_' + token
        if not key_token.replace('_', '').isalnum():
            return None
        parsed['key_attr'] = str(key_token)

    if parsed['key_attr'] is None:
        return None
    return parsed


def should_match_hotkey(
    expected_combo,
    target_key_code,
    event_key_code,
    is_key_down,
    is_repeated,
    alt_down,
    ctrl_down,
    shift_down,
):
    """Return True if key event exactly matches configured hotkey."""
    if expected_combo is None or target_key_code is None:
        return False
    if not is_key_down or is_repeated:
        return False
    if event_key_code != target_key_code:
        return False
    return (
        bool(alt_down) == expected_combo['alt']
        and bool(ctrl_down) == expected_combo['ctrl']
        and bool(shift_down) == expected_combo['shift']
    )


def should_auto_open(
    config,
    reason,
    in_platoon,
    in_queue,
    in_search,
    ui_already_shown,
    has_player_info,
    is_ready,
    is_commander,
):
    """Decide whether platoon window should be opened automatically."""
    if not config.get('enabled'):
        return False
    auto = config.get('auto_open_window', {})
    if not auto.get('enabled'):
        return False
    if reason == 'after_battle' and not auto.get('after_battle'):
        return False
    if reason == 'lobby_enter' and not auto.get('on_lobby_enter'):
        return False
    if reason not in ('after_battle', 'lobby_enter'):
        return False
    if not in_platoon or not has_player_info:
        return False
    if in_queue or in_search or ui_already_shown:
        return False
    if auto.get('only_when_not_ready') and is_ready:
        return False
    if auto.get('only_when_commander') and not is_commander:
        return False
    return True


def should_toggle_ready(
    config,
    in_hangar,
    in_battle,
    in_platoon,
    in_queue,
    in_search,
    in_cooldown,
    has_player_info,
    is_ready,
):
    """Decide whether hotkey press should invoke togglePlayerReadyAction."""
    if not config.get('enabled'):
        return False
    hk = config.get('hotkey', {})
    if not hk.get('enabled'):
        return False
    if not in_hangar or in_battle:
        return False
    if not in_platoon or not has_player_info:
        return False
    if in_queue or in_search or in_cooldown:
        return False
    if hk.get('only_set_ready') and is_ready:
        return False
    return True


def is_not_ready_restriction(
    restriction, is_creator, not_ready_code, commander_not_selected_code
):
    """Return True when unit validation restriction is due to player unreadiness."""
    if restriction == not_ready_code:
        return True
    if is_creator and restriction == commander_not_selected_code:
        return True
    return False


def should_override_battle_button(
    config,
    in_platoon,
    in_queue,
    in_search,
    presenter_enabled,
    in_cooldown,
    has_player_info,
    is_ready,
    vehicle_ready,
    validation_is_valid,
    restriction_matches_not_ready,
):
    """Return True when header Battle button should become an active Ready button.

    Leaves the native red Battle button untouched whenever validation passes
    (e.g., commander ready to enter queue directly) or when the player's own
    vehicle is invalid or another restriction applies.
    """
    if not config.get('enabled'):
        return False
    smart = config.get('smart_battle_button', {})
    if not smart.get('enabled'):
        return False
    if not in_platoon or not has_player_info:
        return False
    if in_queue or in_search or not presenter_enabled or in_cooldown:
        return False
    if is_ready or not vehicle_ready:
        return False
    if validation_is_valid or not restriction_matches_not_ready:
        return False
    return True
