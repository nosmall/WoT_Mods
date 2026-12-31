# -*- coding: utf-8 -*-
"""Interactive Notification Center card and SystemMessages integration."""

from __future__ import unicode_literals

import traceback

from gui import SystemMessages
from gui.shared.notifications import NotificationGuiSettings, NotificationPriorityLevel
from messenger import g_settings
from notification import NotificationMVC
from notification.decorators import MessageDecorator
from notification.settings import NOTIFICATION_BUTTON_STATE, NOTIFICATION_TYPE

from . import NOTIFICATION_ENTITY_ID
from .core import build_interactive_message_spec, parse_notification_action


def _resolve_icon_name():
    """Return a valid Notification Center library icon name without deprecated warnings."""
    try:
        from gui.impl.gen import R
        if R.images.gui.maps.icons.library.InformationIcon_1.exists():
            return str('InformationIcon')
    except Exception:
        pass
    return str('')


class _AutoCollectorDecorator(MessageDecorator):
    """MessageDecorator pinned to a fixed entityID slot so updates replace in place."""

    def __init__(self, entity_id, entity, settings):
        super(_AutoCollectorDecorator, self).__init__(entity_id, entity, settings)


class NotificationManager(object):
    """Manages one updatable interactive card + summary SystemMessages."""

    def __init__(self, on_action_fn, get_lang=None, logger=None, debug_logger=None):
        self._on_action = on_action_fn
        self._get_lang = get_lang or (lambda: 'en')
        self._logger = logger or (lambda msg: None)
        self._debug = debug_logger or (lambda msg: None)
        self._orig_handle_action = None
        self._hooked_cls = None
        self._entity_id = NOTIFICATION_ENTITY_ID
        self._icon_name = _resolve_icon_name()

    def install(self):
        if self._orig_handle_action is not None:
            return
        mvc_cls = NotificationMVC._NotificationMVC
        orig = mvc_cls.handleAction
        manager = self

        def wrapped_handle_action(instance, typeID, entityID, action):
            try:
                parsed = parse_notification_action(action)
                if parsed is not None and int(entityID) == int(manager._entity_id):
                    manager._debug('Intercepted notification action: %s' % action)
                    manager._on_action(parsed)
                    return
            except Exception:
                manager._logger(
                    'Error handling notification action (%s):\n%s'
                    % (action, traceback.format_exc())
                )
            return orig(instance, typeID, entityID, action)

        self._orig_handle_action = orig
        self._hooked_cls = mvc_cls
        mvc_cls.handleAction = wrapped_handle_action
        self._debug('Installed NotificationMVC.handleAction hook')

    def uninstall(self):
        if self._orig_handle_action is None or self._hooked_cls is None:
            return
        try:
            self._hooked_cls.handleAction = self._orig_handle_action
        except Exception:
            self._logger('Failed to restore NotificationMVC.handleAction:\n%s' % traceback.format_exc())
        finally:
            self._orig_handle_action = None
            self._hooked_cls = None

    def _get_model(self):
        instance = getattr(NotificationMVC, 'g_instance', None)
        if instance is None:
            return None
        return instance.getModel()

    def _format_base_entity(self, header, message):
        """Build an authentic Scaleform message dict via WoT's msgTemplates."""
        formatted = None
        try:
            formatted = g_settings.msgTemplates.format(
                str('InformationHeaderSysMessage'),
                ctx={'header': header, 'text': message},
            )
        except Exception:
            self._debug('InformationHeaderSysMessage format failed:\n%s' % traceback.format_exc())

        if isinstance(formatted, dict) and formatted.get('message'):
            return dict(formatted)

        try:
            combined = u'<b>%s</b><br/>%s' % (header, message)
            formatted = g_settings.msgTemplates.format(
                str('InformationSysMessage'),
                ctx={'text': combined},
            )
        except Exception:
            self._debug('InformationSysMessage format failed:\n%s' % traceback.format_exc())

        if isinstance(formatted, dict) and formatted.get('message'):
            return dict(formatted)

        return {
            'type': str('grey'),
            'linkage': str('ServiceMessagePopUp'),
            'message': u'<b>%s</b><br/>%s' % (header, message),
            'icon': self._icon_name,
            'defaultIcon': self._icon_name,
            'bgIcon': str(''),
            'timestamp': -1,
            'filters': [],
        }

    def _build_entity(self, pending_items, is_busy):
        spec = build_interactive_message_spec(
            pending_items,
            is_busy=is_busy,
            lang=self._get_lang(),
        )
        btn_state = (
            NOTIFICATION_BUTTON_STATE.VISIBLE
            if is_busy
            else NOTIFICATION_BUTTON_STATE.DEFAULT
        )
        entity = self._format_base_entity(spec['header'], spec['message'])
        if not entity.get('icon'):
            entity['icon'] = self._icon_name
        if not entity.get('defaultIcon'):
            entity['defaultIcon'] = self._icon_name
        entity.setdefault('bgIcon', str(''))
        entity['buttonsLayout'] = spec['buttonsLayout']
        entity['buttonsStates'] = {
            'submit': btn_state,
            'cancel': btn_state,
        }
        return entity

    def show_or_update_interactive(self, pending_items, is_busy=False):
        model = self._get_model()
        if model is None:
            self._debug('NotificationsModel is not ready yet; skipping interactive card')
            return False
        if not pending_items:
            self.remove_interactive()
            return False
        entity = self._build_entity(pending_items, is_busy=is_busy)
        try:
            if model.hasNotification(NOTIFICATION_TYPE.MESSAGE, self._entity_id):
                model.updateNotification(
                    NOTIFICATION_TYPE.MESSAGE,
                    self._entity_id,
                    entity,
                    isStateChanged=True,
                )
            else:
                settings = NotificationGuiSettings(
                    isNotify=True,
                    priorityLevel=NotificationPriorityLevel.MEDIUM,
                )
                decorator = _AutoCollectorDecorator(self._entity_id, entity, settings)
                model.addNotification(decorator)
            return True
        except Exception:
            self._logger(
                'Failed to show interactive notification:\n%s' % traceback.format_exc()
            )
            return False

    def remove_interactive(self):
        model = self._get_model()
        if model is None:
            return
        try:
            if model.hasNotification(NOTIFICATION_TYPE.MESSAGE, self._entity_id):
                model.removeNotification(NOTIFICATION_TYPE.MESSAGE, self._entity_id)
        except Exception:
            self._debug('Could not remove notification:\n%s' % traceback.format_exc())

    def push_summary(self, text, header=u'Auto Collector'):
        if not text:
            return
        try:
            SystemMessages.pushMessage(
                text,
                type=SystemMessages.SM_TYPE.InformationHeader,
                priority=NotificationPriorityLevel.MEDIUM,
                messageData={'header': header},
            )
        except Exception:
            # Fallback if InformationHeader expects different messageData on some patches.
            try:
                SystemMessages.pushMessage(
                    u'<b>%s</b><br/>%s' % (header, text),
                    type=SystemMessages.SM_TYPE.Information,
                    priority=NotificationPriorityLevel.MEDIUM,
                )
            except Exception:
                self._logger(
                    'Failed to push summary message:\n%s' % traceback.format_exc()
                )
