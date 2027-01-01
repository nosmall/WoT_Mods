# -*- coding: utf-8 -*-
"""Holiday Ops FREE owned sacks (hoSack) opener — NEVER buys sacks or opens large boxes."""

from __future__ import unicode_literals

import BigWorld
from adisp import adisp_process
from helpers import dependency

from .. import MAX_DYNAMIC_COLLECT_TIMEOUT_SEC
from ..core import CollectItem
from .base import BaseCollector

SACK_STEP_DELAY_SEC = 1.5
TIMEOUT_PER_SACK_SEC = 4.0
TIMEOUT_BASE_SEC = 10.0


class HolidayOpsSacksCollector(BaseCollector):
    """Opens strictly already-owned Holiday Ops sacks (SackLootBox.TYPE == 'hoSack').

    Hard safety guarantees:
    - Never purchases sacks or spends any currency.
    - Never opens Large Magic Boxes or any other lootbox type/category.
    """

    collector_id = 'ho_sacks'
    label = u'Holiday Ops — free sacks'
    collect_timeout_sec = 35.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        super(HolidayOpsSacksCollector, self).__init__(
            get_config=get_config,
            get_lang=get_lang,
            safety_check=safety_check,
            logger=logger,
            debug_logger=debug_logger,
        )
        self._delay_cb_id = None
        self._aborted = False

    def get_collect_timeout(self, item=None):
        count = 0
        if item is not None:
            try:
                count = max(0, int(getattr(item, 'count', 0) or 0))
            except (TypeError, ValueError):
                count = 0
        if count <= 0:
            return self.collect_timeout_sec
        scaled = float(count) * TIMEOUT_PER_SACK_SEC + TIMEOUT_BASE_SEC
        return max(self.collect_timeout_sec, min(MAX_DYNAMIC_COLLECT_TIMEOUT_SEC, scaled))

    def cleanup(self):
        self._aborted = True
        if self._delay_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._delay_cb_id)
            except Exception:
                pass
            self._delay_cb_id = None

    def _import_api(self):
        from holiday_ops.processor import HOLootBoxOpenProcessor
        from holiday_ops.skeletons.game_control import IHolidayOpsController
        from holiday_ops_common.ho_constants import SackLootBox

        return IHolidayOpsController, HOLootBoxOpenProcessor, SackLootBox

    def is_available(self):
        try:
            ho_cls, _, _ = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            return (
                ho_ctrl is not None
                and bool(ho_ctrl.isEnabled())
                and getattr(ho_ctrl, 'sacksHelper', None) is not None
            )
        except ImportError:
            return False
        except Exception as exc:
            self._logger('HO sacks is_available error: %s' % exc)
            return False

    def _is_allowed_sack(self, box, sack_const, only_level1):
        """Quadruple fail-closed filter ensuring ONLY owned hoSack items can be opened."""
        if box is None:
            return False
        if box.getType() != sack_const.TYPE:
            return False
        category = box.getCategory()
        if category not in sack_const.ALL:
            return False
        if only_level1 and category != sack_const.LEVEL_1:
            return False
        return int(box.getInventoryCount() or 0) > 0

    def _find_free_sacks(self):
        ho_cls, _, sack_const = self._import_api()
        ho_ctrl = dependency.instance(ho_cls)
        if ho_ctrl is None or not bool(ho_ctrl.isEnabled()):
            return []
        helper = getattr(ho_ctrl, 'sacksHelper', None)
        if helper is None:
            return []
        only_level1 = bool((self._get_config() or {}).get('ho_sacks_only_level1', False))
        boxes = helper.getAllBoxes() or []
        eligible = []
        for box in boxes:
            if self._is_allowed_sack(box, sack_const, only_level1):
                eligible.append((box, int(box.getInventoryCount() or 0)))
        return eligible

    def probe(self, callback):
        try:
            sacks = self._find_free_sacks()
        except Exception as exc:
            self._logger('HO sacks probe error: %s' % exc)
            sacks = []
        total = sum(count for _box, count in sacks)
        if total <= 0:
            callback(None)
            return
        callback(CollectItem(self.collector_id, self.get_label(), count=total))

    def collect(self, callback):
        self._aborted = False
        try:
            _, proc_cls, sack_const = self._import_api()
            sacks = self._find_free_sacks()
        except Exception as exc:
            callback(self._error(exc))
            return

        if not sacks:
            callback(self._skipped())
            return

        only_level1 = bool((self._get_config() or {}).get('ho_sacks_only_level1', False))
        queue = []
        for box, count in sacks:
            for _ in range(count):
                queue.append(box)

        opened_count = [0]
        errors = []

        def finish_run():
            count = opened_count[0]
            if count and not errors:
                callback(self._ok(self._tr('ok.ho_sacks_all', count=count)))
            elif count and errors:
                callback(
                    self._ok(
                        self._tr(
                            'ok.ho_sacks_partial',
                            ok=count,
                            err_text=self._fmt_err_count(len(errors)),
                        )
                    )
                )
            elif errors:
                callback(self._error(u'; '.join(errors)))
            else:
                callback(self._skipped())

        def schedule_next():
            if self._aborted or not queue:
                finish_run()
                return
            self._delay_cb_id = BigWorld.callback(SACK_STEP_DELAY_SEC, open_next)

        @adisp_process
        def open_next():
            self._delay_cb_id = None
            if self._aborted or not queue:
                finish_run()
                return
            box = queue.pop(0)
            try:
                # Re-verify strict hoSack guard immediately before every single open call.
                if not self._is_allowed_sack(box, sack_const, only_level1):
                    self._debug('Skipping box that no longer passes hoSack guard')
                else:
                    result = yield proc_cls(box, 1).request()
                    if result is not None and getattr(result, 'success', False):
                        opened_count[0] += 1
                    else:
                        msg = (
                            getattr(result, 'userMsg', u'')
                            if result is not None
                            else self._tr('err.empty_response')
                        )
                        err_txt = self._tr('err.sack_open', msg=msg or self._tr('err.unknown'))
                        self._logger('HO sack open failed: %s' % err_txt)
                        errors.append(err_txt)
            except Exception as exc:
                err_txt = self._tr('err.sack_open', msg=exc)
                self._logger('HO sack open exception: %s' % err_txt)
                errors.append(err_txt)

            if self._aborted or not queue:
                finish_run()
            else:
                schedule_next()

        open_next()
