# -*- coding: utf-8 -*-
"""Safe UTF-8 JSON configuration loader/writer with AppData storage and migration."""

import io
import json
import os

from . import CONFIG_SUBPATH, DEFAULT_CONFIG, LEGACY_CONFIG_PATH
from .core import merge_and_validate_config


def _decode_path(raw_path):
    if isinstance(raw_path, unicode):
        return raw_path
    if not isinstance(raw_path, str):
        return None
    for enc in ('utf-8', 'mbcs'):
        try:
            return raw_path.decode(enc)
        except Exception:
            pass
    return raw_path.decode('utf-8', 'replace')


def resolve_config_path(prefs_path_fn=None, fallback_path=LEGACY_CONFIG_PATH):
    """Resolve persistent config.json path under WoT preferences dir (%APPDATA%).

    Falls back to fallback_path if BigWorld.wg_getPreferencesFilePath is unavailable.
    """
    if prefs_path_fn is None:
        try:
            import BigWorld
            prefs_path_fn = getattr(BigWorld, 'wg_getPreferencesFilePath', None)
        except Exception:
            prefs_path_fn = None

    if callable(prefs_path_fn):
        try:
            raw_prefs = prefs_path_fn()
            prefs_u = _decode_path(raw_prefs)
            if prefs_u:
                base_dir = os.path.dirname(prefs_u)
                if base_dir:
                    return os.path.join(base_dir, *CONFIG_SUBPATH)
        except Exception:
            pass
    return fallback_path


def write_config(path, data):
    """Write readable UTF-8 JSON configuration file."""
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + u'\n'
    if isinstance(text, str):
        text = text.decode('utf-8')
    with io.open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def load_config(path, logger=None, legacy_path=None):
    """Load, validate, and migrate config JSON while preserving user values."""
    if not os.path.isfile(path):
        if legacy_path and legacy_path != path and os.path.isfile(legacy_path):
            try:
                with io.open(legacy_path, 'r', encoding='utf-8') as handle:
                    legacy_raw = json.load(handle)
                migrated = merge_and_validate_config(legacy_raw)
                try:
                    write_config(path, migrated)
                    if logger is not None:
                        logger(u'Migrated config from legacy path %s -> %s' % (legacy_path, path))
                except Exception as exc:
                    if logger is not None:
                        logger(u'Could not save migrated config (%s): %s' % (path, exc))
                return migrated
            except Exception as exc:
                if logger is not None:
                    logger(u'Invalid legacy config (%s), creating defaults: %s' % (legacy_path, exc))

        defaults = merge_and_validate_config({})
        try:
            write_config(path, DEFAULT_CONFIG)
            if logger is not None:
                logger(u'Created default config: %s' % path)
        except Exception as exc:
            if logger is not None:
                logger(u'Could not write default config (%s): %s' % (path, exc))
        return defaults

    try:
        with io.open(path, 'r', encoding='utf-8') as handle:
            raw = json.load(handle)
    except Exception as exc:
        if logger is not None:
            logger(u'Invalid config (%s), using defaults: %s' % (path, exc))
        return merge_and_validate_config({})

    merged = merge_and_validate_config(raw)
    if isinstance(raw, dict) and raw != merged:
        try:
            write_config(path, merged)
            if logger is not None:
                logger(u'Migrated config with new options/comments: %s' % path)
        except Exception as exc:
            if logger is not None:
                logger(u'Could not update config (%s): %s' % (path, exc))
    return merged
