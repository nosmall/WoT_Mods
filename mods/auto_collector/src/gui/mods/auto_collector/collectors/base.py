# -*- coding: utf-8 -*-
"""Base collector interface and safe helper utilities."""

from __future__ import unicode_literals

from ..core import CollectResult
from ..i18n import format_error_count, tr


class BaseCollector(object):
    """Contract implemented by every isolated reward collector module."""

    collector_id = ''
    label = u''
    probe_timeout_sec = 8.0
    collect_timeout_sec = 15.0

    def __init__(
        self,
        get_config=None,
        get_lang=None,
        safety_check=None,
        logger=None,
        debug_logger=None,
    ):
        self._get_config = get_config or (lambda: {})
        self._get_lang = get_lang or (lambda: 'en')
        self._safety_check = safety_check or (lambda: True)
        self._logger = logger or (lambda msg: None)
        self._debug = debug_logger or (lambda msg: None)

    def _tr(self, key, **kwargs):
        return tr(self._get_lang(), key, **kwargs)

    def _fmt_err_count(self, count):
        return format_error_count(self._get_lang(), count)

    def get_label(self):
        return self._tr('label.' + self.collector_id) if self.collector_id else self.label

    def get_collect_timeout(self, item=None):
        """Return collect timeout in seconds; subclasses may scale with item.count."""
        return self.collect_timeout_sec

    def is_available(self):
        return False

    def probe(self, callback):
        callback(None)

    def collect(self, callback):
        callback(CollectResult(self.collector_id, self.get_label(), 'skipped'))

    def cleanup(self):
        pass

    def _ok(self, summary=u''):
        return CollectResult(
            self.collector_id,
            self.get_label(),
            'ok',
            summary=summary or self.get_label(),
        )

    def _skipped(self):
        return CollectResult(self.collector_id, self.get_label(), 'skipped')

    def _error(self, msg):
        if msg is None:
            text = self._tr('summary.default_error')
        elif isinstance(msg, unicode):
            text = msg
        else:
            try:
                text = str(msg).decode('utf-8', 'replace')
            except Exception:
                text = unicode(repr(msg))
        return CollectResult(self.collector_id, self.get_label(), 'error', error=text)
