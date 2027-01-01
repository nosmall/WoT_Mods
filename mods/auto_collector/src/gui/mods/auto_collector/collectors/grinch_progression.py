# -*- coding: utf-8 -*-
"""Winter Raid (grinch_progression) unlocked step reward collector."""

from __future__ import unicode_literals

import BigWorld
from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector

STEP_DELAY_SEC = 1.0


class GrinchProgressionCollector(BaseCollector):
    """Claims unlocked free progression steps in Winter Raid (Grinch Progression)."""

    collector_id = 'grinch_progression'
    label = u'Winter Raid — progression'
    collect_timeout_sec = 30.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        super(GrinchProgressionCollector, self).__init__(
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
        from grinch_progression.gui.shared.gui_items.processors.processors import (
            OpenStepForChapter,
        )
        from grinch_progression.skeletons.game_controller import (
            IGrinchProgressionController,
        )
        from grinch_progression_common import getAvailableForClaimingSteps

        return (
            IGrinchProgressionController,
            OpenStepForChapter,
            getAvailableForClaimingSteps,
        )

    def is_available(self):
        try:
            ctrl_cls, _, _ = self._import_api()
            ctrl = dependency.instance(ctrl_cls)
            # isEnabled is a @property on GrinchProgressionController.
            return ctrl is not None and bool(ctrl.isEnabled)
        except ImportError:
            return False
        except Exception as exc:
            self._logger('Grinch progression is_available error: %s' % exc)
            return False

    def _find_claimable_steps(self):
        ctrl_cls, _, get_steps_fn = self._import_api()
        ctrl = dependency.instance(ctrl_cls)
        if ctrl is None or not bool(ctrl.isEnabled):
            return []
        active_chapters = ctrl.getActiveChapters()
        if not active_chapters:
            return []
        progression = ctrl.getUserProgression() or {}
        tokens_count = int(ctrl.getPoints() or 0)
        steps_map = get_steps_fn(active_chapters, progression, tokens_count) or {}
        ordered = []
        for chapter_id in sorted(steps_map.keys()):
            for step_id in steps_map[chapter_id]:
                ordered.append((int(chapter_id), int(step_id)))
        return ordered

    def probe(self, callback):
        try:
            steps = self._find_claimable_steps()
        except Exception as exc:
            self._logger('Grinch progression probe error: %s' % exc)
            steps = []
        if not steps:
            callback(None)
            return
        callback(CollectItem(self.collector_id, self.get_label(), count=len(steps)))

    def collect(self, callback):
        self._aborted = False
        try:
            _, proc_cls, _ = self._import_api()
            steps = self._find_claimable_steps()
        except Exception as exc:
            callback(self._error(exc))
            return

        if not steps:
            callback(self._skipped())
            return

        queue = list(steps)
        claimed = []
        errors = []

        def finish_run():
            if claimed and not errors:
                callback(self._ok(self._tr('ok.grinch_all', count=len(claimed))))
            elif claimed and errors:
                callback(
                    self._ok(
                        self._tr(
                            'ok.grinch_partial',
                            ok=len(claimed),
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
            self._delay_cb_id = BigWorld.callback(STEP_DELAY_SEC, open_next)

        @adisp_process
        def open_next():
            self._delay_cb_id = None
            if self._aborted or not queue:
                finish_run()
                return
            chapter_id, step_id = queue.pop(0)
            try:
                result = yield proc_cls(int(chapter_id), int(step_id)).request()
                if result is not None and getattr(result, 'success', False):
                    claimed.append((chapter_id, step_id))
                else:
                    msg = (
                        getattr(result, 'userMsg', u'')
                        if result is not None
                        else self._tr('err.empty_response')
                    )
                    err_txt = self._tr(
                        'err.grinch_step',
                        chapter=chapter_id,
                        step=step_id,
                        msg=msg or self._tr('err.unknown'),
                    )
                    self._logger('Grinch progression step failed: %s' % err_txt)
                    errors.append(err_txt)
            except Exception as exc:
                err_txt = self._tr(
                    'err.grinch_step',
                    chapter=chapter_id,
                    step=step_id,
                    msg=exc,
                )
                self._logger('Grinch progression step exception: %s' % err_txt)
                errors.append(err_txt)

            if queue:
                schedule_next()
            else:
                finish_run()

        open_next()
