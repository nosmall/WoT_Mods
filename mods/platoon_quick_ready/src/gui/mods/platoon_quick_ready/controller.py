# -*- coding: utf-8 -*-
"""WoT 2.4.2.2 runtime adapter for Platoon Quick Ready."""

import traceback

import BigWorld
import Keys
from adisp import adisp_process
from gui import InputHandler
from gui.prb_control.settings import REQUEST_TYPE
from helpers import dependency
from PlayerEvents import g_playerEvents
from skeletons.gui.game_control import IPlatoonController
from skeletons.gui.shared.utils import IHangarSpace

from . import LEGACY_CONFIG_PATH, MOD_VERSION, safe_log
from .config_io import load_config, resolve_config_path, write_config
from .core import (
    parse_hotkey_combo,
    should_auto_open,
    should_match_hotkey,
    should_toggle_ready,
)
from .hooks import RuntimeHooks
from .i18n import resolve_language
from .settings_ui import OptionalModsSettingsAdapter


def _log(message):
    safe_log(message)


class PlatoonQuickReadyController(object):
    """Coordinates Variant A (header button), B (auto-open), and C (hotkey)."""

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
        self._hotkey = parse_hotkey_combo(self._config['hotkey']['combo'])
        self._hotkey_code = self._resolve_key_code(self._hotkey)
        self._platoon_ctrl = None
        self._hangar_space = None
        self._hooks = RuntimeHooks(
            get_config=lambda: self._config,
            toggle_ready_fn=self._toggle_ready_async,
            logger=_log,
            debug_logger=self._debug,
        )
        self._settings_ui = OptionalModsSettingsAdapter(
            logger=_log,
            debug_logger=self._debug,
        )
        self._hooks_attached = False
        self._started = False
        self._pending_reason = None
        self._pending_callback_id = None
        self._retries_left = 0

    def _debug(self, message):
        if self._config.get('debug_log'):
            _log('[DEBUG] %s' % message)

    @staticmethod
    def _resolve_key_code(combo):
        if combo is None:
            return None
        key_code = getattr(Keys, combo['key_attr'], None)
        if key_code is None:
            _log('Unknown hotkey key name: %s' % combo['key_attr'])
        return key_code

    def _attach_runtime_hooks(self):
        if self._hooks_attached:
            return
        self._platoon_ctrl = dependency.instance(IPlatoonController)
        self._hangar_space = dependency.instance(IHangarSpace)
        self._hooks.install()

        g_playerEvents.onAvatarBecomeNonPlayer += self._on_avatar_become_non_player
        g_playerEvents.onAccountBecomeNonPlayer += self._on_account_become_non_player
        g_playerEvents.onDisconnected += self._on_disconnected
        self._hangar_space.onSpaceCreate += self._on_hangar_space_create
        if InputHandler.g_instance is not None:
            InputHandler.g_instance.onKeyDown += self._on_key_down
        else:
            _log('WARNING: InputHandler.g_instance is None; hotkey disabled')
        self._hooks_attached = True

    def start(self):
        if self._started:
            return
        lang = resolve_language()
        self._settings_ui.register(
            self._config,
            lang,
            on_config_updated=self._on_settings_updated,
            get_config=lambda: self._config,
        )
        self._started = True

        if not self._config.get('enabled'):
            _log('Disabled in config (v%s)' % MOD_VERSION)
            return

        self._attach_runtime_hooks()
        _log(
            'Initialized v%s (auto_open=%s, smart_btn=%s, hotkey=%s, key_code=%s, debug=%s)'
            % (
                MOD_VERSION,
                self._config['auto_open_window']['enabled'],
                self._config['smart_battle_button']['enabled'],
                self._config['hotkey']['combo']
                if self._config['hotkey']['enabled']
                else 'disabled',
                self._hotkey_code,
                self._config.get('debug_log'),
            )
        )

    def stop(self):
        if not self._started:
            return
        self._settings_ui.unregister()
        self._cancel_pending()
        if self._hooks_attached:
            self._hooks.uninstall()
            try:
                g_playerEvents.onAvatarBecomeNonPlayer -= self._on_avatar_become_non_player
                g_playerEvents.onAccountBecomeNonPlayer -= self._on_account_become_non_player
                g_playerEvents.onDisconnected -= self._on_disconnected
                if self._hangar_space is not None:
                    self._hangar_space.onSpaceCreate -= self._on_hangar_space_create
                if InputHandler.g_instance is not None:
                    InputHandler.g_instance.onKeyDown -= self._on_key_down
            except Exception:
                _log('Error during cleanup:\n%s' % traceback.format_exc())
            self._hooks_attached = False
        self._platoon_ctrl = None
        self._hangar_space = None
        self._started = False
        _log('Stopped')

    def _on_settings_updated(self, new_config):
        try:
            write_config(self._config_path, new_config)
        except Exception as exc:
            _log('Could not persist config (%s): %s' % (self._config_path, exc))
        self._config = new_config
        self._hotkey = parse_hotkey_combo(self._config['hotkey']['combo'])
        self._hotkey_code = self._resolve_key_code(self._hotkey)
        if not self._config.get('enabled'):
            self._cancel_pending()
            _log('Disabled via settings UI')
            return
        if self._started and not self._hooks_attached:
            self._attach_runtime_hooks()
        _log(
            'Settings updated (auto_open=%s, smart_btn=%s, hotkey=%s)'
            % (
                self._config['auto_open_window']['enabled'],
                self._config['smart_battle_button']['enabled'],
                self._config['hotkey']['combo']
                if self._config['hotkey']['enabled']
                else 'disabled',
            )
        )

    def _cancel_pending(self):
        if self._pending_callback_id is not None:
            try:
                BigWorld.cancelCallback(self._pending_callback_id)
            except Exception:
                pass
            self._pending_callback_id = None

    def _on_avatar_become_non_player(self):
        self._pending_reason = 'after_battle'
        self._debug('Battle ended, marked auto-open reason=after_battle')

    def _on_account_become_non_player(self):
        self._cancel_pending()

    def _on_disconnected(self):
        self._pending_reason = None
        self._cancel_pending()

    def _on_hangar_space_create(self):
        if not self._config.get('enabled'):
            return
        auto_cfg = self._config['auto_open_window']
        if not auto_cfg.get('enabled'):
            return

        reason = self._pending_reason
        if reason is None and auto_cfg.get('on_lobby_enter'):
            reason = 'lobby_enter'
        if reason is None:
            return

        self._cancel_pending()
        self._pending_reason = reason
        self._retries_left = auto_cfg['max_retries']
        delay = auto_cfg['delay_seconds']
        self._debug(
            'Scheduling platoon auto-open check (reason=%s, delay=%.2fs)'
            % (reason, delay)
        )
        self._pending_callback_id = BigWorld.callback(delay, self._attempt_auto_open)

    def _attempt_auto_open(self):
        self._pending_callback_id = None
        reason = self._pending_reason
        if reason is None or self._platoon_ctrl is None:
            return

        try:
            in_platoon = bool(self._platoon_ctrl.isInPlatoon())
            player_info = self._platoon_ctrl.getPlayerInfo() if in_platoon else None

            if (not in_platoon or player_info is None) and self._retries_left > 0:
                self._retries_left -= 1
                retry_delay = self._config['auto_open_window']['retry_delay_seconds']
                self._debug(
                    'Platoon state not ready yet, retrying in %.2fs (%d left)'
                    % (retry_delay, self._retries_left)
                )
                self._pending_callback_id = BigWorld.callback(
                    retry_delay, self._attempt_auto_open
                )
                return

            self._pending_reason = None
            in_queue = bool(self._platoon_ctrl.isInQueue())
            in_search = bool(self._platoon_ctrl.isInSearch())
            ui_shown = bool(self._platoon_ctrl.isAnyPlatoonUIShown())
            is_ready = bool(player_info.isReady) if player_info is not None else False
            prb_entity = self._platoon_ctrl.getPrbEntity()
            is_commander = bool(
                prb_entity is not None
                and hasattr(prb_entity, 'isCommander')
                and prb_entity.isCommander()
            )

            if should_auto_open(
                config=self._config,
                reason=reason,
                in_platoon=in_platoon,
                in_queue=in_queue,
                in_search=in_search,
                ui_already_shown=ui_shown,
                has_player_info=(player_info is not None),
                is_ready=is_ready,
                is_commander=is_commander,
            ):
                _log('Auto-opening platoon window (reason=%s)' % reason)
                self._platoon_ctrl.evaluateVisibility(toggleUI=False)
            else:
                self._debug(
                    'Skipped auto-open (reason=%s, in_platoon=%s, ready=%s, ui_shown=%s)'
                    % (reason, in_platoon, is_ready, ui_shown)
                )
        except Exception:
            self._pending_reason = None
            _log('Auto-open failed:\n%s' % traceback.format_exc())

    def _on_key_down(self, event):
        if (
            event is None
            or self._platoon_ctrl is None
            or not self._config.get('enabled')
            or not self._config.get('hotkey', {}).get('enabled')
        ):
            return
        try:
            repeated_fn = getattr(event, 'isRepeatedEvent', None)
            is_repeated = bool(repeated_fn()) if callable(repeated_fn) else False
            alt_down = bool(event.isAltDown())
            ctrl_down = bool(event.isCtrlDown())
            shift_down = bool(event.isShiftDown())
            is_down = bool(event.isKeyDown())
            if self._config.get('debug_log') and event.key == self._hotkey_code:
                self._debug(
                    'Key event for target key=%s (down=%s, rep=%s, alt=%s, ctrl=%s, shift=%s)'
                    % (event.key, is_down, is_repeated, alt_down, ctrl_down, shift_down)
                )
            if not should_match_hotkey(
                expected_combo=self._hotkey,
                target_key_code=self._hotkey_code,
                event_key_code=event.key,
                is_key_down=is_down,
                is_repeated=is_repeated,
                alt_down=alt_down,
                ctrl_down=ctrl_down,
                shift_down=shift_down,
            ):
                return

            player = BigWorld.player()
            in_battle = player is None or getattr(player, 'arena', None) is not None
            in_hangar = bool(
                self._hangar_space is not None and self._hangar_space.spaceInited
            )
            in_platoon = bool(self._platoon_ctrl.isInPlatoon())
            player_info = self._platoon_ctrl.getPlayerInfo() if in_platoon else None
            in_queue = bool(self._platoon_ctrl.isInQueue())
            in_search = bool(self._platoon_ctrl.isInSearch())
            in_cooldown = (
                bool(self._platoon_ctrl.isInCoolDown(REQUEST_TYPE.SET_PLAYER_STATE))
                if in_platoon
                else False
            )
            is_ready = bool(player_info.isReady) if player_info is not None else False

            if should_toggle_ready(
                config=self._config,
                in_hangar=in_hangar,
                in_battle=in_battle,
                in_platoon=in_platoon,
                in_queue=in_queue,
                in_search=in_search,
                in_cooldown=in_cooldown,
                has_player_info=(player_info is not None),
                is_ready=is_ready,
            ):
                skip_ammo = bool(self._config['hotkey']['skip_ammo_check'])
                self._toggle_ready_async(skip_ammo, 'hotkey')
            else:
                _log(
                    'Hotkey matched but ignored (hangar=%s, battle=%s, platoon=%s, queue=%s, search=%s, cd=%s, ready=%s)'
                    % (
                        in_hangar,
                        in_battle,
                        in_platoon,
                        in_queue,
                        in_search,
                        in_cooldown,
                        is_ready,
                    )
                )
        except Exception:
            _log('Hotkey handler failed:\n%s' % traceback.format_exc())

    @adisp_process
    def _toggle_ready_async(self, skip_ammo_check, source):
        if self._platoon_ctrl is None:
            return
        _log(
            'Toggling platoon ready via %s (skip_ammo_check=%s)'
            % (source, bool(skip_ammo_check))
        )
        result = yield self._platoon_ctrl.togglePlayerReadyAction(
            skipAmmocheck=bool(skip_ammo_check)
        )
        self._debug('togglePlayerReadyAction (%s) result=%s' % (source, result))
