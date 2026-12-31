# -*- coding: utf-8 -*-
"""Focused runtime hooks for WoT 2.4.2.2 (Variant A smart Battle/Ready button)."""

import traceback

from gui.impl.gen.view_models.views.lobby.page.header.prebattle_model import (
    PrebattleModel,
)
from gui.impl.lobby.page.prebattle_presenter import PrebattlePresenter
from gui.prb_control.settings import REQUEST_TYPE, UNIT_RESTRICTION

from .core import is_not_ready_restriction, should_override_battle_button

_SET_STATES_ATTR = '_PrebattlePresenter__setStates'
_ENABLED_ATTR = '_PrebattlePresenter__enabled'
_PLATOON_CTRL_ATTR = '_PrebattlePresenter__platoonCtrl'


class RuntimeHooks(object):
    """Installs and cleanly restores targeted PrebattlePresenter wrappers."""

    def __init__(self, get_config, toggle_ready_fn, logger, debug_logger):
        self._get_config = get_config
        self._toggle_ready_fn = toggle_ready_fn
        self._log = logger
        self._debug = debug_logger
        self._installed = False
        self._orig_set_states = None
        self._orig_on_action = None
        self._last_debug_state = None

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
            self._installed = True
        except Exception:
            self._log('Failed to install hooks:\n%s' % traceback.format_exc())
            self.uninstall()

    def uninstall(self):
        try:
            if self._orig_set_states is not None:
                setattr(PrebattlePresenter, _SET_STATES_ATTR, self._orig_set_states)
            if self._orig_on_action is not None:
                PrebattlePresenter._onAction = self._orig_on_action
        except Exception:
            self._log('Failed to restore hooks:\n%s' % traceback.format_exc())
        finally:
            self._orig_set_states = None
            self._orig_on_action = None
            self._installed = False
            self._last_debug_state = None

    def _should_override(self, presenter):
        cfg = self._get_config()
        if not cfg.get('enabled') or not cfg.get('smart_battle_button', {}).get('enabled'):
            return False

        platoon_ctrl = getattr(presenter, _PLATOON_CTRL_ATTR, None)
        prb_entity = presenter.prbEntity
        prb_dispatcher = presenter.prbDispatcher
        if platoon_ctrl is None or prb_entity is None or prb_dispatcher is None:
            return False

        in_platoon = bool(platoon_ctrl.isInPlatoon())
        if not in_platoon:
            return False

        player_info = prb_dispatcher.getPlayerInfo()
        validation = prb_entity.canPlayerDoAction()
        in_queue = bool(platoon_ctrl.isInQueue())
        in_search = bool(platoon_ctrl.isInSearch())
        presenter_enabled = bool(getattr(presenter, _ENABLED_ATTR, True))
        is_creator = bool(player_info.isCreator) if player_info is not None else False
        is_ready = bool(player_info.isReady) if player_info is not None else False
        in_cooldown = bool(platoon_ctrl.isInCoolDown(REQUEST_TYPE.SET_PLAYER_STATE))
        vehicle_ready = bool(
            hasattr(prb_entity, 'isVehiclesReadyToBattle')
            and prb_entity.isVehiclesReadyToBattle()
        )
        restriction = getattr(validation, 'restriction', None)
        is_valid = bool(getattr(validation, 'isValid', False))
        matches_not_ready = is_not_ready_restriction(
            restriction=restriction,
            is_creator=is_creator,
            not_ready_code=UNIT_RESTRICTION.NOT_READY_IN_SLOTS,
            commander_not_selected_code=UNIT_RESTRICTION.COMMANDER_VEHICLE_NOT_SELECTED,
        )

        override = should_override_battle_button(
            config=cfg,
            in_platoon=in_platoon,
            in_queue=in_queue,
            in_search=in_search,
            presenter_enabled=presenter_enabled,
            in_cooldown=in_cooldown,
            has_player_info=(player_info is not None),
            is_ready=is_ready,
            vehicle_ready=vehicle_ready,
            validation_is_valid=is_valid,
            restriction_matches_not_ready=matches_not_ready,
        )
        if override or (not is_ready and not is_valid):
            state_key = (
                override,
                is_creator,
                is_ready,
                vehicle_ready,
                restriction,
                in_cooldown,
            )
            if state_key != self._last_debug_state:
                self._last_debug_state = state_key
                if override:
                    self._debug(
                        'Smart Battle button override active (creator=%s, ready=%s, restriction=%s)'
                        % (is_creator, is_ready, restriction)
                    )
                else:
                    self._debug(
                        'Smart Battle button skipped (creator=%s, veh_ready=%s, restriction=%s, cd=%s)'
                        % (is_creator, vehicle_ready, restriction, in_cooldown)
                    )
        else:
            self._last_debug_state = None
        return override

    def _make_set_states_wrapper(self, orig_fn):
        hooks = self

        def wrapped_set_states(presenter_self):
            result = orig_fn(presenter_self)
            try:
                if hooks._should_override(presenter_self):
                    vm = presenter_self.viewModel
                    vm.getStates().update({
                        vm.ACTION_ENABLED: True,
                        vm.PLAYER_CREATOR: False,
                        vm.PLAYER_READY: False,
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
                ) and hooks._should_override(presenter_self):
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
            except Exception:
                hooks._log('Smart Battle click error:\n%s' % traceback.format_exc())
            return orig_fn(presenter_self, event)

        return wrapped_on_action
