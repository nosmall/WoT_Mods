# -*- coding: utf-8 -*-
"""World of Tanks mod loader entry point (mod_*.pyc)."""

import traceback

from gui.mods.platoon_quick_ready import LOG_PREFIX
from gui.mods.platoon_quick_ready.controller import PlatoonQuickReadyController

_controller = None


def init():
    global _controller
    if _controller is not None:
        return
    try:
        _controller = PlatoonQuickReadyController()
        _controller.start()
    except Exception:
        print('%s Failed to initialize:\n%s' % (LOG_PREFIX, traceback.format_exc()))
        _controller = None


def fini():
    global _controller
    if _controller is None:
        return
    try:
        _controller.stop()
    except Exception:
        print('%s Failed to finalize:\n%s' % (LOG_PREFIX, traceback.format_exc()))
    finally:
        _controller = None
