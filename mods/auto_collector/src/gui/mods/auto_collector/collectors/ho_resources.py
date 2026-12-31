# -*- coding: utf-8 -*-
"""Holiday Ops daily resource collecting (snowcat / sleigh)."""

from __future__ import unicode_literals

from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector


class HolidayOpsResourcesCollector(BaseCollector):
    """Collects free daily Holiday Ops resources when cooldown has reached zero."""

    collector_id = 'ho_resources'
    label = u'Holiday Ops — zdroje'

    def _import_api(self):
        from holiday_ops.helpers.ho_resource_collecting_helper import isCollectingAvailable
        from holiday_ops.processor import CollectingResourcesProcessor
        from holiday_ops.skeletons.game_control import (
            IFriendServiceController,
            IHolidayOpsController,
        )
        from skeletons.gui.shared import IItemsCache

        return (
            IHolidayOpsController,
            IFriendServiceController,
            IItemsCache,
            CollectingResourcesProcessor,
            isCollectingAvailable,
        )

    def is_available(self):
        try:
            ho_cls, _, _, _, _ = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            return ho_ctrl is not None and bool(ho_ctrl.isEnabled())
        except Exception:
            return False

    def _can_collect(self):
        ho_cls, friend_cls, items_cls, _, is_avail_fn = self._import_api()
        ho_ctrl = dependency.instance(ho_cls)
        friend_ctrl = dependency.instance(friend_cls)
        items_cache = dependency.instance(items_cls)
        if ho_ctrl is None or not ho_ctrl.isEnabled():
            return False
        if friend_ctrl is not None and bool(friend_ctrl.isInFriendHangar):
            return False
        return bool(
            is_avail_fn(
                itemsCache=items_cache,
                friendService=friend_ctrl,
                forceFriend=False,
            )
        )

    def probe(self, callback):
        try:
            can_collect = self._can_collect()
        except Exception as exc:
            self._logger('HO resources probe error: %s' % exc)
            can_collect = False
        if not can_collect:
            callback(None)
            return
        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=1,
                detail=u'',
            )
        )

    @adisp_process
    def collect(self, callback):
        try:
            _, _, _, proc_cls, _ = self._import_api()
            if not self._can_collect():
                callback(self._skipped())
                return
            result = yield proc_cls().request()
            if result is not None and getattr(result, 'success', False):
                callback(self._ok(self._tr('ok.ho_resources')))
            else:
                msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                callback(self._error(msg or self._tr('err.resources')))
        except Exception as exc:
            callback(self._error(exc))
