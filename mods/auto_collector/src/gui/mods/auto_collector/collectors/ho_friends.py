# -*- coding: utf-8 -*-
"""Holiday Ops Best Friends resource collector with guaranteed return to own hangar."""

from __future__ import unicode_literals

import time
import traceback

import BigWorld
from adisp import adisp_process
from helpers import dependency, time_utils

from ..core import CollectItem
from .base import BaseCollector


class HolidayOpsFriendsCollector(BaseCollector):
    """Visits best friends with ready resources, collects them, and ALWAYS returns home."""

    collector_id = 'ho_friends'
    label = u'Holiday Ops — přátelé'
    probe_timeout_sec = 12.0
    collect_timeout_sec = 60.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        super(HolidayOpsFriendsCollector, self).__init__(
            get_config=get_config,
            get_lang=get_lang,
            safety_check=safety_check,
            logger=logger,
            debug_logger=debug_logger,
        )
        self._last_refresh_ts = 0.0
        self._entered_by_us = False
        self._delay_cb_id = None
        self._aborted = False

    def _import_api(self):
        from holiday_ops.gui.game_control.friend_service_controller import (
            BestFriendsDataKeys,
        )
        from holiday_ops.skeletons.game_control import (
            IFriendServiceController,
            IHolidayOpsController,
        )

        return IHolidayOpsController, IFriendServiceController, BestFriendsDataKeys

    def is_available(self):
        try:
            ho_cls, friend_cls, _ = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            friend_ctrl = dependency.instance(friend_cls)
            return (
                ho_ctrl is not None
                and friend_ctrl is not None
                and bool(ho_ctrl.isEnabled())
                and bool(friend_ctrl.isServiceEnabled)
            )
        except ImportError:
            return False
        except Exception as exc:
            self._logger('HO friends is_available error: %s' % exc)
            return False

    def _eligible_friends(self, friend_ctrl, keys_cls):
        best = getattr(friend_ctrl, 'bestFriendList', None) or {}
        now_utc = int(time_utils.getServerUTCTime())
        eligible = []
        for data in best.values():
            if not isinstance(data, dict):
                continue
            if data.get(keys_cls.IS_REMOVED, False):
                continue
            spa_id = data.get(keys_cls.SPA_ID)
            if spa_id is None:
                continue
            cooldown = int(data.get(keys_cls.RESOURCES_COOLDOWN, 0) or 0)
            if cooldown <= now_utc:
                eligible.append(spa_id)
        return sorted(eligible)

    @adisp_process
    def probe(self, callback):
        try:
            ho_cls, friend_cls, keys_cls = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            friend_ctrl = dependency.instance(friend_cls)
        except Exception as exc:
            self._logger('HO friends probe import error: %s' % exc)
            callback(None)
            return

        if (
            ho_ctrl is None
            or friend_ctrl is None
            or not ho_ctrl.isEnabled()
            or not bool(friend_ctrl.isServiceEnabled)
            or bool(friend_ctrl.isInFriendHangar)
        ):
            callback(None)
            return

        now = time.time()
        if not bool(friend_ctrl.hasBeenUpdatedOnce) or (now - self._last_refresh_ts) >= 60.0:
            self._last_refresh_ts = now
            try:
                yield friend_ctrl.updateFriendList()
            except Exception as exc:
                self._logger('HO friends updateFriendList error: %s' % exc)

        eligible = self._eligible_friends(friend_ctrl, keys_cls)
        if not eligible:
            callback(None)
            return

        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=len(eligible),
                detail=u'',
            )
        )

    def _safe_leave_friend_hangar(self, friend_ctrl=None):
        """Guaranteed cleanup back to the player's own hangar and vehicle."""
        if friend_ctrl is None:
            try:
                _, friend_cls, _ = self._import_api()
                friend_ctrl = dependency.instance(friend_cls)
            except Exception:
                return
        try:
            if friend_ctrl is not None and bool(friend_ctrl.isInFriendHangar):
                self._debug('Returning from friend hangar to own hangar')
                friend_ctrl.leaveFriendHangar()
        except Exception:
            self._logger(
                'Failed to leave friend hangar cleanly:\n%s' % traceback.format_exc()
            )
        finally:
            self._entered_by_us = False

    def cleanup(self):
        self._aborted = True
        if self._delay_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._delay_cb_id)
            except Exception:
                pass
            self._delay_cb_id = None
        if self._entered_by_us:
            self._safe_leave_friend_hangar()

    def collect(self, callback):
        self._aborted = False
        try:
            ho_cls, friend_cls, keys_cls = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            friend_ctrl = dependency.instance(friend_cls)
        except Exception as exc:
            callback(self._error(exc))
            return

        if (
            ho_ctrl is None
            or friend_ctrl is None
            or not ho_ctrl.isEnabled()
            or not bool(friend_ctrl.isServiceEnabled)
        ):
            callback(self._skipped())
            return

        if bool(friend_ctrl.isInFriendHangar):
            self._debug('Already in a friend hangar; skipping automated friend run')
            callback(self._skipped())
            return

        if not self._safety_check():
            callback(self._skipped())
            return

        eligible = self._eligible_friends(friend_ctrl, keys_cls)
        if not eligible:
            callback(self._skipped())
            return

        cfg = self._get_config() or {}
        step_delay = float(cfg.get('friend_step_delay_sec', 1.5))
        collected = []
        errors = []
        queue = list(eligible)

        def finish_run():
            self._safe_leave_friend_hangar(friend_ctrl)
            if collected and not errors:
                callback(self._ok(self._tr('ok.ho_friends_all', count=len(collected))))
            elif collected and errors:
                callback(
                    self._ok(
                        self._tr(
                            'ok.ho_friends_partial',
                            ok=len(collected),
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
            self._delay_cb_id = BigWorld.callback(step_delay, visit_next)

        @adisp_process
        def visit_next():
            self._delay_cb_id = None
            if self._aborted or not queue:
                finish_run()
                return
            if not self._safety_check():
                self._debug('Stopping friend collection: garage no longer safe')
                finish_run()
                return

            spa_id = queue.pop(0)
            try:
                self._entered_by_us = True
                yield friend_ctrl.enterFriendHangar(spa_id)
                if self._aborted or not self._safety_check():
                    self._debug('Aborting friend visit after enter (%s)' % spa_id)
                elif not bool(friend_ctrl.isInFriendHangar):
                    err_txt = self._tr('err.friends_enter', spa_id=spa_id)
                    self._logger(u'HO friends error: %s' % err_txt)
                    errors.append(err_txt)
                elif friend_ctrl.getFriendCollectingCooldownTime() <= 0:
                    res = yield friend_ctrl.collectFriendResources()
                    if res is False:
                        err_txt = self._tr('err.friends_collect', spa_id=spa_id)
                        self._logger(u'HO friends error: %s' % err_txt)
                        errors.append(err_txt)
                    else:
                        collected.append(spa_id)
            except Exception as exc:
                err_txt = self._tr('err.friends_exc', spa_id=spa_id, err=exc)
                self._logger(u'HO friends error: %s' % err_txt)
                errors.append(err_txt)
            finally:
                # Always restore own hangar immediately after each friend visit.
                self._safe_leave_friend_hangar(friend_ctrl)

            schedule_next()

        visit_next()
