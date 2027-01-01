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

BUTTON_MODE_NATIVE = 'native'
BUTTON_MODE_READY_ACTIVE = 'ready_active'
BUTTON_MODE_READY_COOLDOWN = 'ready_cooldown'
BUTTON_MODE_ONE_CLICK_BATTLE = 'one_click_battle'
BUTTON_MODE_WAIT_FOR_MEMBERS = 'wait_for_members'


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
        smart['one_click_battle'] = _to_bool(
            raw_smart.get('one_click_battle'), smart['one_click_battle']
        )
        smart['require_all_ready'] = _to_bool(
            raw_smart.get('require_all_ready'), smart['require_all_ready']
        )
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
    occupied_slots=2,
    in_post_battle=False,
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
    if occupied_slots <= 1:
        return False
    if in_post_battle:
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
    vehicle_ready=True,
    in_slot=True,
    in_arena=False,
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
    if not in_slot or in_arena:
        return False
    if in_queue or in_search or in_cooldown:
        return False
    if hk.get('only_set_ready') and is_ready:
        return False
    if not is_ready and not vehicle_ready:
        return False
    return True


def is_not_ready_restriction(
    restriction,
    is_creator,
    not_ready_code,
    commander_not_selected_code,
    unit_not_full_code=None,
):
    """Return True when unit validation restriction allows setting Ready."""
    if restriction == not_ready_code:
        return True
    if unit_not_full_code is not None and restriction == unit_not_full_code:
        return True
    if is_creator and restriction == commander_not_selected_code:
        return True
    return False


def evaluate_battle_button_mode(
    config,
    in_platoon,
    in_queue,
    in_search,
    presenter_enabled,
    in_cooldown,
    has_player_info,
    is_creator,
    is_ready,
    vehicle_ready,
    validation_is_valid,
    restriction_matches_not_ready,
    is_unit_not_full=False,
    occupied_slots=2,
    all_others_ready=False,
    any_other_in_arena=False,
):
    """Determine effective header Battle/Ready button mode for Variant A."""
    if not config.get('enabled'):
        return BUTTON_MODE_NATIVE
    smart = config.get('smart_battle_button', {})
    if not smart.get('enabled'):
        return BUTTON_MODE_NATIVE
    if not in_platoon or not has_player_info:
        return BUTTON_MODE_NATIVE
    if in_queue or in_search or not presenter_enabled:
        return BUTTON_MODE_NATIVE

    if is_ready:
        if (
            smart.get('require_all_ready')
            and is_creator
            and occupied_slots > 1
            and validation_is_valid
            and (not all_others_ready or any_other_in_arena)
        ):
            return BUTTON_MODE_WAIT_FOR_MEMBERS
        return BUTTON_MODE_NATIVE

    if not vehicle_ready or validation_is_valid or not restriction_matches_not_ready:
        return BUTTON_MODE_NATIVE
    if in_cooldown:
        return BUTTON_MODE_READY_COOLDOWN
    if (
        smart.get('one_click_battle')
        and is_creator
        and not is_unit_not_full
        and occupied_slots > 1
        and all_others_ready
        and not any_other_in_arena
    ):
        return BUTTON_MODE_ONE_CLICK_BATTLE
    return BUTTON_MODE_READY_ACTIVE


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
    is_creator=False,
    is_unit_not_full=False,
    occupied_slots=2,
    all_others_ready=False,
    any_other_in_arena=False,
):
    """Return True when header Battle button click should trigger Ready."""
    mode = evaluate_battle_button_mode(
        config=config,
        in_platoon=in_platoon,
        in_queue=in_queue,
        in_search=in_search,
        presenter_enabled=presenter_enabled,
        in_cooldown=in_cooldown,
        has_player_info=has_player_info,
        is_creator=is_creator,
        is_ready=is_ready,
        vehicle_ready=vehicle_ready,
        validation_is_valid=validation_is_valid,
        restriction_matches_not_ready=restriction_matches_not_ready,
        is_unit_not_full=is_unit_not_full,
        occupied_slots=occupied_slots,
        all_others_ready=all_others_ready,
        any_other_in_arena=any_other_in_arena,
    )
    return mode in (BUTTON_MODE_READY_ACTIVE, BUTTON_MODE_ONE_CLICK_BATTLE)
