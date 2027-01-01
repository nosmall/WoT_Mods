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
    'BigWorld',
    'CurrentVehicle',
    'gui',
    'gui.shared',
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
    'gui.impl.lobby.page.fight_start',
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


class _DummyMember(object):
    def __init__(self, name, is_ready=False, is_current=False, in_slot=True, in_arena=False):
        self.name = name
        self.isReady = is_ready
        self.isInSlot = in_slot
        self._is_current = is_current
        self._in_arena = in_arena

    def isCurrentPlayer(self):
        return self._is_current

    def isInArena(self):
        return self._in_arena


class _DummyStats(object):
    def __init__(self, occupied_slots=2):
        self.occupiedSlotsCount = occupied_slots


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
    def __init__(self, validation, veh_ready=True, members=None, occupied_slots=2, cd_time=3.5):
        self._validation = validation
        self._veh_ready = veh_ready
        self._members = members if members is not None else [
            _DummyMember(u'Me', is_ready=False, is_current=True),
            _DummyMember(u'Mate', is_ready=False, is_current=False),
        ]
        self._occupied_slots = occupied_slots
        self._cd_time = cd_time

    def canPlayerDoAction(self):
        return self._validation

    def isVehiclesReadyToBattle(self):
        return self._veh_ready

    def getStats(self):
        return _DummyStats(self._occupied_slots)

    def getPlayers(self):
        return dict((idx, m) for idx, m in enumerate(self._members))

    def getCooldownTime(self, _req_type):
        return self._cd_time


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


class _DummyFightStartPresenter(object):
    def __init__(self, platoon_ctrl, prb_entity, prb_dispatcher):
        self._FightStartPresenter__platoonCtrl = platoon_ctrl
        self.prbEntity = prb_entity
        self.prbDispatcher = prb_dispatcher

    def _FightStartPresenter__createTooltipText(self):
        return u'orig_tooltip'


class _FakeBigWorld(object):
    def __init__(self):
        self.now = 100.0
        self._next_id = 1
        self.callbacks = {}
        self.cancelled = []

    def time(self):
        return self.now

    def callback(self, delay, fn):
        cid = self._next_id
        self._next_id += 1
        self.callbacks[cid] = (delay, fn)
        return cid

    def cancelCallback(self, cid):
        self.cancelled.append(cid)
        self.callbacks.pop(cid, None)

    def run_all(self):
        items = list(self.callbacks.items())
        self.callbacks.clear()
        for _cid, (_delay, fn) in items:
            fn()


class _FakeEventBus(object):
    def __init__(self):
        self.events = []

    def handleEvent(self, event, scope=None):
        self.events.append((event, scope))


def _install_stubs():
    saved = {}
    for name in _STUB_NAMES:
        saved[name] = sys.modules.get(name)
        mod = types.ModuleType(name)
        sys.modules[name] = mod

    bw_fake = _FakeBigWorld()
    bw_mod = sys.modules['BigWorld']
    bw_mod.time = bw_fake.time
    bw_mod.callback = bw_fake.callback
    bw_mod.cancelCallback = bw_fake.cancelCallback

    cv_mod = sys.modules['CurrentVehicle']

    class _DummyVehItem(object):
        invID = 42

    class _DummyCurrentVehicle(object):
        item = _DummyVehItem()

    cv_mod.g_currentVehicle = _DummyCurrentVehicle()

    shared_mod = sys.modules['gui.shared']
    event_bus = _FakeEventBus()

    class _FakeScope(object):
        LOBBY = 'lobby'

    class _FakeFightButtonEvent(object):
        FIGHT_BUTTON_UPDATE = 'updateFightButton'

        def __init__(self, event_type):
            self.eventType = event_type

    class _FakeEvents(object):
        FightButtonEvent = _FakeFightButtonEvent

    shared_mod.g_eventBus = event_bus
    shared_mod.EVENT_BUS_SCOPE = _FakeScope
    shared_mod.events = _FakeEvents

    pm_mod = sys.modules['gui.impl.gen.view_models.views.lobby.page.header.prebattle_model']

    class _PrebattleModel(object):
        BATTLE_START_ACTION_TYPE = 'battleStart'
        BATTLE_READY_ACTION_TYPE = 'battleReady'

    pm_mod.PrebattleModel = _PrebattleModel

    pp_mod = sys.modules['gui.impl.lobby.page.prebattle_presenter']
    pp_mod.PrebattlePresenter = _DummyPresenter

    fs_mod = sys.modules['gui.impl.lobby.page.fight_start']
    fs_mod.FightStartPresenter = _DummyFightStartPresenter

    st_mod = sys.modules['gui.prb_control.settings']

    class _REQUEST_TYPE(object):
        SET_PLAYER_STATE = 100

    class _UNIT_RESTRICTION(object):
        NOT_READY_IN_SLOTS = 1
        COMMANDER_VEHICLE_NOT_SELECTED = 33
        UNIT_NOT_FULL = 43

    st_mod.REQUEST_TYPE = _REQUEST_TYPE
    st_mod.UNIT_RESTRICTION = _UNIT_RESTRICTION
    return saved, _PrebattleModel, _DummyPresenter, _DummyFightStartPresenter, bw_fake, event_bus, cv_mod.g_currentVehicle


class TestRuntimeHooks(unittest.TestCase):
    def setUp(self):
        (
            self._saved_modules,
            self._model_cls,
            self._presenter_cls,
            self._fs_cls,
            self._bw,
            self._bus,
            self._cur_veh,
        ) = _install_stubs()
        self._saved_hooks_mod = sys.modules.pop('platoon_quick_ready.hooks', None)
        import platoon_quick_ready.hooks as hooks_mod
        self._hooks_mod = hooks_mod
        self._cfg = {
            'enabled': True,
            'debug_log': True,
            'smart_battle_button': {
                'enabled': True,
                'one_click_battle': False,
                'require_all_ready': False,
                'skip_ammo_check': False,
            },
        }
        self._logs = []
        self._debug_logs = []
        self._toggle_calls = []
        self._toggle_on_done = []

        def _fake_toggle(skip_ammo, src, on_done=None):
            self._toggle_calls.append((skip_ammo, src))
            if on_done is not None:
                self._toggle_on_done.append(on_done)

        self._hooks = hooks_mod.RuntimeHooks(
            get_config=lambda: self._cfg,
            toggle_ready_fn=_fake_toggle,
            logger=self._logs.append,
            debug_logger=self._debug_logs.append,
            get_lang=lambda: 'cs',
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
        self,
        is_creator=True,
        is_ready=False,
        restriction=33,
        is_valid=False,
        veh_ready=True,
        in_cd=False,
        members=None,
        occupied_slots=2,
        cd_time=3.5,
    ):
        return self._presenter_cls(
            platoon_ctrl=_DummyPlatoonCtrl(in_cooldown=in_cd),
            prb_entity=_DummyPrbEntity(
                _DummyValidation(is_valid, restriction),
                veh_ready=veh_ready,
                members=members,
                occupied_slots=occupied_slots,
                cd_time=cd_time,
            ),
            prb_dispatcher=_DummyPrbDispatcher(_DummyPlayerInfo(is_creator, is_ready)),
        )

    def test_commander_restriction_33_overrides_state(self):
        self._hooks.install()
        presenter = self._make_presenter(is_creator=True, restriction=33, veh_ready=True, in_cd=False)
        res = presenter._PrebattlePresenter__setStates()
        self.assertEqual(res, 'orig_states')
        self.assertEqual(presenter.orig_states_called, 1)
        self.assertEqual(
            presenter.viewModel.getStates(),
            {
                presenter.viewModel.ACTION_ENABLED: True,
                presenter.viewModel.PLAYER_CREATOR: False,
                presenter.viewModel.PLAYER_READY: False,
                presenter.viewModel.READINESS_AVAILABLE: True,
            },
        )

    def test_cooldown_keeps_ready_disabled_and_schedules_refresh(self):
        self._hooks.install()
        presenter = self._make_presenter(
            is_creator=True, restriction=33, veh_ready=True, in_cd=True, cd_time=2.5
        )
        presenter._PrebattlePresenter__setStates()
        self.assertEqual(
            presenter.viewModel.getStates(),
            {
                presenter.viewModel.ACTION_ENABLED: False,
                presenter.viewModel.PLAYER_CREATOR: False,
                presenter.viewModel.PLAYER_READY: False,
                presenter.viewModel.READINESS_AVAILABLE: True,
            },
        )
        self.assertEqual(len(self._bw.callbacks), 1)
        delay, _fn = list(self._bw.callbacks.values())[0]
        self.assertAlmostEqual(delay, 2.65, places=2)
        self._bw.run_all()
        self.assertEqual(len(self._bus.events), 1)

        fs = self._fs_cls(presenter._PrebattlePresenter__platoonCtrl, presenter.prbEntity, presenter.prbDispatcher)
        tip = fs._FightStartPresenter__createTooltipText()
        self.assertIn(u'5s', tip)

    def test_unit_not_full_uses_ready_active_not_one_click(self):
        self._cfg['smart_battle_button']['one_click_battle'] = True
        self._hooks.install()
        members = [
            _DummyMember(u'Me', is_ready=False, is_current=True),
            _DummyMember(u'Mate', is_ready=True, is_current=False),
        ]
        presenter = self._make_presenter(
            is_creator=True, restriction=43, veh_ready=True, in_cd=False, members=members
        )
        mode, _info = self._hooks._evaluate_presenter(presenter)
        self.assertEqual(mode, 'ready_active')

    def test_one_click_battle_launches_after_ready_confirmed(self):
        self._cfg['smart_battle_button']['one_click_battle'] = True
        self._hooks.install()
        members = [
            _DummyMember(u'Me', is_ready=False, is_current=True),
            _DummyMember(u'Mate', is_ready=True, is_current=False),
        ]
        presenter = self._make_presenter(
            is_creator=True, is_ready=False, restriction=33, is_valid=False, members=members
        )
        presenter._PrebattlePresenter__setStates()
        self.assertEqual(
            presenter.viewModel.getStates(),
            {
                presenter.viewModel.ACTION_ENABLED: True,
                presenter.viewModel.PLAYER_CREATOR: True,
                presenter.viewModel.PLAYER_READY: False,
                presenter.viewModel.READINESS_AVAILABLE: True,
            },
        )
        ret = presenter._onAction({'action': self._model_cls.BATTLE_START_ACTION_TYPE})
        self.assertIsNone(ret)
        self.assertEqual(self._toggle_calls, [(False, 'header_one_click')])

        # Simulate server confirming player ready while mate is still ready.
        presenter.prbDispatcher._player_info.isReady = True
        presenter.prbEntity._validation.isValid = True
        presenter._PrebattlePresenter__setStates()
        self._bw.run_all()
        self.assertEqual(
            presenter.orig_action_calls,
            [{'action': self._model_cls.BATTLE_START_ACTION_TYPE}],
        )

    def test_one_click_battle_aborts_if_mate_unreadies_or_toggle_fails(self):
        self._cfg['smart_battle_button']['one_click_battle'] = True
        self._hooks.install()
        members = [
            _DummyMember(u'Me', is_ready=False, is_current=True),
            _DummyMember(u'Mate', is_ready=True, is_current=False),
        ]
        presenter = self._make_presenter(
            is_creator=True, is_ready=False, restriction=33, is_valid=False, members=members
        )
        presenter._onAction({'action': self._model_cls.BATTLE_START_ACTION_TYPE})
        self._toggle_on_done[0](False)
        presenter.prbDispatcher._player_info.isReady = True
        presenter.prbEntity._validation.isValid = True
        presenter._PrebattlePresenter__setStates()
        self._bw.run_all()
        self.assertEqual(presenter.orig_action_calls, [])

        # Reset and test mate unreadying before confirmation
        presenter.prbDispatcher._player_info.isReady = False
        presenter.prbEntity._validation.isValid = False
        presenter._onAction({'action': self._model_cls.BATTLE_START_ACTION_TYPE})
        members[1].isReady = False
        presenter.prbDispatcher._player_info.isReady = True
        presenter.prbEntity._validation.isValid = True
        presenter._PrebattlePresenter__setStates()
        self._bw.run_all()
        self.assertEqual(presenter.orig_action_calls, [])

    def test_require_all_ready_locks_button_and_formats_tooltip(self):
        self._cfg['smart_battle_button']['require_all_ready'] = True
        self._hooks.install()
        members = [
            _DummyMember(u'Me', is_ready=True, is_current=True),
            _DummyMember(u'Karel', is_ready=False, is_current=False),
        ]
        presenter = self._make_presenter(
            is_creator=True, is_ready=True, restriction=0, is_valid=True, members=members
        )
        presenter._PrebattlePresenter__setStates()
        self.assertEqual(
            presenter.viewModel.getStates(),
            {
                presenter.viewModel.ACTION_ENABLED: False,
                presenter.viewModel.PLAYER_CREATOR: True,
                presenter.viewModel.PLAYER_READY: True,
                presenter.viewModel.READINESS_AVAILABLE: True,
            },
        )
        fs = self._fs_cls(presenter._PrebattlePresenter__platoonCtrl, presenter.prbEntity, presenter.prbDispatcher)
        tip = fs._FightStartPresenter__createTooltipText()
        self.assertIn(u'Karel', tip)

        # Once Karel is ready, native tooltip and button state are restored.
        members[1].isReady = True
        mode, _info = self._hooks._evaluate_presenter(presenter)
        self.assertEqual(mode, 'native')
        self.assertEqual(fs._FightStartPresenter__createTooltipText(), u'orig_tooltip')

    def test_on_action_calls_toggle_when_ready_active_else_original(self):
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
