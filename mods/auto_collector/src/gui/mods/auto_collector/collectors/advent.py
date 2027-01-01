# -*- coding: utf-8 -*-
"""Advent Calendar collector — strictly FREE current/previous day doors only."""

from __future__ import unicode_literals

import BigWorld
from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector

DOOR_STEP_DELAY_SEC = 2.0
COOLDOWN_RETRY_DELAY_SEC = 3.0


class AdventCalendarCollector(BaseCollector):
    """Opens ONLY free READY_TO_OPEN doors in the active phase with empty currency."""

    collector_id = 'advent_calendar'
    label = u'Adventní kalendář'
    collect_timeout_sec = 25.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        super(AdventCalendarCollector, self).__init__(
            get_config=get_config,
            get_lang=get_lang,
            safety_check=safety_check,
            logger=logger,
            debug_logger=debug_logger,
        )
        self._delay_cb_id = None
        self._aborted = False

    def cleanup(self):
        self._aborted = True
        if self._delay_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._delay_cb_id)
            except Exception:
                pass
            self._delay_cb_id = None

    def _import_api(self):
        from advent_calendar.gui.feature.processor import AdventCalendarDoorsProcessor
        from advent_calendar.gui.impl.gen.view_models.views.lobby.door_view_model import (
            DoorState,
        )
        from advent_calendar.gui.impl.lobby.feature.advent_helper import getDoorState
        from advent_calendar.skeletons.game_controller import IAdventCalendarController

        return (
            IAdventCalendarController,
            AdventCalendarDoorsProcessor,
            DoorState,
            getDoorState,
        )

    def is_available(self):
        try:
            ctrl_cls, _, _, _ = self._import_api()
            ctrl = dependency.instance(ctrl_cls)
            return ctrl is not None and bool(ctrl.isAvailableAndActivePhase())
        except Exception:
            return False

    def _find_free_days(self):
        ctrl_cls, _, door_state, get_door_state = self._import_api()
        ctrl = dependency.instance(ctrl_cls)
        # Hard fail-closed guard: NEVER touch doors during post-active phase (paid!).
        if ctrl is None or not ctrl.isAvailableAndActivePhase():
            return []
        current_day = int(ctrl.getCurrentDayNumber())
        if current_day < 1:
            return []
        start_day = max(1, current_day - 1)
        eligible = []
        for day_id in range(start_day, current_day + 1):
            if ctrl.isDoorOpened(day_id):
                continue
            state = get_door_state(day_id, None, adventController=ctrl)
            if state == door_state.READY_TO_OPEN:
                eligible.append(day_id)
        return eligible

    def probe(self, callback):
        try:
            days = self._find_free_days()
        except Exception as exc:
            self._logger('Advent probe error: %s' % exc)
            days = []
        if not days:
            callback(None)
            return
        callback(CollectItem(self.collector_id, self.get_label(), count=len(days), detail=u''))

    def collect(self, callback):
        self._aborted = False
        try:
            ctrl_cls, proc_cls, door_state, get_door_state = self._import_api()
            ctrl = dependency.instance(ctrl_cls)
            days = self._find_free_days()
        except Exception as exc:
            callback(self._error(exc))
            return

        if not days:
            callback(self._skipped())
            return

        queue = list(days)
        retried_days = set()
        opened = []
        errors = []

        def finish_run():
            days_txt = u', '.join(unicode(d) for d in opened)
            if opened and not errors:
                ok_key = 'ok.advent_single' if len(opened) == 1 else 'ok.advent_multi'
                callback(self._ok(self._tr(ok_key, days=days_txt)))
            elif opened and errors:
                callback(
                    self._ok(
                        self._tr(
                            'ok.advent_partial',
                            days=days_txt,
                            err_text=self._fmt_err_count(len(errors)),
                        )
                    )
                )
            elif errors:
                callback(self._error(u'; '.join(errors)))
            else:
                callback(self._skipped())

        def schedule_next(delay_sec):
            if self._aborted or not queue:
                finish_run()
                return
            self._delay_cb_id = BigWorld.callback(float(delay_sec), open_next)

        @adisp_process
        def open_next():
            self._delay_cb_id = None
            if self._aborted or not queue:
                finish_run()
                return

            day_id = queue.pop(0)
            next_delay = DOOR_STEP_DELAY_SEC
            try:
                # Re-verify immediately before every request (fail-closed).
                if (
                    not ctrl.isAvailableAndActivePhase()
                    or ctrl.isDoorOpened(day_id)
                    or get_door_state(day_id, None, adventController=ctrl) != door_state.READY_TO_OPEN
                ):
                    next_delay = 0.0
                else:
                    # Currency MUST stay strictly empty string ('') so nothing is ever purchased.
                    result = yield proc_cls(int(day_id), str('')).request()
                    if result is not None and getattr(result, 'success', False):
                        opened.append(day_id)
                    else:
                        raw_msg = (
                            getattr(result, 'userMsg', u'')
                            if result is not None
                            else self._tr('err.empty_response')
                        )
                        msg_u = raw_msg if isinstance(raw_msg, unicode) else unicode(str(raw_msg), 'utf-8', 'replace')
                        if u'COOLDOWN' in msg_u.upper() and day_id not in retried_days:
                            # Wait once for the server's inter-door cooldown instead of requiring a restart.
                            retried_days.add(day_id)
                            queue.insert(0, day_id)
                            next_delay = COOLDOWN_RETRY_DELAY_SEC
                            self._debug('Advent door %d hit COOLDOWN; retrying once in %.1fs' % (day_id, next_delay))
                        else:
                            err_txt = self._tr('err.day_fmt', day=day_id, msg=msg_u or self._tr('err.unknown'))
                            self._logger('Advent door failed: %s' % err_txt)
                            errors.append(err_txt)
            except Exception as exc:
                err_txt = self._tr('err.day_fmt', day=day_id, msg=exc)
                self._logger('Advent door exception: %s' % err_txt)
                errors.append(err_txt)

            if queue:
                schedule_next(next_delay)
            else:
                finish_run()

        open_next()
