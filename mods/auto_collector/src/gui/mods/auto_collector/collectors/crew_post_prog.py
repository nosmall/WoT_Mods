# -*- coding: utf-8 -*-
"""Crew post-progression collector — claims free universal training manual."""

from __future__ import unicode_literals

from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector


class CrewPostProgressionCollector(BaseCollector):
    """Claims a free manual when excess crew post-progression XP reaches threshold."""

    collector_id = 'crew_post_progression'
    label = u'Post-progrese posádky'

    def _import_api(self):
        from gui.impl.auxiliary.crew_books_helper import crewBooksViewedCache
        from gui.shared.gui_items.processors.common import ClaimRewardForPostProgression
        from skeletons.gui.shared import IItemsCache

        return IItemsCache, ClaimRewardForPostProgression, crewBooksViewedCache

    def is_available(self):
        try:
            items_cls, _, cache_fn = self._import_api()
            items_cache = dependency.instance(items_cls)
            threshold = int(cache_fn().xppToConvert() or 0)
            return items_cache is not None and threshold > 0
        except Exception:
            return False

    def _get_status(self):
        items_cls, _, cache_fn = self._import_api()
        items_cache = dependency.instance(items_cls)
        threshold = int(cache_fn().xppToConvert() or 0)
        if items_cache is None or threshold <= 0:
            return 0, 0
        xp = int(items_cache.items.stats.postProgressionXP or 0)
        books = xp // threshold
        return books, threshold

    def probe(self, callback):
        try:
            books, _threshold = self._get_status()
        except Exception as exc:
            self._logger('Crew post-progression probe error: %s' % exc)
            books = 0
        if books <= 0:
            callback(None)
            return
        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=books,
                detail=u'',
            )
        )

    @adisp_process
    def collect(self, callback):
        try:
            _, proc_cls, _ = self._import_api()
            books, threshold = self._get_status()
            if books <= 0 or threshold <= 0:
                callback(self._skipped())
                return

            # Mirrors CrewPostProgressionView.__onClaim: claim 1 manual per request.
            result = yield proc_cls(threshold).request()
            if result is not None and getattr(result, 'success', False):
                remaining = max(0, books - 1)
                if remaining > 0:
                    callback(self._ok(self._tr('ok.crew_more', remaining=remaining)))
                else:
                    callback(self._ok(self._tr('ok.crew_one')))
            else:
                msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                callback(self._error(msg or self._tr('err.crew')))
        except Exception as exc:
            callback(self._error(exc))
