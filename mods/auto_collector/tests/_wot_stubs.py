# -*- coding: utf-8 -*-
"""Shared idempotent WoT module stubs for order-independent Python 2.7 unit tests."""

import sys
import types


def ensure_wot_stubs():
    """Ensure adisp, BigWorld, helpers.dependency, and helpers.time_utils exist.

    Reuses already-registered module objects so every imported collector module
    and every test suite shares the exact same dependency registry and BigWorld
    callback table regardless of unittest discovery order.
    """
    adisp_mod = sys.modules.get('adisp')
    if adisp_mod is None:
        adisp_mod = types.ModuleType('adisp')

        def adisp_process(func):
            def wrapper(*args, **kwargs):
                gen = func(*args, **kwargs)
                if not hasattr(gen, 'next'):
                    return gen
                val = None
                while True:
                    try:
                        yielded = gen.send(val)
                        val = yielded() if callable(yielded) else yielded
                    except StopIteration:
                        break
            return wrapper

        adisp_mod.adisp_process = adisp_process
        sys.modules['adisp'] = adisp_mod

    bw_mod = sys.modules.get('BigWorld')
    if bw_mod is None:
        bw_mod = types.ModuleType('BigWorld')
        bw_mod._next_id = 1
        bw_mod._scheduled = {}

        def fake_callback(delay, fn):
            cb_id = bw_mod._next_id
            bw_mod._next_id += 1
            bw_mod._scheduled[cb_id] = (delay, fn)
            return cb_id

        def fake_cancel(cb_id):
            bw_mod._scheduled.pop(cb_id, None)

        bw_mod.callback = fake_callback
        bw_mod.cancelCallback = fake_cancel
        sys.modules['BigWorld'] = bw_mod

    helpers_mod = sys.modules.get('helpers')
    if helpers_mod is None:
        helpers_mod = types.ModuleType('helpers')
        helpers_mod.__path__ = []
        sys.modules['helpers'] = helpers_mod
    elif not hasattr(helpers_mod, '__path__'):
        helpers_mod.__path__ = []

    dep_mod = sys.modules.get('helpers.dependency')
    if dep_mod is None:
        dep_mod = types.ModuleType('helpers.dependency')
        dep_mod._registry = {}
        dep_mod.instance = lambda cls: dep_mod._registry.get(cls)
        sys.modules['helpers.dependency'] = dep_mod
    elif not hasattr(dep_mod, '_registry'):
        dep_mod._registry = {}
        dep_mod.instance = lambda cls: dep_mod._registry.get(cls)
    helpers_mod.dependency = dep_mod

    tu_mod = sys.modules.get('helpers.time_utils')
    if tu_mod is None:
        tu_mod = types.ModuleType('helpers.time_utils')
        tu_mod.getServerUTCTime = lambda: 1000
        sys.modules['helpers.time_utils'] = tu_mod
    elif not hasattr(tu_mod, 'getServerUTCTime'):
        tu_mod.getServerUTCTime = lambda: 1000
    helpers_mod.time_utils = tu_mod

    return bw_mod, dep_mod, tu_mod
