# -*- coding: utf-8 -*-
"""Unit tests for read-only reminders and optional ModsSettingsAPI adapter."""

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'gui', 'mods')))
sys.path.insert(0, os.path.dirname(__file__))

from _wot_stubs import ensure_wot_stubs

from auto_collector import MOD_ID
from auto_collector.core import merge_and_validate_config
from auto_collector.i18n import tr
from auto_collector.settings_ui import (
    OptionalModsSettingsAdapter,
    apply_msa_settings_to_config,
    config_to_msa_settings,
)


def _ensure_pkg(name):
    if name not in sys.modules:
        mod = types.ModuleType(name)
        mod.__path__ = []
        sys.modules[name] = mod
    return sys.modules[name]


def _install_reminder_stubs(
    bp_ctrl=None,
    sa_ctrl=None,
    events_cache=None,
    ho_ctrl=None,
    ho_coin_box=None,
    offers_provider=None,
    pet_ctrl=None,
    pet_active_bonus=0,
    install_ho=True,
):
    _, dep_mod, _ = ensure_wot_stubs()

    class _IBP(object):
        pass

    class _ISA(object):
        pass

    class _IEvents(object):
        pass

    class _IHO(object):
        pass

    class _IOffers(object):
        pass

    class _IPet(object):
        pass

    dep_mod._registry.clear()
    dep_mod._registry.update({
        _IBP: bp_ctrl,
        _ISA: sa_ctrl,
        _IEvents: events_cache,
        _IHO: ho_ctrl,
        _IOffers: offers_provider,
        _IPet: pet_ctrl,
    })

    _ensure_pkg('skeletons')
    _ensure_pkg('skeletons.gui')
    gc_mod = types.ModuleType('skeletons.gui.game_control')
    gc_mod.IBattlePassController = _IBP
    gc_mod.ISeniorityAwardsController = _ISA
    sys.modules['skeletons.gui.game_control'] = gc_mod

    se_mod = types.ModuleType('skeletons.gui.server_events')
    se_mod.IEventsCache = _IEvents
    sys.modules['skeletons.gui.server_events'] = se_mod

    off_mod = types.ModuleType('skeletons.gui.offers')
    off_mod.IOffersDataProvider = _IOffers
    sys.modules['skeletons.gui.offers'] = off_mod

    pet_sk_mod = types.ModuleType('skeletons.gui.pet_system')
    pet_sk_mod.IPetSystemController = _IPet
    sys.modules['skeletons.gui.pet_system'] = pet_sk_mod

    _ensure_pkg('gui')
    _ensure_pkg('gui.pet_system')
    bh_mod = types.ModuleType('gui.pet_system.bonus_helper')

    class _FakeBonusItem(object):
        @classmethod
        def getActiveBonus(cls):
            return pet_active_bonus

    bh_mod.BonusItem = _FakeBonusItem
    sys.modules['gui.pet_system.bonus_helper'] = bh_mod

    for name in (
        'holiday_ops',
        'holiday_ops.helpers',
        'holiday_ops.helpers.gift_machine_helper',
        'holiday_ops.skeletons',
        'holiday_ops.skeletons.game_control',
    ):
        sys.modules.pop(name, None)

    if install_ho:
        _ensure_pkg('holiday_ops')
        _ensure_pkg('holiday_ops.helpers')
        gm_mod = types.ModuleType('holiday_ops.helpers.gift_machine_helper')
        gm_mod.getHOCoins = lambda itemsCache=None: ho_coin_box
        sys.modules['holiday_ops.helpers.gift_machine_helper'] = gm_mod

        _ensure_pkg('holiday_ops.skeletons')
        ho_gc = types.ModuleType('holiday_ops.skeletons.game_control')
        ho_gc.IHolidayOpsController = _IHO
        sys.modules['holiday_ops.skeletons.game_control'] = ho_gc

    sys.modules.pop('auto_collector.reminders', None)
    import auto_collector.reminders as rem_mod
    return rem_mod


class _FakeBP(object):
    def __init__(self, enabled=True, offer=True, count=0):
        self._enabled = enabled
        self._offer = offer
        self._count = count

    def isEnabled(self):
        return self._enabled

    def isOfferEnabled(self):
        return self._offer

    def getNotChosenRewardCount(self):
        return self._count


class _FakeSeniority(object):
    """Uses real @property descriptors matching WoT 2.4.2.2 bytecode."""

    def __init__(self, available=True, eligible=False, received=True, veh_sel=False, coins=0):
        self._available = available
        self._eligible = eligible
        self._received = received
        self._veh_sel = veh_sel
        self._coins = coins

    @property
    def isAvailable(self):
        return self._available

    @property
    def isEligibleToReward(self):
        return self._eligible

    @property
    def isRewardReceived(self):
        return self._received

    @property
    def isVehicleSelectionAvailable(self):
        return self._veh_sel

    def getSACoin(self):
        return self._coins


class _FakeHO(object):
    def __init__(self, enabled=True):
        self._enabled = enabled

    def isEnabled(self):
        return self._enabled


class _FakeCoinBox(object):
    def __init__(self, count=0):
        self._count = count

    def getInventoryCount(self):
        return self._count


class _FakeQuest(object):
    def __init__(self, need):
        self._need = need

    def needToGetReward(self):
        return self._need


class _FakePMCache(object):
    def __init__(self, quests):
        self._quests = quests

    def getAllQuests(self):
        return self._quests


class _FakeEventsCache(object):
    def __init__(self, pm_cache):
        self._pm_cache = pm_cache

    def getPersonalMissions(self):
        return self._pm_cache


class _FakeOffersProvider(object):
    def __init__(self, synced=True, offers=()):
        self._synced = synced
        self._offers = list(offers)
        self.last_only_visible = None

    def isSynced(self):
        return self._synced

    def getAvailableOffers(self, onlyVisible=True):
        self.last_only_visible = onlyVisible
        return list(self._offers)


class _FakePetCtrlForReminder(object):
    def __init__(self, enabled=True, unlocked=(3,), bonuses=(1, 2)):
        self._enabled = enabled
        self._unlocked = list(unlocked)
        self._bonuses = set(bonuses)

    @property
    def isEnabled(self):
        return self._enabled

    def getUnlockedPets(self):
        return self._unlocked

    def getAvailableBonuses(self):
        return self._bonuses


class TestReminders(unittest.TestCase):
    def test_all_six_probes_detect_manual_choice_rewards(self):
        offers = _FakeOffersProvider(synced=True, offers=[object(), object(), object()])
        rem_mod = _install_reminder_stubs(
            bp_ctrl=_FakeBP(count=3),
            sa_ctrl=_FakeSeniority(available=True, eligible=True, received=False, veh_sel=True, coins=8),
            events_cache=_FakeEventsCache(_FakePMCache({
                1: _FakeQuest(True),
                2: _FakeQuest(False),
                3: _FakeQuest(True),
            })),
            ho_ctrl=_FakeHO(enabled=True),
            ho_coin_box=_FakeCoinBox(count=5),
            offers_provider=offers,
            pet_ctrl=_FakePetCtrlForReminder(enabled=True, unlocked=(3,), bonuses=(1,)),
            pet_active_bonus=0,
            install_ho=True,
        )
        cfg = merge_and_validate_config({})
        items = rem_mod.probe_reminders(cfg, lang='cs')
        ids = [i.reminder_id for i in items]
        self.assertEqual(
            ids,
            [
                'battle_pass_choice',
                'seniority_awards_claim',
                'seniority_awards_veh',
                'seniority_awards_coins',
                'ho_gift_machine',
                'personal_missions',
                'depot_offers',
                'pet_bonus_unset',
            ],
        )
        self.assertIs(offers.last_only_visible, True)
        self.assertIn(u'3', items[0].text)
        self.assertIn(u'8', items[3].text)
        self.assertIn(u'5', items[4].text)
        self.assertIn(u'2', items[5].text)
        self.assertIn(u'3', items[6].text)
        self.assertIn(u'bonus', items[7].text)

    def test_depot_offers_and_pet_bonus_guards(self):
        # Unsynced offers provider and active pet bonus must produce no reminders.
        rem_mod = _install_reminder_stubs(
            offers_provider=_FakeOffersProvider(synced=False, offers=[object()]),
            pet_ctrl=_FakePetCtrlForReminder(enabled=True, unlocked=(3,), bonuses=(1,)),
            pet_active_bonus=5,
            install_ho=False,
        )
        self.assertEqual(rem_mod.probe_reminders(merge_and_validate_config({}), lang='cs'), [])

        # Empty visible offers, disabled pet system, or no unlocked pets/bonuses must stay silent.
        cases = [
            (_FakeOffersProvider(synced=True, offers=()), _FakePetCtrlForReminder(enabled=False)),
            (_FakeOffersProvider(synced=True, offers=()), _FakePetCtrlForReminder(enabled=True, unlocked=(), bonuses=(1,))),
            (_FakeOffersProvider(synced=True, offers=()), _FakePetCtrlForReminder(enabled=True, unlocked=(3,), bonuses=())),
        ]
        for off_p, p_ctrl in cases:
            rm = _install_reminder_stubs(
                offers_provider=off_p,
                pet_ctrl=p_ctrl,
                pet_active_bonus=0,
                install_ho=False,
            )
            self.assertEqual(rm.probe_reminders(merge_and_validate_config({}), lang='en'), [])

    def test_missing_holiday_ops_and_disabled_flags_and_zero_counts(self):
        rem_mod = _install_reminder_stubs(
            bp_ctrl=_FakeBP(count=0),
            sa_ctrl=_FakeSeniority(available=True, eligible=True, received=True, veh_sel=False, coins=0),
            events_cache=_FakeEventsCache(_FakePMCache({1: _FakeQuest(False)})),
            install_ho=False,
        )
        cfg = merge_and_validate_config({})
        self.assertEqual(rem_mod.probe_reminders(cfg, lang='en'), [])

        cfg_off = merge_and_validate_config({'notify_reminders': False})
        self.assertEqual(rem_mod.probe_reminders(cfg_off, lang='en'), [])

        rem_mod2 = _install_reminder_stubs(
            bp_ctrl=_FakeBP(count=2),
            sa_ctrl=_FakeSeniority(coins=1),
            events_cache=_FakeEventsCache(_FakePMCache({1: _FakeQuest(True)})),
            install_ho=False,
        )
        cfg_partial = merge_and_validate_config({
            'reminders': {'battle_pass_choice': False, 'personal_missions': False}
        })
        items = rem_mod2.probe_reminders(cfg_partial, lang='en')
        self.assertEqual([i.reminder_id for i in items], ['seniority_awards_coins'])

    def test_gift_machine_reminder_suppressed_when_collector_active(self):
        rem_mod = _install_reminder_stubs(
            bp_ctrl=_FakeBP(count=0),
            sa_ctrl=_FakeSeniority(available=False),
            events_cache=_FakeEventsCache(_FakePMCache({})),
            ho_ctrl=_FakeHO(enabled=True),
            ho_coin_box=_FakeCoinBox(count=4),
            install_ho=True,
        )
        cfg_off = merge_and_validate_config({'collectors': {'ho_gift_machine': 'off'}})
        self.assertEqual(
            [i.reminder_id for i in rem_mod.probe_reminders(cfg_off, lang='cs')],
            ['ho_gift_machine'],
        )
        for mode in ('auto', 'notify'):
            cfg_on = merge_and_validate_config({'collectors': {'ho_gift_machine': mode}})
            self.assertEqual(rem_mod.probe_reminders(cfg_on, lang='cs'), [])


class _FakeTemplates(object):
    @staticmethod
    def createEmpty(height=20):
        return {'type': 'Empty', 'height': height}

    @staticmethod
    def createLabel(text, tooltip=None, tooltipIcon=None):
        return {'type': 'Label', 'text': text, 'tooltip': tooltip}

    @staticmethod
    def createDropdown(text, varName, options, value, tooltip=None, tooltipIcon=None, button=None, width=None):
        return {
            'type': 'Dropdown',
            'text': text,
            'varName': varName,
            'options': options,
            'value': value,
            'tooltip': tooltip,
            'width': width,
        }

    @staticmethod
    def createCheckbox(text, varName, value, tooltip=None, tooltipIcon=None, button=None):
        return {
            'type': 'Checkbox',
            'text': text,
            'varName': varName,
            'value': value,
            'tooltip': tooltip,
            'button': button,
        }

    @staticmethod
    def createButton(width=None, height=None, text=None):
        return {'type': 'Button', 'width': width, 'height': height, 'text': text}


class _FakeMsaApi(object):
    def __init__(self):
        self.registered = None
        self.updated = []
        self.callback = None
        self.button_handler = None

    def setModTemplate(self, linkage, template, callback, buttonHandler):
        self.registered = (linkage, template)
        self.callback = callback
        self.button_handler = buttonHandler

    def updateModSettings(self, linkage, newSettings):
        self.updated.append((linkage, newSettings))
        # Simulate callback fired during sync to ensure _syncing guard prevents write loops.
        if self.callback is not None:
            self.callback(linkage, newSettings)


class TestOptionalModsSettingsUI(unittest.TestCase):
    def tearDown(self):
        sys.modules.pop('gui.modsSettingsApi', None)

    def test_roundtrip_conversion_preserves_extra_keys_and_timers(self):
        cfg = merge_and_validate_config({
            'language': 'cs',
            'initial_delay_sec': 4.0,
            'collectors': {'ho_friends': 'notify', 'grinch_progression': 'off'},
            'reminders': {'personal_missions': False},
            'future_extra': 'keep-me',
        })
        flat = config_to_msa_settings(cfg)
        self.assertEqual(flat['col__ho_friends'], 1)
        self.assertEqual(flat['col__grinch_progression'], 2)
        self.assertEqual(flat['col__clan_supply'], 0)
        self.assertEqual(flat['col__ho_gift_machine'], 2)
        self.assertFalse(flat['rem__personal_missions'])

        flat['col__ho_friends'] = 2
        flat['rem__personal_missions'] = True
        flat['startup_show_inactive'] = False
        updated = apply_msa_settings_to_config(cfg, flat)
        self.assertEqual(updated['language'], 'cs')
        self.assertEqual(updated['initial_delay_sec'], 4.0)
        self.assertEqual(updated['future_extra'], 'keep-me')
        self.assertEqual(updated['collectors']['ho_friends'], 'off')
        self.assertTrue(updated['reminders']['personal_missions'])
        self.assertFalse(updated['startup_show_inactive'])

    def test_silent_fallback_when_api_missing(self):
        sys.modules.pop('gui.modsSettingsApi', None)
        adapter = OptionalModsSettingsAdapter()
        ok = adapter.register(
            merge_and_validate_config({}),
            'cs',
            on_config_updated=lambda _cfg: None,
            on_scan_now=lambda: None,
        )
        self.assertFalse(ok)

    def test_register_sync_guard_apply_and_scan_button(self):
        _ensure_pkg('gui')
        msa_mod = types.ModuleType('gui.modsSettingsApi')
        fake_api = _FakeMsaApi()
        msa_mod.g_modsSettingsApi = fake_api
        msa_mod.templates = _FakeTemplates
        sys.modules['gui.modsSettingsApi'] = msa_mod

        applied = []
        scans = []
        cfg = merge_and_validate_config({})
        adapter = OptionalModsSettingsAdapter()
        ok = adapter.register(
            cfg,
            'cs',
            on_config_updated=applied.append,
            on_scan_now=lambda: scans.append(1),
            get_config=lambda: cfg,
        )
        self.assertTrue(ok)
        self.assertEqual(fake_api.registered[0], MOD_ID)
        tpl = fake_api.registered[1]
        self.assertEqual(tpl['modDisplayName'], u'nosmall — Auto Collector')
        # Verify balanced 2-column dropdown distribution, compact spacers, and WoT tooltip format.
        col1_dropdowns = [c.get('varName') for c in tpl['column1'] if c.get('type') == 'Dropdown']
        col2_dropdowns = [c.get('varName') for c in tpl['column2'] if c.get('type') == 'Dropdown']
        self.assertEqual(
            col1_dropdowns,
            [
                'col__clan_supply',
                'col__pet_synergy',
                'col__pet_event',
                'col__crew_post_progression',
                'col__advent_calendar',
                'col__grinch_progression',
            ],
        )
        self.assertEqual(
            col2_dropdowns,
            [
                'col__ho_resources',
                'col__ho_piggy_bank',
                'col__ho_sacks',
                'col__ho_friends',
                'col__ho_gift_machine',
            ],
        )
        col2_vars = set(c.get('varName') for c in tpl['column2'])
        self.assertIn('rem__depot_offers', col2_vars)
        self.assertIn('rem__pet_bonus_unset', col2_vars)
        self.assertTrue(any(c.get('type') == 'Empty' for c in tpl['column1']))
        self.assertTrue(any(c.get('type') == 'Empty' for c in tpl['column2']))
        self.assertTrue(any(c.get('tooltip', '').startswith(u'{HEADER}') for c in tpl['column1'] if c.get('tooltip')))
        self.assertTrue(any(c.get('tooltip', '').startswith(u'{HEADER}') for c in tpl['column2'] if c.get('tooltip')))
        sacks_cb = [c for c in tpl['column2'] if c.get('varName') == 'ho_sacks_only_level1'][0]
        self.assertEqual(sacks_cb['text'], u'Pytle: pouze základní (úroveň 1)')
        self.assertIn(u'1–5', sacks_cb['tooltip'])
        self.assertIn(u'Vše vybráno', tr('cs', 'manual.nothing_found'))
        self.assertIn(u'All caught up', tr('en', 'manual.nothing_found'))
        # _syncing guard prevented startup updateModSettings from triggering on_config_updated.
        self.assertEqual(applied, [])

        # Foreign linkage ignored.
        fake_api.callback('other.mod', {'enabled': False})
        self.assertEqual(applied, [])

        # Real user change propagates cleanly.
        fake_api.callback(MOD_ID, {'col__clan_supply': 1, 'notify_reminders': False})
        self.assertEqual(len(applied), 1)
        self.assertEqual(applied[0]['collectors']['clan_supply'], 'notify')
        self.assertFalse(applied[0]['notify_reminders'])

        # Button click triggers manual scan.
        fake_api.button_handler(MOD_ID, 'notify_on_startup', True)
        fake_api.button_handler('other.mod', 'notify_on_startup', True)
        self.assertEqual(scans, [1])

        adapter.unregister()
        fake_api.callback(MOD_ID, {'enabled': False})
        self.assertEqual(len(applied), 1)


if __name__ == '__main__':
    unittest.main()
