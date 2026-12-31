# -*- coding: utf-8 -*-
"""Unit tests for HolidayOpsGiftMachineCollector and config activation helpers."""

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'gui', 'mods')))
sys.path.insert(0, os.path.dirname(__file__))

from _wot_stubs import ensure_wot_stubs

BW, DEP, _ = ensure_wot_stubs()

from auto_collector.collectors.ho_gift_machine import HolidayOpsGiftMachineCollector
from auto_collector.core import (
    CollectItem,
    detect_newly_activated_collectors,
    is_reminder_enabled,
    merge_and_validate_config,
    should_suppress_reminder,
)


class _FakeResult(object):
    def __init__(self, success=True, userMsg=u''):
        self.success = success
        self.userMsg = userMsg


class _FakeBox(object):
    def __init__(self, box_type='hoCoin', box_id=42, count=1):
        self._type = box_type
        self._id = box_id
        self._count = count

    def getType(self):
        return self._type

    def getID(self):
        return self._id

    def getInventoryCount(self):
        return self._count


class _FakeCurrencies(object):
    def __init__(self, box):
        self.box = box
        self.calls = 0

    def getCoins(self):
        self.calls += 1
        return self.box


class _FakeHO(object):
    def __init__(self, enabled=True, box=None):
        self._enabled = enabled
        self.currencies = _FakeCurrencies(box) if box is not None else None

    def isEnabled(self):
        return self._enabled


class _FakeFriend(object):
    def __init__(self, in_friend=False):
        self.isInFriendHangar = in_friend


class _FakeGM(object):
    def __init__(self, busy=False):
        self.isGiftMachineBusy = busy


class TestGiftMachineCollector(unittest.TestCase):
    def _setup(self, ho_ctrl, friend_ctrl=None, gm_ctrl=None, proc_cls=None, fallback_box=None, lang='cs'):
        DEP._registry['IHO'] = ho_ctrl
        DEP._registry['IFriend'] = friend_ctrl
        DEP._registry['IGM'] = gm_ctrl
        col = HolidayOpsGiftMachineCollector(get_lang=lambda: lang)
        col._import_api = lambda: (
            'IHO',
            'IFriend',
            'IGM',
            proc_cls,
            lambda: fallback_box,
            lambda: 'hoCoin',
            lambda: 42,
        )
        return col

    def test_fail_closed_guards(self):
        BW._scheduled.clear()
        calls = []

        class FakeProc(object):
            def __init__(self, box, count):
                calls.append((box.getID(), count))

            def request(self):
                return _FakeResult(True)

        cases = [
            (_FakeHO(enabled=False, box=_FakeBox()), None, None),
            (_FakeHO(enabled=True, box=_FakeBox(box_type='ny_box')), None, None),
            (_FakeHO(enabled=True, box=_FakeBox(box_id=999)), None, None),
            (_FakeHO(enabled=True, box=_FakeBox(count=0)), None, None),
            (_FakeHO(enabled=True, box=_FakeBox(count=2)), _FakeFriend(in_friend=True), None),
            (_FakeHO(enabled=True, box=_FakeBox(count=2)), _FakeFriend(in_friend=False), _FakeGM(busy=True)),
        ]
        for ho_ctrl, friend_ctrl, gm_ctrl in cases:
            col = self._setup(ho_ctrl, friend_ctrl, gm_ctrl, FakeProc)
            probed = []
            col.probe(probed.append)
            self.assertEqual(probed, [None])
            res = []
            col.collect(res.append)
            self.assertEqual(res[0].status, 'skipped')
        self.assertEqual(calls, [])

    def test_spins_sequentially_with_fresh_box_and_count_1(self):
        BW._scheduled.clear()
        box = _FakeBox(count=3)
        ho_ctrl = _FakeHO(enabled=True, box=box)
        calls = []

        class FakeProc(object):
            def __init__(self, loot_box, count):
                self._box = loot_box
                self._count = count

            def request(self):
                calls.append((self._box.getType(), self._box.getID(), self._count))
                self._box._count -= 1
                return _FakeResult(True)

        col = self._setup(ho_ctrl, _FakeFriend(False), _FakeGM(False), FakeProc, lang='cs')
        probed = []
        col.probe(probed.append)
        self.assertEqual(probed[0].count, 3)

        results = []
        col.collect(results.append)
        delays = []
        while BW._scheduled:
            cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
            delays.append(delay)
            BW._scheduled.pop(cb_id)
            fn()
        self.assertEqual(
            calls,
            [('hoCoin', 42, 1), ('hoCoin', 42, 1), ('hoCoin', 42, 1)],
        )
        self.assertEqual(delays, [1.5, 1.5])
        self.assertGreaterEqual(ho_ctrl.currencies.calls, 4)
        self.assertEqual(results[0].status, 'ok')
        self.assertEqual(results[0].summary, u'Dárkový automat — točeno (3)')

    def test_cooldown_retries_once_and_hard_error_fails_fast(self):
        BW._scheduled.clear()
        box = _FakeBox(count=4)
        ho_ctrl = _FakeHO(enabled=True, box=box)
        attempts = []

        class FakeProc(object):
            def __init__(self, loot_box, _count):
                self._box = loot_box

            def request(self):
                attempts.append(len(attempts) + 1)
                idx = len(attempts)
                if idx == 1:
                    self._box._count -= 1
                    return _FakeResult(True)
                if idx == 2:
                    return _FakeResult(False, u'COOLDOWN')
                if idx == 3:
                    return _FakeResult(False, u'SERVER_ERROR')
                return _FakeResult(True)

        col = self._setup(ho_ctrl, _FakeFriend(False), _FakeGM(False), FakeProc, lang='en')
        results = []
        col.collect(results.append)
        delays = []
        while BW._scheduled:
            cb_id, (delay, fn) = sorted(BW._scheduled.items())[0]
            delays.append(delay)
            BW._scheduled.pop(cb_id)
            fn()
        # Attempt 1 ok, attempt 2 COOLDOWN -> retry 3.0s, attempt 3 hard error -> stop immediately.
        self.assertEqual(attempts, [1, 2, 3])
        self.assertEqual(delays, [1.5, 3.0])
        self.assertEqual(results[0].status, 'ok')
        self.assertEqual(results[0].summary, u'Gift Machine — 1 ok, 1 err')

    def test_cleanup_aborts_pending_spin(self):
        BW._scheduled.clear()
        box = _FakeBox(count=3)
        ho_ctrl = _FakeHO(enabled=True, box=box)
        calls = []

        class FakeProc(object):
            def __init__(self, loot_box, count):
                self._box = loot_box
                self._count = count

            def request(self):
                calls.append(self._count)
                self._box._count -= 1
                return _FakeResult(True)

        col = self._setup(ho_ctrl, _FakeFriend(False), _FakeGM(False), FakeProc)
        col.collect(lambda _r: None)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(BW._scheduled), 1)
        col.cleanup()
        self.assertEqual(BW._scheduled, {})

    def test_dynamic_timeout_scaling_and_cap(self):
        col = HolidayOpsGiftMachineCollector()
        self.assertEqual(col.get_collect_timeout(None), 35.0)
        self.assertEqual(col.get_collect_timeout(CollectItem('ho_gift_machine', u'GM', count=2)), 35.0)
        self.assertEqual(col.get_collect_timeout(CollectItem('ho_gift_machine', u'GM', count=20)), 90.0)
        self.assertEqual(col.get_collect_timeout(CollectItem('ho_gift_machine', u'GM', count=500)), 600.0)

    def test_activation_diff_and_reminder_suppression(self):
        base = merge_and_validate_config({})
        self.assertEqual(detect_newly_activated_collectors(base, base), (False, []))

        debug_only = merge_and_validate_config({'debug_log': True})
        self.assertEqual(detect_newly_activated_collectors(base, debug_only), (False, []))

        gm_auto = merge_and_validate_config({'collectors': {'ho_gift_machine': 'auto'}})
        should_rescan, activated = detect_newly_activated_collectors(base, gm_auto)
        self.assertTrue(should_rescan)
        self.assertEqual(activated, ['ho_gift_machine'])
        # Apply -> OK idempotence: second call with identical config does nothing.
        self.assertEqual(detect_newly_activated_collectors(gm_auto, gm_auto), (False, []))

        # Reminder suppression follows collector state.
        self.assertFalse(should_suppress_reminder(base, 'ho_gift_machine'))
        self.assertTrue(is_reminder_enabled(base, 'ho_gift_machine'))
        self.assertTrue(should_suppress_reminder(gm_auto, 'ho_gift_machine'))
        self.assertFalse(is_reminder_enabled(gm_auto, 'ho_gift_machine'))

        gm_notify = merge_and_validate_config({'collectors': {'ho_gift_machine': 'notify'}})
        self.assertTrue(should_suppress_reminder(gm_notify, 'ho_gift_machine'))
        self.assertFalse(is_reminder_enabled(gm_notify, 'ho_gift_machine'))

        disabled = merge_and_validate_config({'enabled': False})
        self.assertEqual(detect_newly_activated_collectors(base, disabled), (False, []))
        should_re_enable, re_activated = detect_newly_activated_collectors(disabled, base)
        self.assertTrue(should_re_enable)
        self.assertIn('clan_supply', re_activated)
        self.assertNotIn('ho_gift_machine', re_activated)


if __name__ == '__main__':
    unittest.main()
