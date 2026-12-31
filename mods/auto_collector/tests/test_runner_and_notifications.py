# -*- coding: utf-8 -*-
"""Unit tests for SequentialRunner and NotificationManager hook lifecycle."""

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'gui', 'mods')))

from auto_collector import NOTIFICATION_ENTITY_ID
from auto_collector.core import CollectItem, CollectResult
from auto_collector.runner import SequentialRunner


class _FakeScheduler(object):
    def __init__(self):
        self.next_id = 1
        self.jobs = {}

    def schedule(self, delay, fn):
        cid = self.next_id
        self.next_id += 1
        self.jobs[cid] = (delay, fn)
        return cid

    def cancel(self, cid):
        self.jobs.pop(cid, None)

    def pop_next(self):
        cid, (delay, fn) = sorted(self.jobs.items())[0]
        self.jobs.pop(cid)
        return delay, fn


class TestSequentialRunner(unittest.TestCase):
    def test_runs_sequentially_with_step_delay(self):
        sched = _FakeScheduler()
        runner = SequentialRunner(sched.schedule, sched.cancel)
        order = []
        done = []

        def make_task(name):
            def run(cb):
                order.append('start:' + name)
                cb(CollectResult(name, name, 'ok', summary=name))
            return (name, 10.0, run, lambda err=None: CollectResult(name, name, 'error'))

        started = runner.start([make_task('a'), make_task('b')], step_delay_sec=1.0, on_done=done.append)
        self.assertTrue(started)
        self.assertEqual(order, ['start:a'])
        delay, fn = sched.pop_next()
        self.assertEqual(delay, 1.0)
        fn()
        self.assertEqual(order, ['start:a', 'start:b'])
        self.assertEqual(len(done), 1)
        self.assertEqual([r.collector_id for r in done[0]], ['a', 'b'])

    def test_timeout_watchdog_advances_queue(self):
        sched = _FakeScheduler()
        runner = SequentialRunner(sched.schedule, sched.cancel)
        done = []

        def hang(_cb):
            pass

        runner.start(
            [('hang', 5.0, hang, lambda err=None: CollectResult('hang', 'hang', 'error', error=u'timeout'))],
            step_delay_sec=0.5,
            on_done=done.append,
        )
        delay, fn = sched.pop_next()
        self.assertEqual(delay, 5.0)
        fn()
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0][0].status, 'error')
        self.assertFalse(runner.is_running)


class TestNotificationManager(unittest.TestCase):
    def _load_manager_with_stubs(self):
        gui_mod = types.ModuleType('gui')
        sm_mod = types.ModuleType('gui.SystemMessages')

        class SMType(object):
            InformationHeader = 'info_header'
            Information = 'info'

        sm_mod.SM_TYPE = SMType
        sm_mod.pushed = []
        sm_mod.pushMessage = lambda text, **kw: sm_mod.pushed.append((text, kw))
        gui_mod.SystemMessages = sm_mod

        notif_cfg = types.ModuleType('gui.shared.notifications')

        class Prio(object):
            MEDIUM = 'medium'

        class Settings(object):
            def __init__(self, **kw):
                self.kw = kw

        notif_cfg.NotificationGuiSettings = Settings
        notif_cfg.NotificationPriorityLevel = Prio

        notif_pkg = types.ModuleType('notification')
        notif_pkg.__path__ = []
        mvc_mod = types.ModuleType('notification.NotificationMVC')

        class FakeModel(object):
            def __init__(self):
                self.items = {}

            def hasNotification(self, tid, eid):
                return (tid, eid) in self.items

            def addNotification(self, dec):
                self.items[(1, dec.entity_id)] = dec.entity

            def updateNotification(self, tid, eid, entity, isStateChanged=False):
                self.items[(tid, eid)] = entity

            def removeNotification(self, tid, eid):
                self.items.pop((tid, eid), None)

        class FakeMVC(object):
            def __init__(self):
                self.model = FakeModel()
                self.forwarded = []

            def getModel(self):
                return self.model

            def handleAction(self, typeID, entityID, action):
                self.forwarded.append((typeID, entityID, action))

        mvc_mod._NotificationMVC = FakeMVC
        mvc_mod.g_instance = FakeMVC()

        dec_mod = types.ModuleType('notification.decorators')

        class FakeDecorator(object):
            def __init__(self, entity_id, entity, settings):
                self.entity_id = entity_id
                self.entity = entity
                self.settings = settings

        dec_mod.MessageDecorator = FakeDecorator

        set_mod = types.ModuleType('notification.settings')

        class BtnState(object):
            HIDDEN = 0
            VISIBLE = 1
            DEFAULT = 2

        class NType(object):
            MESSAGE = 1

        set_mod.NOTIFICATION_BUTTON_STATE = BtnState
        set_mod.NOTIFICATION_TYPE = NType

        messenger_mod = types.ModuleType('messenger')
        template_calls = []

        class FakeMsgTemplates(object):
            def format(self, key, ctx=None):
                template_calls.append((key, ctx))
                return {
                    'type': str('grey'),
                    'linkage': str('ServiceMessagePopUp'),
                    'message': u'<b>%s</b><br/>%s' % (
                        (ctx or {}).get('header', u''),
                        (ctx or {}).get('text', u''),
                    ),
                    'icon': str(''),
                    'defaultIcon': str(''),
                    'bgIcon': str(''),
                    'timestamp': -1,
                    'filters': [],
                }

        class FakeSettings(object):
            msgTemplates = FakeMsgTemplates()

        messenger_mod.g_settings = FakeSettings()

        for name, mod in (
            ('gui', gui_mod),
            ('gui.SystemMessages', sm_mod),
            ('gui.shared', types.ModuleType('gui.shared')),
            ('gui.shared.notifications', notif_cfg),
            ('messenger', messenger_mod),
            ('notification', notif_pkg),
            ('notification.NotificationMVC', mvc_mod),
            ('notification.decorators', dec_mod),
            ('notification.settings', set_mod),
        ):
            sys.modules[name] = mod
        gui_mod.SystemMessages = sm_mod
        notif_pkg.NotificationMVC = mvc_mod
        notif_pkg.decorators = dec_mod
        notif_pkg.settings = set_mod

        import importlib
        import auto_collector.notifications as nm_mod
        nm_mod = importlib.reload(nm_mod) if hasattr(importlib, 'reload') else reload(nm_mod)
        return nm_mod, mvc_mod, sm_mod, template_calls

    def test_hook_intercepts_own_action_and_unhooks_cleanly(self):
        nm_mod, mvc_mod, _sm_mod, template_calls = self._load_manager_with_stubs()
        orig_method = mvc_mod._NotificationMVC.handleAction
        received = []
        active_lang = ['cs']
        mgr = nm_mod.NotificationManager(
            on_action_fn=received.append,
            get_lang=lambda: active_lang[0],
        )
        mgr.install()

        # Own action is intercepted and not forwarded.
        mvc_mod.g_instance.handleAction(1, NOTIFICATION_ENTITY_ID, 'ac:collect:all')
        self.assertEqual(received, [{'type': 'collect_all', 'collector_id': None}])
        self.assertEqual(mvc_mod.g_instance.forwarded, [])

        # Foreign action is passed through unchanged.
        mvc_mod.g_instance.handleAction(1, 55, 'securityLink')
        self.assertEqual(mvc_mod.g_instance.forwarded, [(1, 55, 'securityLink')])

        # Card add + update in place + remove (CZ then EN).
        items = [CollectItem('ho_friends', u'Friends', count=2)]
        self.assertTrue(mgr.show_or_update_interactive(items, is_busy=False))
        self.assertTrue(mvc_mod.g_instance.model.hasNotification(1, NOTIFICATION_ENTITY_ID))
        entity_idle = mvc_mod.g_instance.model.items[(1, NOTIFICATION_ENTITY_ID)]
        self.assertEqual(entity_idle['type'], 'grey')
        self.assertIsInstance(entity_idle['type'], str)
        self.assertEqual(entity_idle['linkage'], 'ServiceMessagePopUp')
        self.assertEqual(len(entity_idle['buttonsLayout']), 2)
        self.assertEqual(entity_idle['buttonsLayout'][0]['label'], u'Sebrat (2)')
        self.assertEqual(entity_idle['buttonsStates']['submit'], 2)
        self.assertEqual(template_calls[0][0], 'InformationHeaderSysMessage')

        active_lang[0] = 'en'
        mgr.show_or_update_interactive(items, is_busy=False)
        entity_en = mvc_mod.g_instance.model.items[(1, NOTIFICATION_ENTITY_ID)]
        self.assertEqual(entity_en['buttonsLayout'][0]['label'], u'Collect (2)')
        self.assertEqual(entity_en['buttonsLayout'][1]['label'], u'Close')

        mgr.show_or_update_interactive(items, is_busy=True)
        entity_busy = mvc_mod.g_instance.model.items[(1, NOTIFICATION_ENTITY_ID)]
        self.assertEqual(entity_busy['buttonsStates']['submit'], 1)
        mgr.remove_interactive()
        self.assertFalse(mvc_mod.g_instance.model.hasNotification(1, NOTIFICATION_ENTITY_ID))

        mgr.uninstall()
        self.assertEqual(mvc_mod._NotificationMVC.handleAction, orig_method)
        self.assertIs(mvc_mod._NotificationMVC.handleAction.im_func, orig_method.im_func)


if __name__ == '__main__':
    unittest.main()
