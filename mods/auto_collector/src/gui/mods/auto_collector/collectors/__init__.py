# -*- coding: utf-8 -*-
"""Registry of isolated reward collectors ordered permanent -> seasonal (v0.4.0)."""

from .advent import AdventCalendarCollector
from .clan_supply import ClanSupplyCollector
from .crew_post_prog import CrewPostProgressionCollector
from .grinch_progression import GrinchProgressionCollector
from .ho_friends import HolidayOpsFriendsCollector
from .ho_gift_machine import HolidayOpsGiftMachineCollector
from .ho_piggy_bank import HolidayOpsPiggyBankCollector
from .ho_resources import HolidayOpsResourcesCollector
from .ho_sacks import HolidayOpsSacksCollector
from .pet_event import PetEventCollector
from .pet_synergy import PetFirstClickSynergyCollector

COLLECTOR_CLASSES = (
    ClanSupplyCollector,
    PetFirstClickSynergyCollector,
    PetEventCollector,
    CrewPostProgressionCollector,
    HolidayOpsResourcesCollector,
    HolidayOpsPiggyBankCollector,
    HolidayOpsSacksCollector,
    HolidayOpsFriendsCollector,
    AdventCalendarCollector,
    GrinchProgressionCollector,
    HolidayOpsGiftMachineCollector,
)


def build_collectors(
    get_config=None,
    get_lang=None,
    safety_check=None,
    logger=None,
    debug_logger=None,
):
    """Instantiate all registered collectors in deterministic execution order."""
    return [
        cls(
            get_config=get_config,
            get_lang=get_lang,
            safety_check=safety_check,
            logger=logger,
            debug_logger=debug_logger,
        )
        for cls in COLLECTOR_CLASSES
    ]
