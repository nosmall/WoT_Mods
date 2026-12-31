# -*- coding: utf-8 -*-
"""World of Tanks mod loader entry point (mod_*.pyc)."""

import traceback

from gui.mods.auto_collector import safe_log
from gui.mods.auto_collector.controller import AutoCollectorController

_controller = None


def init():
    global _controller
    if _controller is not None:
        return
    try:
        _controller = AutoCollectorController()
        _controller.start()
    except Exception:
        safe_log('Failed to initialize:\n%s' % traceback.format_exc())
        _controller = None


def fini():
    global _controller
    if _controller is None:
        return
    try:
        _controller.stop()
    except Exception:
        safe_log('Failed to finalize:\n%s' % traceback.format_exc())
    finally:
        _controller = None
