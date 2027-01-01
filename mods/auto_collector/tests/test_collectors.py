# -*- coding: utf-8 -*-
"""Mocked fail-closed safety tests for all 7 v1 collectors + anti-lootbox scan."""

import os
import sys
import types
import unittest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(SRC_DIR, 'gui', 'mods'))
sys.path.insert(0, os.path.dirname(__file__))

from _wot_stubs import ensure_wot_stubs

BW, DEP, TU = ensure_wot_stubs()

from auto_collector.collectors.advent import AdventCalendarCollector
from auto_collector.collectors.clan_supply import ClanSupplyCollector
from auto_collector.collectors.crew_post_prog import CrewPostProgressionCollector
from auto_collector.collectors.grinch_progression import GrinchProgressionCollector
from auto_collector.collectors.ho_friends import HolidayOpsFriendsCollector
from auto_collector.collectors.ho_piggy_bank import HolidayOpsPiggyBankCollector
from auto_collector.collectors.ho_resources import HolidayOpsResourcesCollector
from auto_collector.collectors.ho_sacks import HolidayOpsSacksCollector
from auto_collector.collectors.pet_synergy import PetFirstClickSynergyCollector


class _FakeResult(object):
    def __init__(self, success=True, userMsg=u''):
        self.success = success
        self.userMsg = userMsg


class _FakeDoorState(object):
    OPENED = 'opened'
    CLOSED = 'closed'
    EXPIRED = 'expired'
    READY_TO_OPEN = 'ready'


class TestAdventSafety(unittest.TestCase):
    def _setup(self, active_phase, current_day, opened, state_map):
        calls = []

        class FakeCtrl(object):
            def isAvailableAndActivePhase(self):
                return active_phase

            def getCurrentDayNumber(self):
                return current_day

            def isDoorOpened(self, day_id):
                return day_id in opened

        class FakeProc(object):
            def __init__(self, day_id, currency):
                self.day_id = day_id
                self.currency = currency

            def request(self):
                calls.append((self.day_id, self.currency))
                return _FakeResult(True)

        def fake_get_state(day_id, _first, adventController=None):
            assert adventController is not None
            return state_map.get(day_id, _FakeDoorState.EXPIRED)

        col = AdventCalendarCollector()
        DEP._registry['IAdvent'] = FakeCtrl()
        col._import_api = lambda: ('IAdvent', FakeProc, _FakeDoorState, fake_get_state)
        return col, calls

    def test_opens_only_free_ready_doors_with_empty_currency(self):
        BW._scheduled.clear()
        col, calls = self._setup(
            active_phase=True,
            current_day=30,
            opened=set([28]),
            state_map={29: _FakeDoorState.READY_TO_OPEN, 30: _FakeDoorState.READY_TO_OPEN},
        )
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(len(probed), 1)
        self.assertEqual(probed[0].count, 2)

        results = []
        col.collect(lambda r: results.append(r))
        # First door opens immediately; second door must wait >= 2.0s to avoid server COOLDOWN.
        self.assertEqual(calls, [(29, '')])
        self.assertEqual(len(BW._scheduled), 1)
        cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
        self.assertGreaterEqual(delay, 2.0)
        BW._scheduled.pop(cb_id)
        fn()
        self.assertEqual(calls, [(29, ''), (30, '')])
        self.assertEqual(results[0].status, 'ok')

    def test_retries_once_on_server_cooldown(self):
        BW._scheduled.clear()
        attempts = []

        class FakeCtrl(object):
            def isAvailableAndActivePhase(self):
                return True

            def getCurrentDayNumber(self):
                return 30

            def isDoorOpened(self, _day_id):
                return False

        class FakeProc(object):
            def __init__(self, day_id, currency):
                self.day_id = day_id
                self.currency = currency

            def request(self):
                attempts.append((self.day_id, self.currency))
                if len(attempts) == 2:
                    return _FakeResult(False, u'COOLDOWN')
                return _FakeResult(True)

        col = AdventCalendarCollector()
        DEP._registry['IAdvent'] = FakeCtrl()
        col._import_api = lambda: (
            'IAdvent',
            FakeProc,
            _FakeDoorState,
            lambda day_id, _first, adventController=None: _FakeDoorState.READY_TO_OPEN,
        )
        results = []
        col.collect(lambda r: results.append(r))
        delays = []
        while BW._scheduled:
            cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
            delays.append(delay)
            BW._scheduled.pop(cb_id)
            fn()
        self.assertEqual(attempts, [(29, ''), (30, ''), (30, '')])
        self.assertEqual(delays, [2.0, 3.0])
        self.assertEqual(results[0].status, 'ok')
        self.assertIn(u'29, 30', results[0].summary)

    def test_refuses_post_active_phase_and_expired_doors(self):
        col, calls = self._setup(
            active_phase=False,
            current_day=31,
            opened=set(),
            state_map={30: _FakeDoorState.READY_TO_OPEN, 31: _FakeDoorState.READY_TO_OPEN},
        )
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed, [None])
        results = []
        col.collect(lambda r: results.append(r))
        self.assertEqual(calls, [])
        self.assertEqual(results[0].status, 'skipped')

        col2, calls2 = self._setup(
            active_phase=True,
            current_day=30,
            opened=set(),
            state_map={29: _FakeDoorState.EXPIRED, 30: _FakeDoorState.OPENED},
        )
        results2 = []
        col2.collect(lambda r: results2.append(r))
        self.assertEqual(calls2, [])
        self.assertEqual(results2[0].status, 'skipped')


class TestHolidayOpsCollectors(unittest.TestCase):
    def test_resources_checks_cooldown_and_friend_hangar(self):
        calls = []

        class FakeHO(object):
            def isEnabled(self):
                return True

        class FakeFriend(object):
            def __init__(self, in_friend):
                self._in = in_friend

            @property
            def isInFriendHangar(self):
                return self._in

        class FakeProc(object):
            def request(self):
                calls.append('collect')
                return _FakeResult(True)

        DEP._registry['HO'] = FakeHO()
        DEP._registry['Items'] = object()
        DEP._registry['Friend'] = FakeFriend(True)
        col = HolidayOpsResourcesCollector()
        col._import_api = lambda: ('HO', 'Friend', 'Items', FakeProc, lambda **kw: True)
        res = []
        col.collect(lambda r: res.append(r))
        self.assertEqual(calls, [])
        self.assertEqual(res[0].status, 'skipped')

        DEP._registry['Friend'] = FakeFriend(False)
        res2 = []
        col.collect(lambda r: res2.append(r))
        self.assertEqual(calls, ['collect'])
        self.assertEqual(res2[0].status, 'ok')

    def test_piggy_bank_claims_only_when_completed_gt_received(self):
        calls = []

        class FakeHO(object):
            def isEnabled(self):
                return True

        class FakeProc(object):
            def request(self):
                calls.append('piggy')
                return _FakeResult(True)

        DEP._registry['HO'] = FakeHO()
        DEP._registry['Items'] = object()
        DEP._registry['Events'] = object()
        col = HolidayOpsPiggyBankCollector()
        col._import_api = lambda: ('HO', 'Items', 'Events', FakeProc, lambda **kw: (10, 2, 2, 10))
        out = []
        col.collect(lambda r: out.append(r))
        self.assertEqual(calls, [])
        self.assertEqual(out[0].status, 'skipped')

        col._import_api = lambda: ('HO', 'Items', 'Events', FakeProc, lambda **kw: (10, 3, 1, 10))
        out2 = []
        col.collect(lambda r: out2.append(r))
        self.assertEqual(calls, ['piggy'])
        self.assertEqual(out2[0].status, 'ok')


class TestFriendsCollectorReturnGuarantee(unittest.TestCase):
    def test_always_leaves_friend_hangar_even_on_error(self):
        BW._scheduled.clear()
        trace = []

        class Keys(object):
            SPA_ID = 'spa_id'
            RESOURCES_COOLDOWN = 'cd'
            IS_REMOVED = 'removed'

        class FakeHO(object):
            def isEnabled(self):
                return True

        class FakeFriend(object):
            def __init__(self):
                self._in_friend = False
                self.bestFriendList = {
                    1: {'spa_id': 1, 'cd': 500, 'removed': False},
                    2: {'spa_id': 2, 'cd': 2000, 'removed': False},
                    3: {'spa_id': 3, 'cd': 100, 'removed': True},
                    4: {'spa_id': 4, 'cd': 600, 'removed': False},
                }

            @property
            def isServiceEnabled(self):
                return True

            @property
            def isInFriendHangar(self):
                return self._in_friend

            @property
            def hasBeenUpdatedOnce(self):
                return True

            def enterFriendHangar(self, spa_id):
                trace.append(('enter', spa_id))
                self._in_friend = True
                return True

            def getFriendCollectingCooldownTime(self):
                return 0

            def collectFriendResources(self):
                trace.append(('collect',))
                raise RuntimeError('boom')

            def leaveFriendHangar(self):
                trace.append(('leave',))
                self._in_friend = False

        DEP._registry['HO'] = FakeHO()
        friend = FakeFriend()
        DEP._registry['Friend'] = friend
        logged = []
        col = HolidayOpsFriendsCollector(
            get_config=lambda: {'friend_step_delay_sec': 0.5},
            logger=logged.append,
        )
        col._import_api = lambda: ('HO', 'Friend', Keys)

        results = []
        col.collect(lambda r: results.append(r))
        # Drain scheduled step callbacks for friend #4.
        while BW._scheduled:
            cb_id, (_delay, fn) = sorted(BW._scheduled.items())[0]
            BW._scheduled.pop(cb_id)
            fn()

        self.assertFalse(friend.isInFriendHangar)
        self.assertEqual(
            trace,
            [('enter', 1), ('collect',), ('leave',), ('enter', 4), ('collect',), ('leave',)],
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, 'error')
        self.assertEqual(len(logged), 2)
        self.assertTrue(all(u'HO friends error:' in msg for msg in logged))


class TestClanPetCrewCollectors(unittest.TestCase):
    def test_clan_supply_claims_when_available(self):
        sent = []

        class QuestStatus(object):
            REWARD_AVAILABLE = 'avail'
            INCOMPLETE = 'inc'

        class DataNames(object):
            QUESTS_INFO = 'q'
            QUESTS_INFO_POST = 'qp'

        class FakeQuest(object):
            def __init__(self, status):
                self.status = status

        class FakeData(object):
            enabled = True
            previous_rewards = None
            quests = [FakeQuest('avail'), FakeQuest('inc')]

        class FakeInfo(object):
            isWaitingResponse = False
            data = FakeData()

        class FakeProvider(object):
            def getQuestsInfo(self):
                return FakeInfo()

        class FakeClanCache(object):
            isInClan = True
            clanSupplyProvider = FakeProvider()

        class FakeResponse(object):
            def isSuccess(self):
                return True

        class FakeWeb(object):
            def sendRequest(self, ctx=None):
                sent.append(ctx)
                return FakeResponse()

        DEP._registry['Web'] = FakeWeb()
        col = ClanSupplyCollector()
        col._import_api = lambda: (FakeClanCache(), DataNames, QuestStatus, lambda: 'CLAIM_CTX', 'Web')
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed[0].count, 1)
        res = []
        col.collect(lambda r: res.append(r))
        self.assertEqual(sent, ['CLAIM_CTX'])
        self.assertEqual(res[0].status, 'ok')

        # Zero-valued previous_rewards dict must NOT trigger a 409 claim request.
        class EmptyPrevData(object):
            enabled = True
            previous_rewards = {'industrial_resource': 0, 'tourcoin': 0}
            quests = [FakeQuest('inc')]

        class EmptyPrevInfo(object):
            isWaitingResponse = False
            data = EmptyPrevData()

        FakeProvider.getQuestsInfo = lambda _self: EmptyPrevInfo()
        sent2 = []
        DEP._registry['Web'] = type('W', (), {'sendRequest': lambda _self, ctx=None: sent2.append(ctx) or FakeResponse()})()
        probed2 = []
        col.probe(lambda item: probed2.append(item))
        self.assertEqual(probed2, [None])
        res2 = []
        col.collect(lambda r: res2.append(r))
        self.assertEqual(sent2, [])
        self.assertEqual(res2[0].status, 'skipped')

    def test_pet_synergy_calls_first_click_only(self):
        calls = []

        class FakePetCtrl(object):
            petProxy = None

            @property
            def isEnabled(self):
                return True

            def isFirstClickEnable(self):
                return True

            def getActivePet(self):
                return 7

        class FakeSynergy(object):
            @staticmethod
            def isFirstClickSynergyAvailable(pet_id):
                return pet_id == 7

        class FakeProc(object):
            def __init__(self, pet_id):
                self.pet_id = pet_id

            def request(self):
                calls.append(self.pet_id)
                return _FakeResult(True)

        DEP._registry['Pet'] = FakePetCtrl()
        col = PetFirstClickSynergyCollector()
        col._import_api = lambda: ('Pet', FakeProc, FakeSynergy)
        res = []
        col.collect(lambda r: res.append(r))
        self.assertEqual(calls, [7])
        self.assertEqual(res[0].status, 'ok')

    def test_crew_post_progression_checks_threshold(self):
        calls = []

        class FakeStats(object):
            postProgressionXP = 250000

        class FakeItems(object):
            stats = FakeStats()

        class FakeItemsCache(object):
            items = FakeItems()

        class FakeBookCache(object):
            def xppToConvert(self):
                return 100000

        class FakeProc(object):
            def __init__(self, amount):
                self.amount = amount

            def request(self):
                calls.append(self.amount)
                return _FakeResult(True)

        DEP._registry['ItemsCache'] = FakeItemsCache()
        col = CrewPostProgressionCollector()
        col._import_api = lambda: ('ItemsCache', FakeProc, lambda: FakeBookCache())
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed[0].count, 2)
        res = []
        col.collect(lambda r: res.append(r))
        self.assertEqual(calls, [100000])
        self.assertEqual(res[0].status, 'ok')


class TestGrinchProgressionCollector(unittest.TestCase):
    def test_claims_steps_sequentially_across_chapters(self):
        BW._scheduled.clear()
        calls = []

        class FakeGrinchCtrl(object):
            @property
            def isEnabled(self):
                return True

            def getActiveChapters(self):
                return {1: {'id': 1}, 2: {'id': 2}}

            def getUserProgression(self):
                return {1: 0, 2: 0}

            def getPoints(self):
                return 50

        class FakeProc(object):
            def __init__(self, chapter_id, step_id):
                self.chapter_id = chapter_id
                self.step_id = step_id

            def request(self):
                calls.append((self.chapter_id, self.step_id))
                return _FakeResult(True)

        def fake_get_steps(_active, _prog, _tokens):
            return {2: [1], 1: [1, 2]}

        DEP._registry['IGrinch'] = FakeGrinchCtrl()
        col = GrinchProgressionCollector(get_lang=lambda: 'cs')
        col._import_api = lambda: ('IGrinch', FakeProc, fake_get_steps)
        self.assertTrue(col.is_available())
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed[0].count, 3)

        results = []
        col.collect(lambda r: results.append(r))
        delays = []
        while BW._scheduled:
            cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
            delays.append(delay)
            BW._scheduled.pop(cb_id)
            fn()
        self.assertEqual(calls, [(1, 1), (1, 2), (2, 1)])
        self.assertEqual(delays, [1.0, 1.0])
        self.assertEqual(results[0].status, 'ok')
        self.assertIn(u'3', results[0].summary)

    def test_skips_when_disabled(self):
        class FakeDisabledCtrl(object):
            @property
            def isEnabled(self):
                return False

        DEP._registry['IGrinch'] = FakeDisabledCtrl()
        col = GrinchProgressionCollector()
        col._import_api = lambda: ('IGrinch', object, lambda *a: {1: [1]})
        self.assertFalse(col.is_available())
        res = []
        col.collect(lambda r: res.append(r))
        self.assertEqual(res[0].status, 'skipped')


class TestHolidayOpsSacksCollector(unittest.TestCase):
    def _make_sack_const(self):
        class FakeSackConst(object):
            TYPE = 'hoSack'
            LEVEL_1 = 'hoSackLevel1'
            LEVEL_2 = 'hoSackLevel2'
            ALL = ('hoSackLevel1', 'hoSackLevel2')

        return FakeSackConst

    def _make_box(self, box_type, category, count):
        class FakeBox(object):
            def getType(self):
                return box_type

            def getCategory(self):
                return category

            def getInventoryCount(self):
                return count

        return FakeBox()

    def test_never_opens_large_magic_box_and_respects_level1_flag(self):
        BW._scheduled.clear()
        opened = []
        large_box = self._make_box('ny_box', 'ny_magic', 3)
        sack_l1 = self._make_box('hoSack', 'hoSackLevel1', 2)
        sack_l2 = self._make_box('hoSack', 'hoSackLevel2', 1)

        class FakeHelper(object):
            def getAllBoxes(self):
                return [large_box, sack_l1, sack_l2]

        class FakeHO(object):
            sacksHelper = FakeHelper()

            def isEnabled(self):
                return True

        class FakeProc(object):
            def __init__(self, box, count):
                self.box = box
                self.count = count

            def request(self):
                opened.append((self.box.getType(), self.box.getCategory(), self.count))
                return _FakeResult(True)

        DEP._registry['HO'] = FakeHO()
        sack_const = self._make_sack_const()

        # Default (all hoSack levels): opens 2x L1 + 1x L2, NEVER large_box.
        col = HolidayOpsSacksCollector(get_config=lambda: {'ho_sacks_only_level1': False})
        col._import_api = lambda: ('HO', FakeProc, sack_const)
        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed[0].count, 3)

        results = []
        col.collect(lambda r: results.append(r))
        delays = []
        while BW._scheduled:
            cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
            delays.append(delay)
            BW._scheduled.pop(cb_id)
            fn()
        self.assertEqual(
            opened,
            [
                ('hoSack', 'hoSackLevel1', 1),
                ('hoSack', 'hoSackLevel1', 1),
                ('hoSack', 'hoSackLevel2', 1),
            ],
        )
        self.assertEqual(delays, [1.5, 1.5])
        self.assertEqual(results[0].status, 'ok')

        # ho_sacks_only_level1=True: opens ONLY hoSackLevel1.
        opened[:] = []
        col_l1 = HolidayOpsSacksCollector(get_config=lambda: {'ho_sacks_only_level1': True})
        col_l1._import_api = lambda: ('HO', FakeProc, sack_const)
        probed_l1 = []
        col_l1.probe(lambda item: probed_l1.append(item))
        self.assertEqual(probed_l1[0].count, 2)
        results_l1 = []
        col_l1.collect(lambda r: results_l1.append(r))
        while BW._scheduled:
            cb_id, (_delay, fn) = sorted(BW._scheduled.items())[0]
            BW._scheduled.pop(cb_id)
            fn()
        self.assertEqual(
            opened,
            [('hoSack', 'hoSackLevel1', 1), ('hoSack', 'hoSackLevel1', 1)],
        )


class TestAntiLootboxStaticGuard(unittest.TestCase):
    FORBIDDEN_GLOBAL = (
        'LootBoxOpenProcessor',
        'buySack',
        'BuyHOCoinProcessor',
        'buyNyCoins',
        'PurchaseProgressionStageCtx',
        'SelectPetActiveBonusProcessor',
        'ReceiveOfferGiftProcessor',
        'PetPurchaseProcessor',
    )

    def test_no_forbidden_identifiers_in_src(self):
        import re
        from auto_collector import DEFAULT_COLLECTOR_MODES

        self.assertEqual(DEFAULT_COLLECTOR_MODES.get('ho_gift_machine'), 'off')
        for root, _, files in os.walk(SRC_DIR):
            for name in files:
                if not name.endswith('.py'):
                    continue
                path = os.path.join(root, name)
                with open(path, 'rb') as fh:
                    text = fh.read().decode('utf-8')
                for forbidden in self.FORBIDDEN_GLOBAL:
                    self.assertIsNone(
                        re.search(r'\b%s\b' % re.escape(forbidden), text),
                        'Forbidden symbol %s found in %s' % (forbidden, path),
                    )
                if name == 'ho_sacks.py':
                    self.assertIn('sack_const.TYPE', text)
                    self.assertIn('sack_const.ALL', text)
                    self.assertIn('sack_const.LEVEL_1', text)
                else:
                    self.assertIsNone(
                        re.search(r'\bHOLootBoxOpenProcessor\b', text),
                        'HOLootBoxOpenProcessor allowed only in collectors/ho_sacks.py (found in %s)' % path,
                    )
                if name == 'ho_gift_machine.py':
                    self.assertIn('getCoinType', text)
                    self.assertIn('getCoinID', text)
                    self.assertIn('getInventoryCount', text)
                else:
                    self.assertIsNone(
                        re.search(r'\bApplyHOCoinProcessor\b', text),
                        'ApplyHOCoinProcessor allowed only in collectors/ho_gift_machine.py (found in %s)' % path,
                    )


if __name__ == '__main__':
    unittest.main()
