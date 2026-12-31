# -*- coding: utf-8 -*-
"""Clan Supply (Mise turnusu / Tour of Duty) reward claimer."""

from __future__ import unicode_literals

import BigWorld
from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector

QUESTS_INFO_WAIT_TIMEOUT_SEC = 6.0


class ClanSupplyCollector(BaseCollector):
    """Claims completed Clan Supply Tour of Duty rewards (NEVER buys stages)."""

    collector_id = 'clan_supply'
    label = u'Klan — Mise turnusu'
    probe_timeout_sec = 10.0

    def _import_api(self):
        from gui.clans.clan_cache import g_clanCache
        from gui.clans.data_wrapper.clan_supply import DataNames, QuestStatus
        from gui.wgcg.clan_supply.contexts import ClaimRewardsCtx
        from skeletons.gui.web import IWebController

        return g_clanCache, DataNames, QuestStatus, ClaimRewardsCtx, IWebController

    def is_available(self):
        try:
            clan_cache, _, _, _, _ = self._import_api()
            return bool(clan_cache.isInClan and getattr(clan_cache, 'clanSupplyProvider', None) is not None)
        except Exception:
            return False

    def _count_claimable(self, quests_info, quest_status_cls):
        if quests_info is None or not getattr(quests_info, 'enabled', False):
            return 0
        quests = getattr(quests_info, 'quests', None) or []
        available = sum(
            1 for q in quests
            if getattr(q, 'status', None) == quest_status_cls.REWARD_AVAILABLE
        )
        prev_rewards = getattr(quests_info, 'previous_rewards', None)
        has_prev_rewards = False
        if isinstance(prev_rewards, dict):
            # Match QuestsPage.__isPreviousRewardsEmpty: ignore dicts where all values are 0/None.
            has_prev_rewards = any(prev_rewards.values())
        elif prev_rewards:
            has_prev_rewards = True
        if available == 0 and has_prev_rewards:
            return 1
        return available

    def probe(self, callback):
        try:
            clan_cache, data_names, quest_status_cls, _, _ = self._import_api()
        except Exception as exc:
            self._logger('ClanSupply import error: %s' % exc)
            callback(None)
            return

        if not clan_cache.isInClan:
            callback(None)
            return

        provider = clan_cache.clanSupplyProvider
        try:
            info = provider.getQuestsInfo()
        except Exception as exc:
            self._logger('ClanSupply getQuestsInfo error: %s' % exc)
            callback(None)
            return

        if not getattr(info, 'isWaitingResponse', False):
            count = self._count_claimable(getattr(info, 'data', None), quest_status_cls)
            if count > 0:
                callback(
                    CollectItem(
                        self.collector_id,
                        self.get_label(),
                        count=count,
                        detail=u'',
                    )
                )
            else:
                callback(None)
            return

        done = [False]
        timer_id = [None]

        def cleanup():
            if timer_id[0] is not None:
                try:
                    BigWorld.cancelCallback(timer_id[0])
                except Exception:
                    pass
                timer_id[0] = None
            try:
                provider.onDataReceived -= on_received
                provider.onDataFailed -= on_failed
            except Exception:
                pass

        def finish(item):
            if done[0]:
                return
            done[0] = True
            cleanup()
            callback(item)

        def on_received(data_name, data):
            if data_name not in (data_names.QUESTS_INFO, data_names.QUESTS_INFO_POST):
                return
            count = self._count_claimable(data, quest_status_cls)
            if count > 0:
                finish(
                    CollectItem(
                        self.collector_id,
                        self.get_label(),
                        count=count,
                        detail=u'',
                    )
                )
            else:
                finish(None)

        def on_failed(data_name):
            if data_name in (data_names.QUESTS_INFO, data_names.QUESTS_INFO_POST):
                finish(None)

        provider.onDataReceived += on_received
        provider.onDataFailed += on_failed
        timer_id[0] = BigWorld.callback(QUESTS_INFO_WAIT_TIMEOUT_SEC, lambda: finish(None))

    @adisp_process
    def collect(self, callback):
        try:
            clan_cache, _, quest_status_cls, claim_ctx_cls, web_cls = self._import_api()
            if not clan_cache.isInClan:
                callback(self._skipped())
                return

            info = clan_cache.clanSupplyProvider.getQuestsInfo()
            count = self._count_claimable(getattr(info, 'data', None), quest_status_cls)
            if count <= 0:
                callback(self._skipped())
                return

            web_ctrl = dependency.instance(web_cls)
            if web_ctrl is None:
                callback(self._error(self._tr('err.web_unavailable')))
                return

            response = yield web_ctrl.sendRequest(ctx=claim_ctx_cls())
            if response is not None and response.isSuccess():
                callback(self._ok(self._tr('ok.clan_supply', count=count)))
            else:
                code = response.getCode() if response is not None else 'None'
                callback(self._error(self._tr('err.clan_server', code=code)))
        except Exception as exc:
            callback(self._error(exc))
