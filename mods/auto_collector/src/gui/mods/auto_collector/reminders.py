# -*- coding: utf-8 -*-
"""Read-only reminders for rewards requiring manual player choice.

Strictly read-only: NEVER imports or calls any Processor, doCmd, or web request.
"""

from __future__ import unicode_literals

from helpers import dependency

from .core import ReminderItem, is_reminder_enabled
from .i18n import tr


def _probe_battle_pass_choice(lang, debug_logger):
    from skeletons.gui.game_control import IBattlePassController

    ctrl = dependency.instance(IBattlePassController)
    if ctrl is None or not ctrl.isEnabled() or not ctrl.isOfferEnabled():
        return []
    count = int(ctrl.getNotChosenRewardCount() or 0)
    if count <= 0:
        return []
    debug_logger('Reminder [battle_pass_choice]: %d unclaimed' % count)
    return [
        ReminderItem(
            'battle_pass_choice',
            tr(lang, 'reminder.battle_pass_choice', count=count),
            dedupe_key=u'bp:%d' % count,
        )
    ]


def _probe_seniority_awards(lang, debug_logger):
    from skeletons.gui.game_control import ISeniorityAwardsController

    ctrl = dependency.instance(ISeniorityAwardsController)
    # Verified in WoT 2.4.2.2: isAvailable, isEligibleToReward, isRewardReceived,
    # and isVehicleSelectionAvailable are @property; getSACoin() is a method.
    if ctrl is None or not bool(ctrl.isAvailable):
        return []
    items = []
    if bool(ctrl.isEligibleToReward) and not bool(ctrl.isRewardReceived):
        items.append(
            ReminderItem(
                'seniority_awards_claim',
                tr(lang, 'reminder.seniority_unclaimed'),
                dedupe_key=u'sa:claim',
            )
        )
    if bool(ctrl.isVehicleSelectionAvailable):
        items.append(
            ReminderItem(
                'seniority_awards_veh',
                tr(lang, 'reminder.seniority_vehicles'),
                dedupe_key=u'sa:veh',
            )
        )
    coins = int(ctrl.getSACoin() or 0)
    if coins > 0:
        items.append(
            ReminderItem(
                'seniority_awards_coins',
                tr(lang, 'reminder.seniority_coins', count=coins),
                dedupe_key=u'sa:coins:%d' % coins,
            )
        )
    if items:
        debug_logger('Reminder [seniority_awards]: %d item(s)' % len(items))
    return items


def _probe_ho_gift_machine(lang, debug_logger):
    try:
        from holiday_ops.helpers.gift_machine_helper import getHOCoins
        from holiday_ops.skeletons.game_control import IHolidayOpsController
    except ImportError:
        return []

    ho_ctrl = dependency.instance(IHolidayOpsController)
    if ho_ctrl is None or not ho_ctrl.isEnabled():
        return []
    coin_box = getHOCoins()
    if coin_box is None:
        return []
    count = int(coin_box.getInventoryCount() or 0)
    if count <= 0:
        return []
    debug_logger('Reminder [ho_gift_machine]: %d token(s)' % count)
    return [
        ReminderItem(
            'ho_gift_machine',
            tr(lang, 'reminder.ho_gift_machine', count=count),
            dedupe_key=u'ho_gm:%d' % count,
        )
    ]


def _probe_personal_missions(lang, debug_logger):
    from skeletons.gui.server_events import IEventsCache

    events_cache = dependency.instance(IEventsCache)
    if events_cache is None:
        return []
    pm_cache = events_cache.getPersonalMissions()
    if pm_cache is None:
        return []
    all_quests = pm_cache.getAllQuests() or {}
    count = 0
    for quest in all_quests.values():
        need_fn = getattr(quest, 'needToGetReward', None)
        if callable(need_fn) and bool(need_fn()):
            count += 1
    if count <= 0:
        return []
    debug_logger('Reminder [personal_missions]: %d mission(s)' % count)
    return [
        ReminderItem(
            'personal_missions',
            tr(lang, 'reminder.personal_missions', count=count),
            dedupe_key=u'pm:%d' % count,
        )
    ]


def _probe_depot_offers(lang, debug_logger):
    from skeletons.gui.offers import IOffersDataProvider

    provider = dependency.instance(IOffersDataProvider)
    if provider is None:
        return []
    is_synced = getattr(provider, 'isSynced', None)
    if callable(is_synced) and not is_synced():
        return []
    offers = provider.getAvailableOffers(onlyVisible=True) or []
    count = len(offers)
    if count <= 0:
        return []
    debug_logger('Reminder [depot_offers]: %d offer(s)' % count)
    return [
        ReminderItem(
            'depot_offers',
            tr(lang, 'reminder.depot_offers', count=count),
            dedupe_key=u'offers:%d' % count,
        )
    ]


def _probe_pet_bonus_unset(lang, debug_logger):
    from gui.pet_system.bonus_helper import BonusItem
    from skeletons.gui.pet_system import IPetSystemController

    pet_ctrl = dependency.instance(IPetSystemController)
    if pet_ctrl is None or not bool(pet_ctrl.isEnabled):
        return []
    unlocked = pet_ctrl.getUnlockedPets() or ()
    if not unlocked:
        return []
    available = pet_ctrl.getAvailableBonuses() or ()
    if not available:
        return []
    active_bonus = int(BonusItem.getActiveBonus() or 0)
    if active_bonus > 0:
        return []
    debug_logger('Reminder [pet_bonus_unset]: no active pet bonus selected')
    return [
        ReminderItem(
            'pet_bonus_unset',
            tr(lang, 'reminder.pet_bonus_unset'),
            dedupe_key=u'pet_bonus:unset',
        )
    ]


_PROBES = (
    ('battle_pass_choice', _probe_battle_pass_choice),
    ('seniority_awards', _probe_seniority_awards),
    ('ho_gift_machine', _probe_ho_gift_machine),
    ('personal_missions', _probe_personal_missions),
    ('depot_offers', _probe_depot_offers),
    ('pet_bonus_unset', _probe_pet_bonus_unset),
)


def probe_reminders(config, lang='en', logger=None, debug_logger=None):
    """Run all enabled read-only reminder probes and return list of ReminderItem."""
    log_dbg = debug_logger or (lambda msg: None)
    if not isinstance(config, dict) or not config.get('enabled', False):
        return []
    if not config.get('notify_reminders', True):
        return []

    found = []
    for reminder_id, probe_fn in _PROBES:
        if not is_reminder_enabled(config, reminder_id):
            continue
        try:
            items = probe_fn(lang, log_dbg)
            if items:
                found.extend(items)
        except Exception as exc:
            log_dbg('Reminder probe [%s] failed: %s' % (reminder_id, exc))
    return found
