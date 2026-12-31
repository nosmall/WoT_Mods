# -*- coding: utf-8 -*-
"""Python 2.7 unit tests for RuntimeHooks using lightweight WoT stubs."""

import os
import sys
import types
import unittest

SRC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
if os.path.join(SRC_ROOT, 'gui', 'mods') not in sys.path:
    sys.path.insert(0, os.path.join(SRC_ROOT, 'gui', 'mods'))

_STUB_NAMES = (
    'gui',
    'gui.impl',
    'gui.impl.gen',
    'gui.impl.gen.view_models',
    'gui.impl.gen.view_models.views',
    'gui.impl.gen.view_models.views.lobby',
    'gui.impl.gen.view_models.views.lobby.page',
    'gui.impl.gen.view_models.views.lobby.page.header',
    'gui.impl.gen.view_models.views.lobby.page.header.prebattle_model',
    'gui.impl.lobby',
    'gui.impl.lobby.page',
    'gui.impl.lobby.page.prebattle_presenter',
    'gui.prb_control',
    'gui.prb_control.settings',
)


class _DummyStates(dict):
    pass


class _DummyViewModel(object):
    ACTION_ENABLED = 'actionEnabled'
    PLAYER_CREATOR = 'playerCreator'
    PLAYER_READY = 'playerReady'
    READINESS_AVAILABLE = 'readinessAvailable'

    def __init__(self):
        self._states = _DummyStates()

    def getStates(self):
        return self._states


class _DummyPlayerInfo(object):
    def __init__(self, is_creator=False, is_ready=False):
        self.isCreator = is_creator
        self.isReady = is_ready


class _DummyValidation(object):
    def __init__(self, is_valid=False, restriction=0):
        self.isValid = is_valid
        self.restriction = restriction


class _DummyPlatoonCtrl(object):
    def __init__(self, in_platoon=True, in_queue=False, in_search=False, in_cooldown=False):
        self._in_platoon = in_platoon
        self._in_queue = in_queue
        self._in_search = in_search
        self._in_cooldown = in_cooldown

    def isInPlatoon(self):
        return self._in_platoon

    def isInQueue(self):
        return self._in_queue

    def isInSearch(self):
        return self._in_search

    def isInCoolDown(self, _req_type):
        return self._in_cooldown


class _DummyPrbEntity(object):
    def __init__(self, validation, veh_ready=True):
        self._validation = validation
        self._veh_ready = veh_ready

    def canPlayerDoAction(self):
        return self._validation

    def isVehiclesReadyToBattle(self):
        return self._veh_ready


class _DummyPrbDispatcher(object):
    def __init__(self, player_info):
        self._player_info = player_info

    def getPlayerInfo(self):
        return self._player_info


class _DummyPresenter(object):
    def __init__(self, platoon_ctrl, prb_entity, prb_dispatcher, enabled=True):
        self._PrebattlePresenter__platoonCtrl = platoon_ctrl
        self._PrebattlePresenter__enabled = enabled
        self.prbEntity = prb_entity
        self.prbDispatcher = prb_dispatcher
        self.viewModel = _DummyViewModel()
        self.orig_states_called = 0
        self.orig_action_calls = []

    def _PrebattlePresenter__setStates(self):
        self.orig_states_called += 1
        return 'orig_states'

    def _onAction(self, event):
        self.orig_action_calls.append(event)
        return 'orig_action'


def _install_stubs():
    saved = {}
    for name in _STUB_NAMES:
        saved[name] = sys.modules.get(name)
        mod = types.ModuleType(name)
        sys.modules[name] = mod

    pm_mod = sys.modules['gui.impl.gen.view_models.views.lobby.page.header.prebattle_model']

    class _PrebattleModel(object):
        BATTLE_START_ACTION_TYPE = 'battleStart'
        BATTLE_READY_ACTION_TYPE = 'battleReady'

    pm_mod.PrebattleModel = _PrebattleModel

    pp_mod = sys.modules['gui.impl.lobby.page.prebattle_presenter']
    pp_mod.PrebattlePresenter = _DummyPresenter

    st_mod = sys.modules['gui.prb_control.settings']

    class _REQUEST_TYPE(object):
        SET_PLAYER_STATE = 100

    class _UNIT_RESTRICTION(object):
        NOT_READY_IN_SLOTS = 1
        COMMANDER_VEHICLE_NOT_SELECTED = 33

    st_mod.REQUEST_TYPE = _REQUEST_TYPE
    st_mod.UNIT_RESTRICTION = _UNIT_RESTRICTION
    return saved, _PrebattleModel, _DummyPresenter


class TestRuntimeHooks(unittest.TestCase):
    def setUp(self):
        self._saved_modules, self._model_cls, self._presenter_cls = _install_stubs()
        self._saved_hooks_mod = sys.modules.pop('platoon_quick_ready.hooks', None)
        import platoon_quick_ready.hooks as hooks_mod
        self._hooks_mod = hooks_mod
        self._cfg = {
            'enabled': True,
            'debug_log': True,
            'smart_battle_button': {'enabled': True, 'skip_ammo_check': False},
        }
        self._logs = []
        self._debug_logs = []
        self._toggle_calls = []
        self._hooks = hooks_mod.RuntimeHooks(
            get_config=lambda: self._cfg,
            toggle_ready_fn=lambda skip_ammo, src: self._toggle_calls.append((skip_ammo, src)),
            logger=self._logs.append,
            debug_logger=self._debug_logs.append,
        )

    def tearDown(self):
        self._hooks.uninstall()
        sys.modules.pop('platoon_quick_ready.hooks', None)
        if self._saved_hooks_mod is not None:
            sys.modules['platoon_quick_ready.hooks'] = self._saved_hooks_mod
        for name in _STUB_NAMES:
            prev = self._saved_modules.get(name)
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev

    def _make_presenter(
        self, is_creator=True, is_ready=False, restriction=33, veh_ready=True, in_cd=False
    ):
        return self._presenter_cls(
            platoon_ctrl=_DummyPlatoonCtrl(in_cooldown=in_cd),
            prb_entity=_DummyPrbEntity(_DummyValidation(False, restriction), veh_ready=veh_ready),
            prb_dispatcher=_DummyPrbDispatcher(_DummyPlayerInfo(is_creator, is_ready)),
        )

    def test_commander_restriction_33_overrides_state(self):
        self._hooks.install()
        presenter = self._make_presenter(is_creator=True, restriction=33, veh_ready=True, in_cd=False)
        res = presenter._PrebattlePresenter__setStates()
        self.assertEqual(res, 'orig_states')
        self.assertEqual(presenter.orig_states_called, 1)
        states = presenter.viewModel.getStates()
        self.assertEqual(
            states,
            {
                presenter.viewModel.ACTION_ENABLED: True,
                presenter.viewModel.PLAYER_CREATOR: False,
                presenter.viewModel.PLAYER_READY: False,
                presenter.viewModel.READINESS_AVAILABLE: True,
            },
        )

    def test_commander_respects_cooldown_on_restriction_33(self):
        presenter = self._make_presenter(is_creator=True, restriction=33, veh_ready=True, in_cd=True)
        self.assertFalse(self._hooks._should_override(presenter))

    def test_non_creator_restriction_33_does_not_override(self):
        presenter = self._make_presenter(is_creator=False, restriction=33, veh_ready=True, in_cd=False)
        self.assertFalse(self._hooks._should_override(presenter))

    def test_non_creator_not_ready_in_slots_overrides(self):
        presenter = self._make_presenter(is_creator=False, restriction=1, veh_ready=True, in_cd=False)
        self.assertTrue(self._hooks._should_override(presenter))

    def test_debug_log_deduplicates_identical_states(self):
        p1 = self._make_presenter(is_creator=False, restriction=33, veh_ready=True, in_cd=False)
        self.assertFalse(self._hooks._should_override(p1))
        self.assertFalse(self._hooks._should_override(p1))
        self.assertFalse(self._hooks._should_override(p1))
        self.assertEqual(len(self._debug_logs), 1)
        self.assertIn('skipped', self._debug_logs[0])

        p2 = self._make_presenter(is_creator=True, restriction=33, veh_ready=True, in_cd=False)
        self.assertTrue(self._hooks._should_override(p2))
        self.assertTrue(self._hooks._should_override(p2))
        self.assertEqual(len(self._debug_logs), 2)
        self.assertIn('override active', self._debug_logs[1])

    def test_on_action_calls_toggle_when_override_active_else_original(self):
        self._hooks.install()
        p_active = self._make_presenter(is_creator=True, restriction=33, veh_ready=True, in_cd=False)
        evt = {'action': self._model_cls.BATTLE_START_ACTION_TYPE}
        ret = p_active._onAction(evt)
        self.assertIsNone(ret)
        self.assertEqual(self._toggle_calls, [(False, 'header_button')])
        self.assertEqual(p_active.orig_action_calls, [])

        p_inactive = self._make_presenter(is_creator=True, restriction=33, veh_ready=False, in_cd=False)
        ret2 = p_inactive._onAction(evt)
        self.assertEqual(ret2, 'orig_action')
        self.assertEqual(p_inactive.orig_action_calls, [evt])
        self.assertEqual(len(self._toggle_calls), 1)


if __name__ == '__main__':
    unittest.main()
