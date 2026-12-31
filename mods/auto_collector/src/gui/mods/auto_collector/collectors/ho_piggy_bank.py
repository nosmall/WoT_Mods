# -*- coding: utf-8 -*-
"""Holiday Ops Piggy Bank (Měšec) free reward collector."""

from __future__ import unicode_literals

from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector


class HolidayOpsPiggyBankCollector(BaseCollector):
    """Claims completed Holiday Ops Piggy Bank rewards."""

    collector_id = 'ho_piggy_bank'
    label = u'Holiday Ops — Měšec'

    def _import_api(self):
        from holiday_ops.helpers.ho_piggy_bank_helper import getPiggyBankStatus
        from holiday_ops.processor import PiggyBankRewardsProcessor
        from holiday_ops.skeletons.game_control import IHolidayOpsController
        from skeletons.gui.server_events import IEventsCache
        from skeletons.gui.shared import IItemsCache

        return (
            IHolidayOpsController,
            IItemsCache,
            IEventsCache,
            PiggyBankRewardsProcessor,
            getPiggyBankStatus,
        )

    def is_available(self):
        try:
            ho_cls, _, _, _, _ = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            return ho_ctrl is not None and bool(ho_ctrl.isEnabled())
        except Exception:
            return False

    def _get_available_count(self):
        ho_cls, items_cls, events_cls, _, status_fn = self._import_api()
        ho_ctrl = dependency.instance(ho_cls)
        if ho_ctrl is None or not ho_ctrl.isEnabled():
            return 0
        items_cache = dependency.instance(items_cls)
        events_cache = dependency.instance(events_cls)
        status = status_fn(hoCtrl=ho_ctrl, itemsCache=items_cache, eventsCache=events_cache)
        if not status or len(status) < 3:
            return 0
        _tokens, completed, received = status[0], status[1], status[2]
        if completed is None or received is None:
            return 0
        return max(0, int(completed) - int(received))

    def probe(self, callback):
        try:
            available = self._get_available_count()
        except Exception as exc:
            self._logger('HO piggy bank probe error: %s' % exc)
            available = 0
        if available <= 0:
            callback(None)
            return
        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=available,
                detail=u'',
            )
        )

    @adisp_process
    def collect(self, callback):
        try:
            _, _, _, proc_cls, _ = self._import_api()
            available = self._get_available_count()
            if available <= 0:
                callback(self._skipped())
                return
            result = yield proc_cls().request()
            if result is not None and getattr(result, 'success', False):
                callback(self._ok(self._tr('ok.ho_piggy_bank', count=available)))
            else:
                msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                callback(self._error(msg or self._tr('err.piggy')))
        except Exception as exc:
            callback(self._error(exc))
