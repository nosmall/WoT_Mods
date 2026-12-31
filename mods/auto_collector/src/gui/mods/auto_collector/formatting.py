# -*- coding: utf-8 -*-
"""Pure Python 2.7 notification formatting helpers (zero WoT dependencies)."""

from __future__ import unicode_literals

from . import (
    ACTION_COLLECT_ALL,
    ACTION_COLLECT_PREFIX,
    ACTION_DISMISS,
    COLLECTOR_GROUPS,
    MAX_BUTTON_WIDTH,
)
from .i18n import STRINGS, tr


def _to_unicode(value):
    if value is None:
        return u''
    if isinstance(value, unicode):
        return value
    try:
        return str(value).decode('utf-8', 'replace')
    except Exception:
        return unicode(repr(value))


def _escape_html(text):
    u_text = _to_unicode(text)
    return (
        u_text.replace(u'&', u'&amp;')
        .replace(u'<', u'&lt;')
        .replace(u'>', u'&gt;')
        .replace(u'"', u'&quot;')
    )


def _estimate_button_width(label):
    # Notification Center inner content width is ~220px; keep labels compact.
    return max(85, min(MAX_BUTTON_WIDTH, len(label) * 7 + 26))


def short_collector_name(collector_id, fallback_label, lang='en'):
    """Return compact localized collector name from tree.<id>, falling back to label."""
    tree_key = 'tree.' + str(collector_id)
    lang_key = str(lang).strip().lower() if isinstance(lang, basestring) else 'en'
    if tree_key in STRINGS.get(lang_key, {}) or tree_key in STRINGS.get('en', {}):
        return tr(lang, tree_key)
    return _to_unicode(fallback_label)


def build_interactive_message_spec(pending_items, is_busy=False, lang='en'):
    """Build Scaleform MessageDecorator payload dict with max 2 buttons + inline links."""
    items = list(pending_items or [])
    header = tr(lang, 'header.interactive')
    inline_label = tr(lang, 'btn.collect_inline')
    close_label = tr(lang, 'btn.close')
    lines = []
    single_mode = len(items) == 1

    for item in items:
        safe_label = _escape_html(item.label)
        suffix = u' (%d)' % item.count if item.count > 1 else u''
        detail = u' — %s' % _escape_html(item.detail) if item.detail else u''
        if is_busy or single_mode:
            lines.append(u'• %s%s%s' % (safe_label, suffix, detail))
        else:
            href = u'event:%s%s' % (ACTION_COLLECT_PREFIX, _escape_html(item.collector_id))
            lines.append(
                u'• %s%s%s <a href="%s">%s</a>' % (safe_label, suffix, detail, href, inline_label)
            )

    if is_busy:
        lines.append(u'')
        lines.append(u'<i>%s</i>' % _escape_html(tr(lang, 'interactive.busy_note')))

    body = u'<br/>'.join(lines)
    if single_mode:
        single = items[0]
        if is_busy:
            submit_label = tr(lang, 'btn.collecting')
            submit_width = 100
        elif single.count > 1:
            submit_label = tr(lang, 'btn.collect_count', count=single.count)
            submit_width = 105
        else:
            submit_label = tr(lang, 'btn.collect')
            submit_width = 95
        submit_action = ACTION_COLLECT_PREFIX + single.collector_id
    else:
        total = len(items)
        if is_busy:
            submit_label = tr(lang, 'btn.collecting')
            submit_width = 100
        else:
            submit_label = tr(lang, 'btn.collect_all', count=total)
            submit_width = 120
        submit_action = ACTION_COLLECT_ALL

    buttons_layout = [
        {
            'label': submit_label,
            'type': 'submit',
            'action': str(submit_action),
            'width': submit_width,
            'dynamicSizeByText': False,
        },
        {
            'label': close_label,
            'type': 'cancel',
            'action': str(ACTION_DISMISS),
            'width': 85,
            'dynamicSizeByText': False,
        },
    ]
    return {
        'header': header,
        'message': body,
        'buttonsLayout': buttons_layout,
        'is_busy': bool(is_busy),
    }


def build_summary_text(results, lang='en'):
    """Format a compact multi-line summary body with bold headers and em-dash items."""
    ok_lines = []
    err_lines = []
    default_err = tr(lang, 'summary.default_error')
    for res in results:
        if res.status == 'ok':
            fallback_name = short_collector_name(res.collector_id, res.label, lang)
            text = _escape_html(res.summary or fallback_name)
            ok_lines.append(u'• %s' % text)
        elif res.status == 'error':
            short_name = short_collector_name(res.collector_id, res.label, lang)
            err_txt = _escape_html(res.error or default_err)
            err_lines.append(u'• %s — %s' % (_escape_html(short_name), err_txt))

    if not ok_lines and not err_lines:
        return None

    parts = []
    if ok_lines:
        parts.append(u'<b>%s</b>' % _escape_html(tr(lang, 'summary.collected')))
        parts.extend(ok_lines)
    if err_lines:
        parts.append(u'<b>%s</b>' % _escape_html(tr(lang, 'summary.failed')))
        parts.extend(err_lines)
    return u'<br/>'.join(parts)


def _format_startup_item_line(cid, label, mode, is_available, lang, show_inactive):
    """Format one compact tree line using WoT Scaleform-safe bullet U+2022."""
    safe_name = _escape_html(short_collector_name(cid, label, lang))
    if mode == 'off':
        state_txt = _escape_html(tr(lang, 'status.disabled'))
        return u'  <font color="#D9534F">•</font> %s — <font color="#D9534F">%s</font>' % (
            safe_name,
            state_txt,
        )
    if not is_available:
        if not show_inactive:
            return None
        state_txt = _escape_html(tr(lang, 'status.inactive'))
        return u'  <font color="#8C8C8C">• %s — %s</font>' % (safe_name, state_txt)
    if mode == 'notify':
        state_txt = _escape_html(tr(lang, 'status.notify'))
        return u'  <font color="#F2C94C">•</font> %s — <font color="#F2C94C">%s</font>' % (
            safe_name,
            state_txt,
        )
    state_txt = _escape_html(tr(lang, 'status.auto'))
    return u'  <font color="#69B84E">•</font> %s — <font color="#69B84E">%s</font>' % (
        safe_name,
        state_txt,
    )


def build_startup_status_text(collector_statuses, results=None, lang='en', show_inactive=True):
    """Format a grouped expanded-tree startup status card ordered permanent -> seasonal.

    collector_statuses: iterable of (collector_id, label, mode, is_available).
    """
    by_id = {}
    extra_order = []
    known_ids = set()
    for _gk, cids in COLLECTOR_GROUPS:
        for cid in cids:
            known_ids.add(cid)

    for entry in collector_statuses:
        cid = str(entry[0])
        by_id[cid] = entry
        if cid not in known_ids:
            extra_order.append(cid)

    lines = []
    for group_key, cids in COLLECTOR_GROUPS:
        group_lines = []
        for cid in cids:
            entry = by_id.get(cid)
            if entry is None:
                continue
            rendered = _format_startup_item_line(
                entry[0], entry[1], entry[2], entry[3], lang, show_inactive
            )
            if rendered is not None:
                group_lines.append(rendered)
        if group_lines:
            header_txt = _escape_html(tr(lang, 'group.' + group_key))
            lines.append(u'<b>%s</b>' % header_txt)
            lines.extend(group_lines)

    for cid in extra_order:
        entry = by_id[cid]
        rendered = _format_startup_item_line(
            entry[0], entry[1], entry[2], entry[3], lang, show_inactive
        )
        if rendered is not None:
            lines.append(rendered)

    body = u'<br/>'.join(lines)
    if results:
        summary = build_summary_text(results, lang=lang)
        if summary:
            if body:
                body = u'%s<br/><br/>%s' % (body, summary)
            else:
                body = summary
    return body or None


def build_reminders_text(reminder_items, lang='en'):
    """Format a compact read-only reminder notification body without redundant intro."""
    items = list(reminder_items or [])
    if not items:
        return None
    lines = []
    for item in items:
        lines.append(u'• %s' % _escape_html(item.text))
    return u'<br/>'.join(lines)
