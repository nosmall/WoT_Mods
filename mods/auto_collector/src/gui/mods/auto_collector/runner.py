# -*- coding: utf-8 -*-
"""Sequential callback queue runner with watchdog timeouts and clean cancel."""

import traceback


class SequentialRunner(object):
    """Runs asynchronous tasks one at a time using injected timer functions."""

    def __init__(self, schedule_fn, cancel_fn, logger=None, debug_logger=None):
        self._schedule = schedule_fn
        self._cancel = cancel_fn
        self._logger = logger or (lambda msg: None)
        self._debug = debug_logger or (lambda msg: None)
        self._queue = []
        self._results = []
        self._step_delay_sec = 1.0
        self._on_done = None
        self._active = False
        self._token = 0
        self._next_cb_id = None
        self._timeout_cb_id = None

    @property
    def is_running(self):
        return self._active

    def start(self, tasks, step_delay_sec, on_done):
        """Start running tasks sequentially.

        Each task is a tuple: (name, timeout_sec, run_fn)
        where run_fn(finish_cb) invokes finish_cb(result) exactly once.
        """
        if self._active:
            return False
        self._queue = list(tasks)
        self._results = []
        self._step_delay_sec = max(0.1, float(step_delay_sec))
        self._on_done = on_done
        self._active = True
        self._token += 1
        self._run_next(self._token)
        return True

    def cancel_all(self):
        """Cancel queued tasks and pending callbacks cleanly."""
        self._token += 1
        self._queue = []
        self._clear_timers()
        self._active = False
        self._on_done = None
        self._results = []

    def _clear_timers(self):
        for attr in ('_next_cb_id', '_timeout_cb_id'):
            cb_id = getattr(self, attr)
            if cb_id is not None:
                setattr(self, attr, None)
                try:
                    self._cancel(cb_id)
                except Exception:
                    pass

    def _run_next(self, token):
        if token != self._token or not self._active:
            return
        self._next_cb_id = None
        if not self._queue:
            results = list(self._results)
            on_done = self._on_done
            self._active = False
            self._on_done = None
            self._results = []
            if on_done is not None:
                try:
                    on_done(results)
                except Exception:
                    self._logger('Runner on_done error:\n%s' % traceback.format_exc())
            return

        name, timeout_sec, run_fn, timeout_result_fn = self._queue.pop(0)
        finished = [False]

        def finish_once(result):
            if finished[0] or token != self._token:
                return
            finished[0] = True
            if self._timeout_cb_id is not None:
                cb_id = self._timeout_cb_id
                self._timeout_cb_id = None
                try:
                    self._cancel(cb_id)
                except Exception:
                    pass
            if result is not None:
                self._results.append(result)
            if self._queue:
                self._debug(
                    'Task %s finished, waiting %.2fs before next'
                    % (name, self._step_delay_sec)
                )
                self._next_cb_id = self._schedule(
                    self._step_delay_sec, lambda: self._run_next(token)
                )
            else:
                self._run_next(token)

        def on_timeout():
            self._timeout_cb_id = None
            if finished[0] or token != self._token:
                return
            self._logger('Task %s timed out after %.1fs' % (name, float(timeout_sec)))
            timeout_res = timeout_result_fn() if timeout_result_fn is not None else None
            finish_once(timeout_res)

        if timeout_sec and timeout_sec > 0:
            self._timeout_cb_id = self._schedule(float(timeout_sec), on_timeout)

        try:
            run_fn(finish_once)
        except Exception as exc:
            self._logger('Task %s raised exception: %s\n%s' % (name, exc, traceback.format_exc()))
            timeout_res = timeout_result_fn(exc) if timeout_result_fn is not None else None
            finish_once(timeout_res)
