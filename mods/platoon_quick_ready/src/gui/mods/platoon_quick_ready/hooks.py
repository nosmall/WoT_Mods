# -*- coding: utf-8 -*-
"""Focused runtime hooks for smart Battle/Ready header button and tooltips."""

from __future__ import unicode_literals

import traceback

try:
    import BigWorld
except Exception:
    BigWorld = None

try:
    from CurrentVehicle import g_currentVehicle
except Exception:
    g_currentVehicle = None

from gui.impl.gen.view_models.views.lobby.page.header.prebattle_model import (
    PrebattleModel,
)
from gui.impl.lobby.page.prebattle_presenter import PrebattlePresenter
from gui.prb_control.settings import REQUEST_TYPE, UNIT_RESTRICTION

try:
    from gui.impl.lobby.page.fight_start import FightStartPresenter
except Exception:
    FightStartPresenter = None

try:
    from gui.shared import EVENT_BUS_SCOPE, events, g_eventBus
except Exception:
    EVENT_BUS_SCOPE = None
    events = None
    g_eventBus = None

from .core import (
    BUTTON_MODE_NATIVE,
    BUTTON_MODE_ONE_CLICK_BATTLE,
    BUTTON_MODE_READY_ACTIVE,
    BUTTON_MODE_READY_COOLDOWN,
    BUTTON_MODE_WAIT_FOR_MEMBERS,
    evaluate_battle_button_mode,
    is_not_ready_restriction,
)
from .i18n import resolve_language, tr

_SET_STATES_ATTR = str('_PrebattlePresenter__setStates')
_ENABLED_ATTR = str('_PrebattlePresenter__enabled')
_PLATOON_CTRL_ATTR = str('_PrebattlePresenter__platoonCtrl')
_FS_PLATOON_CTRL_ATTR = str('_FightStartPresenter__platoonCtrl')
_FS_CREATE_TOOLTIP_ATTR = str('_FightStartPresenter__createTooltipText')

_UNIT_NOT_FULL = getattr(UNIT_RESTRICTION, 'UNIT_NOT_FULL', None)
_COOLDOWN_BUFFER_SECONDS = 0.15
_MAX_COOLDOWN_REFRESHES = 8
_ONE_CLICK_TIMEOUT_SECONDS = 5.0


def _decode_name(raw_name):
    if isinstance(raw_name, unicode):
        return raw_name.strip()
    if isinstance(raw_name, str):
        return raw_name.decode('utf-8', 'replace').strip()
    return u''


def _fmt_tooltip(header, body):
    return u'{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _current_time():
    if BigWorld is not None and callable(getattr(BigWorld, 'time', None)):
        try:
            return float(BigWorld.time())
        except Exception:
            pass
    import time
    return float(time.time())


def _current_vehicle_inv_id():
    if g_currentVehicle is None:
        return None
    item = getattr(g_currentVehicle, 'item', None)
    if item is None:
        return None
    return getattr(item, 'invID', None)


def fire_fight_button_update():
    """Request immediate re-render of PrebattlePresenter and FightStartPresenter."""
    if g_eventBus is None or events is None or EVENT_BUS_SCOPE is None:
        return False
    fight_evt_cls = getattr(events, 'FightButtonEvent', None)
    event_id = getattr(fight_evt_cls, 'FIGHT_BUTTON_UPDATE', None) if fight_evt_cls is not None else None
    lobby_scope = getattr(EVENT_BUS_SCOPE, 'LOBBY', None)
    if fight_evt_cls is None or event_id is None or lobby_scope is None:
        return False
    try:
        g_eventBus.handleEvent(fight_evt_cls(event_id), scope=lobby_scope)
        return True
    except Exception:
        return False


def inspect_squad_state(prb_entity):
    """Return occupied slot count and readiness summary of other platoon members."""
    occupied_slots = 0
    unready_names = []
    other_count = 0
    any_other_in_arena = False

    if prb_entity is None:
        return {
            'occupied_slots': 0,
            'all_others_ready': False,
            'any_other_in_arena': False,
            'unready_names': [],
        }

    get_stats = getattr(prb_entity, 'getStats', None)
    if callable(get_stats):
        try:
            stats = get_stats()
            if stats is not None:
                occupied_slots = int(getattr(stats, 'occupiedSlotsCount', 0))
        except Exception:
            occupied_slots = 0

    get_players = getattr(prb_entity, 'getPlayers', None)
    if callable(get_players):
        try:
            players_map = get_players() or {}
            players = players_map.values() if hasattr(players_map, 'values') else players_map
            for player in players:
                if not getattr(player, 'isInSlot', False):
                    continue
                is_current_fn = getattr(player, 'isCurrentPlayer', None)
                if callable(is_current_fn) and is_current_fn():
                    continue
                other_count += 1
                is_arena_fn = getattr(player, 'isInArena', None)
                in_arena = bool(is_arena_fn()) if callable(is_arena_fn) else False
                if in_arena:
                    any_other_in_arena = True
                if not getattr(player, 'isReady', False) or in_arena:
                    name = _decode_name(getattr(player, 'name', u''))
                    if name:
                        unready_names.append(name)
        except Exception:
            pass

    if occupied_slots <= 0 and other_count > 0:
        occupied_slots = other_count + 1

    all_others_ready = (other_count > 0 and len(unready_names) == 0 and not any_other_in_arena)
    return {
        'occupied_slots': occupied_slots,
        'all_others_ready': all_others_ready,
        'any_other_in_arena': any_other_in_arena,
        'unready_names': unready_names,
    }


class RuntimeHooks(object):
    """Installs and cleanly restores targeted PrebattlePresenter/FightStart wrappers."""

    def __init__(self, get_config, toggle_ready_fn, logger, debug_logger, get_lang=None):
        self._get_config = get_config
        self._toggle_ready_fn = toggle_ready_fn
        self._log = logger
        self._debug = debug_logger
        self._get_lang = get_lang or resolve_language
        self._installed = False
        self._orig_set_states = None
        self._orig_on_action = None
        self._orig_create_tooltip = None
        self._last_debug_state = None
        self._cooldown_cb_id = None
        self._cooldown_refreshes = 0
        self._one_click_cb_id = None
        self._pending_one_click = None

    def install(self):
        if self._installed:
            return
        try:
            raw_states = getattr(PrebattlePresenter, _SET_STATES_ATTR, None)
            raw_action = getattr(PrebattlePresenter, '_onAction', None)
            self._orig_set_states = getattr(raw_states, 'im_func', raw_states)
            self._orig_on_action = getattr(raw_action, 'im_func', raw_action)

            if self._orig_set_states is not None and self._orig_on_action is not None:
                setattr(
                    PrebattlePresenter,
                    _SET_STATES_ATTR,
                    self._make_set_states_wrapper(self._orig_set_states),
                )
                PrebattlePresenter._onAction = self._make_on_action_wrapper(
                    self._orig_on_action
                )
            else:
                self._log(
                    'WARNING: PrebattlePresenter methods missing; smart_battle_button unavailable'
                )

            if FightStartPresenter is not None:
                raw_tip = getattr(FightStartPresenter, _FS_CREATE_TOOLTIP_ATTR, None)
                self._orig_create_tooltip = getattr(raw_tip, 'im_func', raw_tip)
                if self._orig_create_tooltip is not None:
                    setattr(
                        FightStartPresenter,
                        _FS_CREATE_TOOLTIP_ATTR,
                        self._make_create_tooltip_wrapper(self._orig_create_tooltip),
                    )
            self._installed = True
        except Exception:
            self._log('Failed to install hooks:\n%s' % traceback.format_exc())
            self.uninstall()

    def cancel_pending(self):
        """Cancel any scheduled cooldown refresh or pending one-click battle launch."""
        self._pending_one_click = None
        self._cooldown_refreshes = 0
        if BigWorld is not None:
            for attr in ('_cooldown_cb_id', '_one_click_cb_id'):
                cb_id = getattr(self, attr)
                if cb_id is not None:
                    try:
                        BigWorld.cancelCallback(cb_id)
                    except Exception:
                        pass
                    setattr(self, attr, None)
        else:
            self._cooldown_cb_id = None
            self._one_click_cb_id = None

    def uninstall(self):
        self.cancel_pending()
        try:
            if self._orig_set_states is not None:
                setattr(PrebattlePresenter, _SET_STATES_ATTR, self._orig_set_states)
            if self._orig_on_action is not None:
                PrebattlePresenter._onAction = self._orig_on_action
            if FightStartPresenter is not None and self._orig_create_tooltip is not None:
                setattr(
                    FightStartPresenter,
                    _FS_CREATE_TOOLTIP_ATTR,
                    self._orig_create_tooltip,
                )
        except Exception:
            self._log('Failed to restore hooks:\n%s' % traceback.format_exc())
        finally:
            self._orig_set_states = None
            self._orig_on_action = None
            self._orig_create_tooltip = None
            self._installed = False
            self._last_debug_state = None

    def _schedule_cooldown_refresh(self, prb_entity):
        if BigWorld is None or self._cooldown_cb_id is not None:
            return
        if self._cooldown_refreshes >= _MAX_COOLDOWN_REFRESHES:
            return
        remaining = 1.0
        get_cd_time = getattr(prb_entity, 'getCooldownTime', None)
        if callable(get_cd_time):
            try:
                remaining = float(get_cd_time(REQUEST_TYPE.SET_PLAYER_STATE))
            except Exception:
                remaining = 1.0
        delay = max(_COOLDOWN_BUFFER_SECONDS, remaining + _COOLDOWN_BUFFER_SECONDS)
        self._cooldown_refreshes += 1
        try:
            self._cooldown_cb_id = BigWorld.callback(delay, self._on_cooldown_refresh_timer)
            self._debug('Scheduled cooldown button refresh in %.2fs (#%d)' % (delay, self._cooldown_refreshes))
        except Exception:
            self._cooldown_cb_id = None

    def _clear_cooldown_timer(self):
        self._cooldown_refreshes = 0
        if self._cooldown_cb_id is not None:
            if BigWorld is not None:
                try:
                    BigWorld.cancelCallback(self._cooldown_cb_id)
                except Exception:
                    pass
            self._cooldown_cb_id = None

    def _on_cooldown_refresh_timer(self):
        self._cooldown_cb_id = None
        fire_fight_button_update()

    def _evaluate_presenter(self, presenter, platoon_ctrl_attr=_PLATOON_CTRL_ATTR, check_enabled=True):
        cfg = self._get_config()
        if not cfg.get('enabled') or not cfg.get('smart_battle_button', {}).get('enabled'):
            return BUTTON_MODE_NATIVE, None

        platoon_ctrl = getattr(presenter, platoon_ctrl_attr, None)
        prb_entity = getattr(presenter, 'prbEntity', None)
        prb_dispatcher = getattr(presenter, 'prbDispatcher', None)
        if platoon_ctrl is None or prb_entity is None or prb_dispatcher is None:
            return BUTTON_MODE_NATIVE, None

        in_platoon = bool(platoon_ctrl.isInPlatoon())
        if not in_platoon:
            return BUTTON_MODE_NATIVE, None

        player_info = prb_dispatcher.getPlayerInfo()
        validation = prb_entity.canPlayerDoAction()
        in_queue = bool(platoon_ctrl.isInQueue())
        in_search = bool(platoon_ctrl.isInSearch())
        presenter_enabled = bool(getattr(presenter, _ENABLED_ATTR, True)) if check_enabled else True
        is_creator = bool(player_info.isCreator) if player_info is not None else False
        is_ready = bool(player_info.isReady) if player_info is not None else False
        in_cooldown = bool(platoon_ctrl.isInCoolDown(REQUEST_TYPE.SET_PLAYER_STATE))
        vehicle_ready = bool(
            hasattr(prb_entity, 'isVehiclesReadyToBattle')
            and prb_entity.isVehiclesReadyToBattle()
        )
        restriction = getattr(validation, 'restriction', None)
        is_valid = bool(getattr(validation, 'isValid', False))
        is_unit_not_full = (_UNIT_NOT_FULL is not None and restriction == _UNIT_NOT_FULL)
        matches_not_ready = is_not_ready_restriction(
            restriction=restriction,
            is_creator=is_creator,
            not_ready_code=UNIT_RESTRICTION.NOT_READY_IN_SLOTS,
            commander_not_selected_code=UNIT_RESTRICTION.COMMANDER_VEHICLE_NOT_SELECTED,
            unit_not_full_code=_UNIT_NOT_FULL,
        )
        squad_state = inspect_squad_state(prb_entity)

        mode = evaluate_battle_button_mode(
            config=cfg,
            in_platoon=in_platoon,
            in_queue=in_queue,
            in_search=in_search,
            presenter_enabled=presenter_enabled,
            in_cooldown=in_cooldown,
            has_player_info=(player_info is not None),
            is_creator=is_creator,
            is_ready=is_ready,
            vehicle_ready=vehicle_ready,
            validation_is_valid=is_valid,
            restriction_matches_not_ready=matches_not_ready,
            is_unit_not_full=is_unit_not_full,
            occupied_slots=squad_state['occupied_slots'],
            all_others_ready=squad_state['all_others_ready'],
            any_other_in_arena=squad_state['any_other_in_arena'],
        )
        info = {
            'mode': mode,
            'prb_entity': prb_entity,
            'in_platoon': in_platoon,
            'in_queue': in_queue,
            'in_search': in_search,
            'is_creator': is_creator,
            'is_ready': is_ready,
            'is_valid': is_valid,
            'vehicle_ready': vehicle_ready,
            'restriction': restriction,
            'in_cooldown': in_cooldown,
            'occupied_slots': squad_state['occupied_slots'],
            'all_others_ready': squad_state['all_others_ready'],
            'any_other_in_arena': squad_state['any_other_in_arena'],
            'unready_names': squad_state['unready_names'],
        }
        return mode, info

    def _log_state_transition(self, info):
        if info is None:
            self._last_debug_state = None
            return
        mode = info['mode']
        if mode != BUTTON_MODE_NATIVE or (not info['is_ready'] and not info['is_valid']):
            state_key = (
                mode,
                info['is_creator'],
                info['is_ready'],
                info['vehicle_ready'],
                info['restriction'],
                info['in_cooldown'],
                info['occupied_slots'],
                info['all_others_ready'],
            )
            if state_key != self._last_debug_state:
                self._last_debug_state = state_key
                self._debug(
                    'Smart Battle button mode=%s (creator=%s, ready=%s, veh_ready=%s, restriction=%s, cd=%s, slots=%d, others_ready=%s)'
                    % (
                        mode,
                        info['is_creator'],
                        info['is_ready'],
                        info['vehicle_ready'],
                        info['restriction'],
                        info['in_cooldown'],
                        info['occupied_slots'],
                        info['all_others_ready'],
                    )
                )
        else:
            self._last_debug_state = None

    def _on_one_click_ready_response(self, ok):
        if not ok and self._pending_one_click is not None:
            self._debug('One-click battle cancelled: togglePlayerReadyAction returned False')
            self._pending_one_click = None

    def _maybe_complete_one_click(self, presenter_self, info):
        pending = self._pending_one_click
        if pending is None or info is None:
            return
        if (
            _current_time() > pending['deadline']
            or not info['in_platoon']
            or not info['is_creator']
            or info['in_queue']
            or info['in_search']
            or _current_vehicle_inv_id() != pending['veh_inv_id']
        ):
            self._debug('One-click battle aborted due to state/vehicle change or timeout')
            self._pending_one_click = None
            return
        if not info['is_ready']:
            return

        self._pending_one_click = None
        if (
            info['occupied_slots'] > 1
            and info['all_others_ready']
            and not info['any_other_in_arena']
            and info['is_valid']
        ):
            self._debug('One-click ready confirmed; scheduling battle queue start')
            self._schedule_one_click_start(presenter_self)
        else:
            self._debug(
                'One-click ready confirmed, but battle start skipped (slots=%d, others_ready=%s, arena=%s, valid=%s)'
                % (
                    info['occupied_slots'],
                    info['all_others_ready'],
                    info['any_other_in_arena'],
                    info['is_valid'],
                )
            )

    def _schedule_one_click_start(self, presenter_self):
        if BigWorld is None:
            self._dispatch_one_click_start(presenter_self)
            return
        if self._one_click_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._one_click_cb_id)
            except Exception:
                pass
        self._one_click_cb_id = BigWorld.callback(
            0.0, lambda: self._dispatch_one_click_start(presenter_self)
        )

    def _dispatch_one_click_start(self, presenter_self):
        self._one_click_cb_id = None
        if self._orig_on_action is None:
            return
        try:
            platoon_ctrl = getattr(presenter_self, _PLATOON_CTRL_ATTR, None)
            prb_entity = getattr(presenter_self, 'prbEntity', None)
            prb_dispatcher = getattr(presenter_self, 'prbDispatcher', None)
            if platoon_ctrl is None or prb_entity is None or prb_dispatcher is None:
                return
            if not platoon_ctrl.isInPlatoon() or platoon_ctrl.isInQueue() or platoon_ctrl.isInSearch():
                return
            p_info = prb_dispatcher.getPlayerInfo()
            if p_info is None or not p_info.isCreator or not p_info.isReady:
                return
            validation = prb_entity.canPlayerDoAction()
            if not getattr(validation, 'isValid', False):
                return
            squad_state = inspect_squad_state(prb_entity)
            if (
                squad_state['occupied_slots'] <= 1
                or not squad_state['all_others_ready']
                or squad_state['any_other_in_arena']
            ):
                return
            self._log('One-click battle: starting battle queue')
            self._orig_on_action(
                presenter_self, {'action': PrebattleModel.BATTLE_START_ACTION_TYPE}
            )
        except Exception:
            self._log('One-click battle dispatch error:\n%s' % traceback.format_exc())

    def _make_set_states_wrapper(self, orig_fn):
        hooks = self

        def wrapped_set_states(presenter_self):
            result = orig_fn(presenter_self)
            try:
                mode, info = hooks._evaluate_presenter(presenter_self)
                hooks._maybe_complete_one_click(presenter_self, info)
                hooks._log_state_transition(info)

                if mode == BUTTON_MODE_READY_COOLDOWN:
                    hooks._schedule_cooldown_refresh(info['prb_entity'])
                else:
                    hooks._clear_cooldown_timer()

                if mode != BUTTON_MODE_NATIVE:
                    vm = presenter_self.viewModel
                    if mode == BUTTON_MODE_READY_ACTIVE:
                        vm.getStates().update({
                            vm.ACTION_ENABLED: True,
                            vm.PLAYER_CREATOR: False,
                            vm.PLAYER_READY: False,
                            vm.READINESS_AVAILABLE: True,
                        })
                    elif mode == BUTTON_MODE_READY_COOLDOWN:
                        vm.getStates().update({
                            vm.ACTION_ENABLED: False,
                            vm.PLAYER_CREATOR: False,
                            vm.PLAYER_READY: False,
                            vm.READINESS_AVAILABLE: True,
                        })
                    elif mode == BUTTON_MODE_ONE_CLICK_BATTLE:
                        vm.getStates().update({
                            vm.ACTION_ENABLED: True,
                            vm.PLAYER_CREATOR: True,
                            vm.PLAYER_READY: False,
                            vm.READINESS_AVAILABLE: True,
                        })
                    elif mode == BUTTON_MODE_WAIT_FOR_MEMBERS:
                        vm.getStates().update({
                            vm.ACTION_ENABLED: False,
                            vm.PLAYER_CREATOR: True,
                            vm.PLAYER_READY: True,
                            vm.READINESS_AVAILABLE: True,
                        })
            except Exception:
                hooks._log('Smart Battle state error:\n%s' % traceback.format_exc())
            return result

        return wrapped_set_states

    def _make_on_action_wrapper(self, orig_fn):
        hooks = self

        def wrapped_on_action(presenter_self, event):
            try:
                action_type = event.get('action') if event is not None else None
                if action_type in (
                    PrebattleModel.BATTLE_START_ACTION_TYPE,
                    PrebattleModel.BATTLE_READY_ACTION_TYPE,
                ):
                    mode, _info = hooks._evaluate_presenter(presenter_self)
                    if mode in (BUTTON_MODE_READY_COOLDOWN, BUTTON_MODE_WAIT_FOR_MEMBERS):
                        return None
                    if mode == BUTTON_MODE_READY_ACTIVE:
                        skip_ammo = bool(
                            hooks._get_config()
                            .get('smart_battle_button', {})
                            .get('skip_ammo_check', False)
                        )
                        hooks._log(
                            'Header Battle/Ready button clicked -> setting ready (skip_ammo_check=%s)'
                            % skip_ammo
                        )
                        hooks._toggle_ready_fn(skip_ammo, 'header_button')
                        return None
                    if mode == BUTTON_MODE_ONE_CLICK_BATTLE:
                        skip_ammo = bool(
                            hooks._get_config()
                            .get('smart_battle_button', {})
                            .get('skip_ammo_check', False)
                        )
                        hooks._pending_one_click = {
                            'veh_inv_id': _current_vehicle_inv_id(),
                            'deadline': _current_time() + _ONE_CLICK_TIMEOUT_SECONDS,
                            'presenter': presenter_self,
                        }
                        hooks._log(
                            'Header Battle/Ready button clicked -> one-click ready+battle (skip_ammo_check=%s)'
                            % skip_ammo
                        )
                        hooks._toggle_ready_fn(
                            skip_ammo,
                            'header_one_click',
                            on_done=hooks._on_one_click_ready_response,
                        )
                        return None
            except Exception:
                hooks._log('Smart Battle click error:\n%s' % traceback.format_exc())
            return orig_fn(presenter_self, event)

        return wrapped_on_action

    def _make_create_tooltip_wrapper(self, orig_fn):
        hooks = self

        def wrapped_create_tooltip(presenter_self):
            try:
                mode, info = hooks._evaluate_presenter(
                    presenter_self,
                    platoon_ctrl_attr=_FS_PLATOON_CTRL_ATTR,
                    check_enabled=False,
                )
                lang = hooks._get_lang()
                if mode == BUTTON_MODE_WAIT_FOR_MEMBERS:
                    names = info.get('unready_names', []) if info else []
                    if names:
                        body = tr(lang, 'tip.btn_wait_body') % u', '.join(names)
                    else:
                        body = tr(lang, 'tip.btn_wait_body_generic')
                    return _fmt_tooltip(tr(lang, 'tip.btn_wait_header'), body)
                if mode == BUTTON_MODE_READY_COOLDOWN:
                    return _fmt_tooltip(
                        tr(lang, 'tip.btn_cd_header'),
                        tr(lang, 'tip.btn_cd_body'),
                    )
            except Exception:
                hooks._debug('Smart Battle tooltip error: %s' % traceback.format_exc())
            return orig_fn(presenter_self)

        return wrapped_create_tooltip
