# -*- coding: utf-8 -*-
"""Holiday Ops Gift Machine token spinner (opt-in, default 'off', NEVER buys tokens)."""

from __future__ import unicode_literals

import BigWorld
from adisp import adisp_process
from helpers import dependency

from .. import MAX_DYNAMIC_COLLECT_TIMEOUT_SEC
from ..core import CollectItem
from .base import BaseCollector

COIN_STEP_DELAY_SEC = 1.5
COOLDOWN_RETRY_DELAY_SEC = 3.0
TIMEOUT_PER_COIN_SEC = 4.0
TIMEOUT_BASE_SEC = 10.0


class HolidayOpsGiftMachineCollector(BaseCollector):
    """Spins ONLY already-owned Holiday Ops Gift Machine tokens (ApplyHOCoinProcessor).

    Hard safety guarantees:
    - Defaults to 'off' in DEFAULT_COLLECTOR_MODES.
    - Never imports or calls any token purchase API.
    - Re-validates coin type, coin ID, inventory count, and machine busy state
      immediately before every single spin request.
    - Never checks GiftMachineController.machineState (WoT leaves it set after finalize).
    """

    collector_id = 'ho_gift_machine'
    label = u'Gift Machine'
    collect_timeout_sec = 35.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        super(HolidayOpsGiftMachineCollector, self).__init__(
            get_config=get_config,
            get_lang=get_lang,
            safety_check=safety_check,
            logger=logger,
            debug_logger=debug_logger,
        )
        self._delay_cb_id = None
        self._aborted = False

    def get_collect_timeout(self, item=None):
        """Scale timeout with owned token count so large batches finish safely."""
        count = 0
        if item is not None:
            try:
                count = max(0, int(getattr(item, 'count', 0) or 0))
            except (TypeError, ValueError):
                count = 0
        if count <= 0:
            return self.collect_timeout_sec
        scaled = float(count) * TIMEOUT_PER_COIN_SEC + TIMEOUT_BASE_SEC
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
        from holiday_ops.helpers.gift_machine_helper import (
            getCoinID,
            getCoinType,
            getHOCoins,
        )
        from holiday_ops.processor import ApplyHOCoinProcessor
        from holiday_ops.skeletons.game_control import (
            IFriendServiceController,
            IHolidayOpsController,
        )
        try:
            from holiday_ops.skeletons.game_control import IGiftMachineController
        except ImportError:
            IGiftMachineController = None

        return (
            IHolidayOpsController,
            IFriendServiceController,
            IGiftMachineController,
            ApplyHOCoinProcessor,
            getHOCoins,
            getCoinType,
            getCoinID,
        )

    def _resolve_deps(self, ho_cls, friend_cls, gm_cls):
        ho_ctrl = dependency.instance(ho_cls) if ho_cls is not None else None
        friend_ctrl = dependency.instance(friend_cls) if friend_cls is not None else None
        gm_ctrl = dependency.instance(gm_cls) if gm_cls is not None else None
        return ho_ctrl, friend_ctrl, gm_ctrl

    def _is_machine_safe(self, ho_ctrl, friend_ctrl, gm_ctrl):
        if ho_ctrl is None or not bool(ho_ctrl.isEnabled()):
            return False
        if friend_ctrl is not None and bool(friend_ctrl.isInFriendHangar):
            return False
        if gm_ctrl is not None and bool(gm_ctrl.isGiftMachineBusy):
            return False
        return True

    def _is_allowed_coin(self, box, coin_type, coin_id):
        """Fail-closed guard ensuring ONLY the configured owned Gift Machine token is used."""
        if box is None:
            return False
        if not coin_type or coin_id is None:
            return False
        if box.getType() != coin_type:
            return False
        if box.getID() != coin_id:
            return False
        return int(box.getInventoryCount() or 0) > 0

    def _get_fresh_coin_box(self, ho_ctrl, get_ho_coins_fn):
        currencies = getattr(ho_ctrl, 'currencies', None) if ho_ctrl is not None else None
        if currencies is not None:
            get_coins_fn = getattr(currencies, 'getCoins', None)
            if callable(get_coins_fn):
                box = get_coins_fn()
                if box is not None:
                    return box
        if callable(get_ho_coins_fn):
            return get_ho_coins_fn()
        return None

    def is_available(self):
        try:
            ho_cls, _, _, _, _, _, _ = self._import_api()
            ho_ctrl = dependency.instance(ho_cls)
            return ho_ctrl is not None and bool(ho_ctrl.isEnabled())
        except ImportError:
            return False
        except Exception as exc:
            self._logger('HO gift machine is_available error: %s' % exc)
            return False

    def _get_ready_coins(self):
        (
            ho_cls,
            friend_cls,
            gm_cls,
            _proc_cls,
            get_ho_coins_fn,
            get_coin_type_fn,
            get_coin_id_fn,
        ) = self._import_api()
        ho_ctrl, friend_ctrl, gm_ctrl = self._resolve_deps(ho_cls, friend_cls, gm_cls)
        if not self._is_machine_safe(ho_ctrl, friend_ctrl, gm_ctrl):
            return None, 0, None, None
        coin_type = get_coin_type_fn()
        coin_id = get_coin_id_fn()
        box = self._get_fresh_coin_box(ho_ctrl, get_ho_coins_fn)
        if not self._is_allowed_coin(box, coin_type, coin_id):
            return None, 0, coin_type, coin_id
        return box, int(box.getInventoryCount() or 0), coin_type, coin_id

    def probe(self, callback):
        try:
            _box, count, _coin_type, _coin_id = self._get_ready_coins()
        except Exception as exc:
            self._logger('HO gift machine probe error: %s' % exc)
            count = 0
        if count <= 0:
            callback(None)
            return
        callback(CollectItem(self.collector_id, self.get_label(), count=count))

    def collect(self, callback):
        self._aborted = False
        try:
            (
                ho_cls,
                friend_cls,
                gm_cls,
                proc_cls,
                get_ho_coins_fn,
                get_coin_type_fn,
                get_coin_id_fn,
            ) = self._import_api()
            ho_ctrl, friend_ctrl, gm_ctrl = self._resolve_deps(ho_cls, friend_cls, gm_cls)
            if not self._is_machine_safe(ho_ctrl, friend_ctrl, gm_ctrl):
                callback(self._skipped())
                return
            coin_type = get_coin_type_fn()
            coin_id = get_coin_id_fn()
            initial_box = self._get_fresh_coin_box(ho_ctrl, get_ho_coins_fn)
            if not self._is_allowed_coin(initial_box, coin_type, coin_id):
                callback(self._skipped())
                return
            initial_count = int(initial_box.getInventoryCount() or 0)
        except Exception as exc:
            callback(self._error(exc))
            return

        if initial_count <= 0:
            callback(self._skipped())
            return

        remaining = [initial_count]
        spun = [0]
        errors = []
        retried_cooldown = [False]

        def finish_run():
            count = spun[0]
            if count and not errors:
                callback(self._ok(self._tr('ok.ho_gift_machine_all', count=count)))
            elif count and errors:
                callback(
                    self._ok(
                        self._tr(
                            'ok.ho_gift_machine_partial',
                            ok=count,
                            err_text=self._fmt_err_count(len(errors)),
                        )
                    )
                )
            elif errors:
                callback(self._error(errors[0]))
            else:
                callback(self._skipped())

        def schedule_next(delay_sec):
            if self._aborted or remaining[0] <= 0:
                finish_run()
                return
            self._delay_cb_id = BigWorld.callback(float(delay_sec), spin_next)

        @adisp_process
        def spin_next():
            self._delay_cb_id = None
            if self._aborted or remaining[0] <= 0:
                finish_run()
                return
            if not self._safety_check():
                self._debug('Stopping Gift Machine: garage no longer safe')
                finish_run()
                return

            try:
                cur_ho, cur_friend, cur_gm = self._resolve_deps(ho_cls, friend_cls, gm_cls)
                if not self._is_machine_safe(cur_ho, cur_friend, cur_gm):
                    self._debug('Stopping Gift Machine: machine busy or disabled')
                    finish_run()
                    return
                fresh_box = self._get_fresh_coin_box(cur_ho, get_ho_coins_fn)
                if not self._is_allowed_coin(fresh_box, coin_type, coin_id):
                    self._debug('Stopping Gift Machine: no valid owned token remaining')
                    finish_run()
                    return

                result = yield proc_cls(fresh_box, 1).request()
                if result is not None and getattr(result, 'success', False):
                    spun[0] += 1
                    remaining[0] -= 1
                    retried_cooldown[0] = False
                    if self._aborted or remaining[0] <= 0:
                        finish_run()
                        return
                    schedule_next(COIN_STEP_DELAY_SEC)
                    return

                raw_msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                msg_u = (
                    raw_msg
                    if isinstance(raw_msg, unicode)
                    else unicode(str(raw_msg), 'utf-8', 'replace')
                )
                if u'COOLDOWN' in msg_u.upper() and not retried_cooldown[0]:
                    retried_cooldown[0] = True
                    self._debug('Gift Machine hit COOLDOWN; retrying once in %.1fs' % COOLDOWN_RETRY_DELAY_SEC)
                    schedule_next(COOLDOWN_RETRY_DELAY_SEC)
                    return

                err_detail = self._tr('err.coin_apply', msg=msg_u or self._tr('err.unknown'))
                self._logger('Gift Machine spin failed: %s' % err_detail)
                errors.append(msg_u or self._tr('err.unknown'))
                # Fail-fast on hard server error instead of hammering remaining tokens.
                finish_run()
                return
            except Exception as exc:
                self._logger('Gift Machine spin exception: %s' % exc)
                errors.append(unicode(exc))
                finish_run()
                return

        spin_next()
