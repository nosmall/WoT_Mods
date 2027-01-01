# -*- coding: utf-8 -*-
"""Mocked fail-closed safety tests for pet_event and pet_synergy edge cases."""

import os
import sys
import unittest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(SRC_DIR, 'gui', 'mods'))
sys.path.insert(0, os.path.dirname(__file__))

from _wot_stubs import ensure_wot_stubs

_BW, DEP, _TU = ensure_wot_stubs()

from auto_collector.collectors.pet_event import PetEventCollector
from auto_collector.collectors.pet_synergy import PetFirstClickSynergyCollector


class _FakeResult(object):
    def __init__(self, success=True, userMsg=u'', auxData=None):
        self.success = success
        self.userMsg = userMsg
        self.auxData = auxData if auxData is not None else {}


class _FakePetCtrl(object):
    petProxy = None

    def __init__(
        self,
        enabled=True,
        unlocked=(3,),
        active_pet=3,
        active_event=101,
        promoting=False,
        in_fullscreen=False,
        first_click_enabled=True,
    ):
        self._enabled = enabled
        self._unlocked = list(unlocked)
        self._active_pet = active_pet
        self._active_event = active_event
        self._promoting = promoting
        self._in_fullscreen = in_fullscreen
        self._first_click_enabled = first_click_enabled

    @property
    def isEnabled(self):
        return self._enabled

    def getUnlockedPets(self):
        return self._unlocked

    def getActivePet(self):
        return self._active_pet

    def getActiveEvent(self):
        return self._active_event

    def isPetInHangarPromoting(self):
        return self._promoting

    def isInEventFullscreen(self):
        return self._in_fullscreen

    def isFirstClickEnable(self):
        return self._first_click_enabled


class TestPetEventCollector(unittest.TestCase):
    def _make_collector(self, ctrl, result=None):
        calls = []

        class FakeProc(object):
            def request(self):
                calls.append('open_event')
                return result if result is not None else _FakeResult(True, auxData={'eventID': 101})

        DEP._registry['Pet'] = ctrl
        col = PetEventCollector(get_lang=lambda: 'cs')
        col._import_api = lambda: ('Pet', FakeProc)
        return col, calls

    def test_probes_and_claims_valid_active_event(self):
        ctrl = _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=42)
        col, calls = self._make_collector(ctrl, _FakeResult(True, auxData={'eventID': 42}))
        self.assertTrue(col.is_available())

        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(len(probed), 1)
        self.assertEqual(probed[0].collector_id, 'pet_event')
        self.assertEqual(probed[0].count, 1)
        self.assertEqual(probed[0].dedupe_key, u'pet_event:42')

        results = []
        col.collect(lambda r: results.append(r))
        self.assertEqual(calls, ['open_event'])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, 'ok')
        self.assertEqual(results[0].summary, u'Pes (událost) — sebráno')

    def test_fail_closed_guards_block_claim(self):
        cases = [
            ('disabled', _FakePetCtrl(enabled=False, active_event=10)),
            ('no_unlocked', _FakePetCtrl(enabled=True, unlocked=(), active_pet=3, active_event=10)),
            ('invalid_pet_zero', _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=0, active_event=10)),
            ('promoting', _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=10, promoting=True)),
            ('in_fullscreen', _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=10, in_fullscreen=True)),
            ('no_event_zero', _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=0)),
        ]
        for label, ctrl in cases:
            col, calls = self._make_collector(ctrl)
            probed = []
            col.probe(lambda item: probed.append(item))
            self.assertEqual(probed, [None], 'probe should return None for case: %s' % label)

            results = []
            col.collect(lambda r: results.append(r))
            self.assertEqual(calls, [], 'processor must not run for case: %s' % label)
            self.assertEqual(results[0].status, 'skipped', 'collect should skip for case: %s' % label)

    def test_reports_server_error_cleanly(self):
        ctrl = _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=7)
        col, calls = self._make_collector(ctrl, _FakeResult(False, userMsg=u'COOLDOWN'))

        results = []
        col.collect(lambda r: results.append(r))
        self.assertEqual(calls, ['open_event'])
        self.assertEqual(results[0].status, 'error')
        self.assertEqual(results[0].error, u'COOLDOWN')

    def test_empty_response_uses_localized_error(self):
        ctrl = _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=3, active_event=7)
        DEP._registry['Pet'] = ctrl
        calls = []

        class FakeProc(object):
            def request(self):
                calls.append('open_event')
                return None

        col = PetEventCollector(get_lang=lambda: 'cs')
        col._import_api = lambda: ('Pet', FakeProc)
        results = []
        col.collect(lambda r: results.append(r))
        self.assertEqual(calls, ['open_event'])
        self.assertEqual(results[0].status, 'error')
        self.assertEqual(results[0].error, u'prázdná odpověď')


class TestPetSynergyInvalidPetIdGuard(unittest.TestCase):
    def test_rejects_invalid_pet_id_zero(self):
        calls = []

        class FakeSynergy(object):
            @staticmethod
            def isFirstClickSynergyAvailable(pet_id):
                return True

        class FakeProc(object):
            def __init__(self, pet_id):
                self.pet_id = pet_id

            def request(self):
                calls.append(self.pet_id)
                return _FakeResult(True)

        DEP._registry['Pet'] = _FakePetCtrl(enabled=True, unlocked=(3,), active_pet=0, first_click_enabled=True)
        col = PetFirstClickSynergyCollector()
        col._import_api = lambda: ('Pet', FakeProc, FakeSynergy)

        probed = []
        col.probe(lambda item: probed.append(item))
        self.assertEqual(probed, [None])

        results = []
        col.collect(lambda r: results.append(r))
        self.assertEqual(calls, [])
        self.assertEqual(results[0].status, 'skipped')


if __name__ == '__main__':
    unittest.main()
