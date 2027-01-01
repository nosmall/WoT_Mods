# -*- coding: utf-8 -*-
"""Runtime lifecycle orchestrator for Auto Collector (WoT 2.4.2.2)."""

import time
import traceback

import BigWorld
from helpers import dependency
from PlayerEvents import g_playerEvents
from skeletons.gui.game_control import IPlatoonController
from skeletons.gui.shared.utils import IHangarSpace

from . import (
    COIN_UPDATE_DEBOUNCE_SEC,
    LEGACY_CONFIG_PATH,
    MOD_VERSION,
    NORMAL_TASK_TIMEOUT_SEC,
    SETTINGS_RESCAN_DELAY_SEC,
    safe_log,
)
from .collectors import build_collectors
from .config_io import load_config, resolve_config_path, write_config
from .core import (
    CollectResult,
    SessionGuard,
    build_reminders_text,
    build_startup_status_text,
    build_summary_text,
    detect_newly_activated_collectors,
    get_collector_mode,
    plan_scan_actions,
)
from .i18n import resolve_language, tr
from .notifications import NotificationManager
from .reminders import probe_reminders
from .runner import SequentialRunner
from .settings_ui import OptionalModsSettingsAdapter


def _log(message):
    safe_log(message)


class AutoCollectorController(object):
    """Coordinates garage scans, sequential auto-collect, and interactive notifications."""

    def __init__(self, config_path=None):
        if config_path is None:
            self._config_path = resolve_config_path()
            self._config = load_config(
                self._config_path,
                logger=_log,
                legacy_path=LEGACY_CONFIG_PATH,
            )
        else:
            self._config_path = config_path
            self._config = load_config(self._config_path, logger=_log, legacy_path=None)
        self._lang = resolve_language(self._config.get('language', 'auto'))
        self._guard = SessionGuard()
        self._collectors = build_collectors(
            get_config=lambda: self._config,
            get_lang=lambda: self._lang,
            safety_check=self._is_safe_for_friend_switch,
            logger=_log,
            debug_logger=self._debug,
        )
        self._collectors_by_id = dict((c.collector_id, c) for c in self._collectors)
        self._runner = SequentialRunner(
            schedule_fn=BigWorld.callback,
            cancel_fn=BigWorld.cancelCallback,
            logger=_log,
            debug_logger=self._debug,
        )
        self._notifications = NotificationManager(
            on_action_fn=self._on_notification_action,
            get_lang=lambda: self._lang,
            logger=_log,
            debug_logger=self._debug,
        )
        self._settings_ui = OptionalModsSettingsAdapter(
            logger=_log,
            debug_logger=self._debug,
        )
        self._hangar_space = None
        self._platoon_ctrl = None
        self._ho_currencies = None
        self._last_known_coins_count = None
        self._scan_cb_id = None
        self._coin_rescan_cb_id = None
        self._rescan_after_busy = False
        self._pending_notify_items = []
        self._startup_notified = False
        self._manual_scan_pending = False
        self._hooks_attached = False
        self._started = False
        self._scan_generation = 0

    def _debug(self, message):
        if self._config.get('debug_log'):
            _log('[DEBUG] %s' % message)

    def _attach_runtime_hooks(self):
        if self._hooks_attached:
            return
        self._hangar_space = dependency.instance(IHangarSpace)
        self._platoon_ctrl = dependency.instance(IPlatoonController)
        self._notifications.install()
        self._hangar_space.onSpaceCreate += self._on_hangar_space_create
        g_playerEvents.onAvatarBecomeNonPlayer += self._on_avatar_become_non_player
        g_playerEvents.onAccountBecomeNonPlayer += self._on_account_become_non_player
        g_playerEvents.onDisconnected += self._on_disconnected
        self._hooks_attached = True
        self._ensure_ho_coin_listener()

    def start(self):
        if self._started:
            return
        self._lang = resolve_language(self._config.get('language', 'auto'))
        self._settings_ui.register(
            self._config,
            self._lang,
            on_config_updated=self._on_settings_updated,
            on_scan_now=self._on_manual_scan_requested,
            get_config=lambda: self._config,
        )
        self._started = True

        if not self._config.get('enabled'):
            _log('Disabled in config (v%s)' % MOD_VERSION)
            return

        self._attach_runtime_hooks()

        active_modes = ', '.join(
            '%s=%s' % (c.collector_id, get_collector_mode(self._config, c.collector_id))
            for c in self._collectors
        )
        _log('Initialized v%s (lang=%s, %s)' % (MOD_VERSION, self._lang, active_modes))

    def stop(self):
        if not self._started:
            return
        self._settings_ui.unregister()
        self._cancel_scan()
        self._cancel_coin_rescan()
        self._rescan_after_busy = False
        self._detach_ho_coin_listener()
        self._runner.cancel_all()
        self._cleanup_collectors()
        if self._hooks_attached:
            self._notifications.remove_interactive()
            self._notifications.uninstall()
            try:
                if self._hangar_space is not None:
                    self._hangar_space.onSpaceCreate -= self._on_hangar_space_create
                g_playerEvents.onAvatarBecomeNonPlayer -= self._on_avatar_become_non_player
                g_playerEvents.onAccountBecomeNonPlayer -= self._on_account_become_non_player
                g_playerEvents.onDisconnected -= self._on_disconnected
            except Exception:
                _log('Error during cleanup:\n%s' % traceback.format_exc())
            self._hooks_attached = False
        self._hangar_space = None
        self._platoon_ctrl = None
        self._last_known_coins_count = None
        self._pending_notify_items = []
        self._startup_notified = False
        self._manual_scan_pending = False
        self._guard.reset()
        self._started = False
        _log('Stopped')

    def _read_ho_coins_count(self):
        currencies = self._ho_currencies
        if currencies is None:
            try:
                from holiday_ops.skeletons.game_control import IHolidayOpsController
                ho_ctrl = dependency.instance(IHolidayOpsController)
                if ho_ctrl is None or not bool(ho_ctrl.isEnabled()):
                    return None
                currencies = getattr(ho_ctrl, 'currencies', None)
            except ImportError:
                return None
            except Exception:
                return None
        if currencies is None:
            return None
        try:
            get_count = getattr(currencies, 'getCoinsCount', None)
            if callable(get_count):
                val = get_count()
                if val is not None:
                    return int(val)
            get_coins = getattr(currencies, 'getCoins', None)
            if callable(get_coins):
                box = get_coins()
                return int(box.getInventoryCount() or 0) if box is not None else 0
        except Exception as exc:
            self._debug('Failed reading HO coins count: %s' % exc)
        return None

    def _ensure_ho_coin_listener(self):
        try:
            from holiday_ops.skeletons.game_control import IHolidayOpsController
            ho_ctrl = dependency.instance(IHolidayOpsController)
        except ImportError:
            return
        except Exception:
            return
        if ho_ctrl is None:
            return
        currencies = getattr(ho_ctrl, 'currencies', None)
        if currencies is None or not hasattr(currencies, 'onHOCoinsUpdate'):
            return
        if self._ho_currencies is currencies:
            return
        self._detach_ho_coin_listener()
        try:
            currencies.onHOCoinsUpdate += self._on_ho_coins_update
            self._ho_currencies = currencies
            self._debug('Attached Holiday Ops onHOCoinsUpdate listener')
        except Exception as exc:
            self._debug('Could not attach onHOCoinsUpdate: %s' % exc)

    def _detach_ho_coin_listener(self):
        currencies = self._ho_currencies
        if currencies is None:
            return
        try:
            currencies.onHOCoinsUpdate -= self._on_ho_coins_update
        except Exception:
            pass
        self._ho_currencies = None

    def _cancel_coin_rescan(self):
        if self._coin_rescan_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._coin_rescan_cb_id)
            except Exception:
                pass
            self._coin_rescan_cb_id = None

    def _schedule_coin_rescan(self, delay_sec=COIN_UPDATE_DEBOUNCE_SEC):
        self._cancel_coin_rescan()
        self._debug('Scheduling debounced rescan in %.2fs' % float(delay_sec))
        self._coin_rescan_cb_id = BigWorld.callback(float(delay_sec), self._run_coin_rescan)

    def _run_coin_rescan(self):
        self._coin_rescan_cb_id = None
        if not self._config.get('enabled'):
            return
        if not self._is_garage_safe_for_collect():
            self._debug('Deferred rescan skipped: garage not safe')
            return
        if self._guard.is_busy or self._runner.is_running:
            self._rescan_after_busy = True
            return
        self._start_scan()

    def _consume_post_busy_rescan(self):
        if not self._rescan_after_busy:
            return
        self._rescan_after_busy = False
        if not self._config.get('enabled'):
            return
        if self._is_garage_safe_for_collect():
            self._schedule_coin_rescan(COIN_UPDATE_DEBOUNCE_SEC)

    def _on_ho_coins_update(self):
        if not self._config.get('enabled'):
            return
        new_count = self._read_ho_coins_count()
        if new_count is None:
            return
        prev_count = self._last_known_coins_count
        self._last_known_coins_count = new_count
        # Trigger strictly on genuine token increases (never on decreases while spinning).
        if prev_count is None or new_count <= prev_count or new_count <= 0:
            return
        mode = get_collector_mode(self._config, 'ho_gift_machine')
        if mode not in ('auto', 'notify'):
            return
        if self._guard.is_on_cooldown('ho_gift_machine', time.time()):
            self._debug('HO coin increase ignored: ho_gift_machine is on cooldown')
            return
        self._debug('HO coins increased (%d -> %d); queueing Gift Machine check' % (prev_count, new_count))
        if self._guard.is_busy or self._runner.is_running:
            self._rescan_after_busy = True
        else:
            self._schedule_coin_rescan(COIN_UPDATE_DEBOUNCE_SEC)

    def _on_settings_updated(self, new_config):
        old_config = self._config
        try:
            write_config(self._config_path, new_config)
        except Exception as exc:
            _log('Could not persist config (%s): %s' % (self._config_path, exc))
        self._config = new_config
        self._lang = resolve_language(self._config.get('language', 'auto'))
        self._guard.clear_reminders_shown()
        if not self._config.get('enabled'):
            self._cancel_scan()
            self._cancel_coin_rescan()
            self._rescan_after_busy = False
            self._detach_ho_coin_listener()
            self._notifications.remove_interactive()
            self._pending_notify_items = []
            _log('Disabled via settings UI')
            return
        if self._started and not self._hooks_attached:
            self._attach_runtime_hooks()
        else:
            self._ensure_ho_coin_listener()
        self._last_known_coins_count = self._read_ho_coins_count()
        should_rescan, newly_activated = detect_newly_activated_collectors(old_config, new_config)
        for cid in newly_activated:
            self._guard.clear_error(cid)
        if should_rescan:
            self._guard.clear_dismissed()
            self._guard.clear_reminders_shown()
            if self._is_garage_safe_for_collect():
                if self._guard.is_busy or self._runner.is_running:
                    self._rescan_after_busy = True
                else:
                    self._schedule_coin_rescan(SETTINGS_RESCAN_DELAY_SEC)
        _log('Settings updated and saved to %s' % self._config_path)

    def _on_manual_scan_requested(self):
        self._guard.clear_dismissed()
        self._guard.clear_reminders_shown()
        if not self._config.get('enabled'):
            self._debug('Manual scan ignored: mod is disabled')
            return
        if not self._is_garage_safe_for_collect() or self._guard.is_busy or self._runner.is_running:
            self._debug('Manual scan skipped: garage not safe or collector busy')
            return
        self._cancel_scan()
        self._manual_scan_pending = True
        self._debug('Manual scan requested via settings UI')
        self._scan_cb_id = BigWorld.callback(0.1, self._start_scan)

    def _cleanup_collectors(self):
        for collector in self._collectors:
            try:
                collector.cleanup()
            except Exception:
                self._debug(
                    'Collector %s cleanup error:\n%s'
                    % (collector.collector_id, traceback.format_exc())
                )

    def _cancel_scan(self):
        self._scan_generation += 1
        self._manual_scan_pending = False
        if self._scan_cb_id is not None:
            try:
                BigWorld.cancelCallback(self._scan_cb_id)
            except Exception:
                pass
            self._scan_cb_id = None

    def _is_garage_safe_for_collect(self):
        player = BigWorld.player()
        if player is None or getattr(player, 'arena', None) is not None:
            return False
        if self._hangar_space is None or not self._hangar_space.spaceInited:
            return False
        if self._platoon_ctrl is not None:
            try:
                if self._platoon_ctrl.isInQueue() or self._platoon_ctrl.isInSearch():
                    return False
            except Exception:
                return False
        return True

    def _is_safe_for_friend_switch(self):
        if not self._is_garage_safe_for_collect():
            return False
        if self._platoon_ctrl is not None:
            try:
                if self._platoon_ctrl.isInPlatoon():
                    p_info = self._platoon_ctrl.getPlayerInfo()
                    if p_info is not None and bool(p_info.isReady):
                        return False
            except Exception:
                return False
        return True

    def _on_hangar_space_create(self):
        if not self._config.get('enabled'):
            return
        self._ensure_ho_coin_listener()
        self._last_known_coins_count = self._read_ho_coins_count()
        self._cancel_scan()
        delay = float(self._config.get('initial_delay_sec', 2.5))
        self._debug('Hangar loaded, scheduling reward scan in %.2fs' % delay)
        self._scan_cb_id = BigWorld.callback(delay, self._start_scan)

    def _on_avatar_become_non_player(self):
        # Returned from battle; clear stale dismissed state so new rewards surface.
        self._guard.clear_dismissed()
        self._debug('Returned from battle; next hangar load will re-scan rewards')

    def _on_account_become_non_player(self):
        self._cancel_scan()
        self._cancel_coin_rescan()
        self._rescan_after_busy = False
        self._runner.cancel_all()
        self._cleanup_collectors()
        self._manual_scan_pending = False
        self._guard.is_busy = False

    def _on_disconnected(self):
        self._cancel_scan()
        self._cancel_coin_rescan()
        self._rescan_after_busy = False
        self._detach_ho_coin_listener()
        self._last_known_coins_count = None
        self._runner.cancel_all()
        self._cleanup_collectors()
        self._notifications.remove_interactive()
        self._pending_notify_items = []
        self._startup_notified = False
        self._manual_scan_pending = False
        self._guard.reset()

    def _collect_statuses(self):
        return [
            (
                c.collector_id,
                c.get_label(),
                get_collector_mode(self._config, c.collector_id),
                bool(c.is_available()),
            )
            for c in self._collectors
        ]

    def _start_scan(self):
        self._scan_cb_id = None
        is_manual = self._manual_scan_pending
        self._manual_scan_pending = False
        if not self._is_garage_safe_for_collect():
            self._debug('Skipping scan: garage is not in a safe state')
            return
        if self._guard.is_busy or self._runner.is_running:
            self._debug('Skipping scan: collection already running')
            return

        active_collectors = []
        for collector in self._collectors:
            mode = get_collector_mode(self._config, collector.collector_id)
            if mode == 'off':
                continue
            if not collector.is_available():
                self._debug('Collector %s not available in current client/event' % collector.collector_id)
                continue
            active_collectors.append(collector)

        if not active_collectors:
            startup_shown = self._emit_startup_card_if_needed(results=None)
            rem_shown = self._emit_reminders_if_needed()
            if is_manual and not startup_shown and not rem_shown:
                self._notifications.push_summary(
                    tr(self._lang, 'manual.nothing_found'),
                    header=tr(self._lang, 'header.manual'),
                )
            return

        gen = self._scan_generation
        pending_items = []
        tasks = []
        for collector in active_collectors:
            tasks.append(self._make_probe_task(collector, pending_items))

        self._debug('Starting probe scan for %d collectors' % len(tasks))
        self._runner.start(
            tasks,
            step_delay_sec=0.25,
            on_done=lambda _res: self._on_scan_complete(gen, pending_items, is_manual=is_manual),
        )

    def _emit_startup_card_if_needed(self, results=None):
        if self._startup_notified:
            return False
        self._startup_notified = True
        if not self._config.get('notify_on_startup', True):
            return False
        text = build_startup_status_text(
            self._collect_statuses(),
            results=results,
            lang=self._lang,
            show_inactive=bool(self._config.get('startup_show_inactive', True)),
        )
        if not text:
            return False
        header = tr(self._lang, 'header.startup', version=MOD_VERSION)
        self._notifications.push_summary(text, header=header)
        return True

    def _emit_reminders_if_needed(self):
        items = probe_reminders(
            self._config,
            lang=self._lang,
            logger=_log,
            debug_logger=self._debug,
        )
        if not items:
            self._guard.clear_reminders_shown()
            return False
        if self._guard.was_reminders_shown(items):
            self._debug('Reminders already shown for current state')
            return False
        text = build_reminders_text(items, lang=self._lang)
        if not text:
            return False
        self._notifications.push_summary(text, header=tr(self._lang, 'header.reminders'))
        self._guard.mark_reminders_shown(items)
        return True

    def _make_probe_task(self, collector, pending_items):
        def run_probe(finish_cb):
            def on_probed(item):
                if item is not None:
                    pending_items.append(item)
                finish_cb(None)

            collector.probe(on_probed)

        def on_timeout(err=None):
            self._debug('Probe timeout/error for %s: %s' % (collector.collector_id, err))
            return None

        return ('probe:' + collector.collector_id, collector.probe_timeout_sec, run_probe, on_timeout)

    def _on_scan_complete(self, gen, pending_items, is_manual=False):
        if gen != self._scan_generation:
            return
        if not self._is_garage_safe_for_collect():
            self._debug('Discarding scan results: garage no longer safe')
            return

        now = time.time()
        auto_items, notify_items = plan_scan_actions(
            self._config, pending_items, self._guard, now
        )
        self._debug(
            'Scan complete: auto=%d, notify=%d' % (len(auto_items), len(notify_items))
        )

        self._pending_notify_items = list(notify_items)
        if auto_items:
            self._execute_collection(
                auto_items,
                source='auto',
                follow_up_notify=notify_items,
                is_manual_scan=is_manual,
            )
        else:
            startup_shown = self._emit_startup_card_if_needed(results=None)
            self._refresh_interactive_card(notify_items)
            rem_shown = self._emit_reminders_if_needed()
            if is_manual and not notify_items and not startup_shown and not rem_shown:
                self._notifications.push_summary(
                    tr(self._lang, 'manual.nothing_found'),
                    header=tr(self._lang, 'header.manual'),
                )
            self._consume_post_busy_rescan()

    def _refresh_interactive_card(self, notify_items):
        if not notify_items:
            self._pending_notify_items = []
            self._notifications.remove_interactive()
            return
        if self._guard.is_dismissed(notify_items):
            self._debug('Interactive card dismissed for current reward set')
            return
        if self._guard.was_already_shown(notify_items):
            self._debug('Interactive card already shown for current reward set')
            return
        if self._notifications.show_or_update_interactive(notify_items, is_busy=False):
            self._guard.mark_shown(notify_items)

    def _on_notification_action(self, parsed):
        action_type = parsed['type']
        if action_type == 'dismiss':
            self._guard.mark_dismissed(self._pending_notify_items)
            self._notifications.remove_interactive()
            self._debug('Interactive card dismissed by user')
            return

        if self._guard.is_busy or self._runner.is_running:
            self._debug('Ignored click while collector is busy')
            return
        if not self._is_garage_safe_for_collect():
            self._debug('Ignored click: garage is not safe for collecting')
            return

        if action_type == 'collect_all':
            targets = list(self._pending_notify_items)
        elif action_type == 'collect_one':
            cid = parsed['collector_id']
            targets = [item for item in self._pending_notify_items if item.collector_id == cid]
        else:
            return

        if not targets:
            self._notifications.remove_interactive()
            return

        self._guard.clear_dismissed()
        self._notifications.show_or_update_interactive(self._pending_notify_items, is_busy=True)
        self._execute_collection(targets, source='manual', follow_up_notify=None)

    def _make_collect_task(self, item):
        collector = self._collectors_by_id.get(item.collector_id)

        def run_collect(finish_cb):
            if collector is None or not self._is_garage_safe_for_collect():
                finish_cb(CollectResult(item.collector_id, item.label, 'skipped'))
                return
            collector.collect(finish_cb)

        def on_timeout(err=None):
            if collector is not None:
                try:
                    collector.cleanup()
                except Exception:
                    pass
            msg = unicode(err) if err is not None else tr(self._lang, 'err.timeout')
            return CollectResult(item.collector_id, item.label, 'error', error=msg)

        timeout_sec = (
            collector.get_collect_timeout(item)
            if collector is not None
            else NORMAL_TASK_TIMEOUT_SEC
        )
        return ('collect:' + item.collector_id, timeout_sec, run_collect, on_timeout)

    def _execute_collection(self, items, source, follow_up_notify, is_manual_scan=False):
        self._guard.is_busy = True
        tasks = [self._make_collect_task(item) for item in items]
        step_delay = float(self._config.get('step_delay_sec', 1.0))
        _log('Starting %s collection for: %s' % (source, ', '.join(i.collector_id for i in items)))

        def on_done(results):
            self._guard.is_busy = False
            now = time.time()
            cooldown = float(self._config.get('error_cooldown_sec', 300.0))
            handled_ids = set()
            for res in results:
                if res.status == 'ok':
                    self._guard.clear_error(res.collector_id)
                    handled_ids.add(res.collector_id)
                    _log(u'Collected [%s]: %s' % (res.collector_id, res.summary or res.label))
                elif res.status == 'error':
                    self._guard.mark_error(res.collector_id, now, cooldown)
                    _log(u'Failed [%s]: %s' % (res.collector_id, res.error))
                else:
                    handled_ids.add(res.collector_id)
                    self._debug('Skipped [%s]' % res.collector_id)

            if source == 'auto':
                merged_into_startup = self._emit_startup_card_if_needed(results=results)
                summary = build_summary_text(results, lang=self._lang)
                if not merged_into_startup and self._config.get('notify_on_auto_collect', True):
                    self._notifications.push_summary(
                        summary, header=tr(self._lang, 'header.auto')
                    )
                if follow_up_notify is not None:
                    self._refresh_interactive_card(follow_up_notify)
                rem_shown = self._emit_reminders_if_needed()
                if (
                    is_manual_scan
                    and not merged_into_startup
                    and summary is None
                    and not follow_up_notify
                    and not rem_shown
                ):
                    self._notifications.push_summary(
                        tr(self._lang, 'manual.nothing_found'),
                        header=tr(self._lang, 'header.manual'),
                    )
            else:
                summary = build_summary_text(results, lang=self._lang)
                self._notifications.push_summary(
                    summary, header=tr(self._lang, 'header.manual')
                )
                remaining = [
                    it for it in self._pending_notify_items
                    if it.collector_id not in handled_ids
                ]
                self._pending_notify_items = remaining
                self._guard.mark_shown(remaining)
                if remaining:
                    self._notifications.show_or_update_interactive(remaining, is_busy=False)
                else:
                    self._notifications.remove_interactive()
            self._consume_post_busy_rescan()

        self._runner.start(tasks, step_delay_sec=step_delay, on_done=on_done)
