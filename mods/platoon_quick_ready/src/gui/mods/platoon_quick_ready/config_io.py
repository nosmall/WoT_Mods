# -*- coding: utf-8 -*-
"""Safe UTF-8 JSON configuration loader/writer with non-destructive migration."""

import io
import json
import os

from . import DEFAULT_CONFIG
from .core import merge_and_validate_config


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


def load_config(path, logger=None):
    """Load, validate, and migrate config JSON while preserving user values."""
    if not os.path.isfile(path):
        defaults = merge_and_validate_config({})
        try:
            write_config(path, DEFAULT_CONFIG)
            if logger is not None:
                logger('Created default config: %s' % path)
        except Exception as exc:
            if logger is not None:
                logger('Could not write default config (%s): %s' % (path, exc))
        return defaults

    try:
        with io.open(path, 'r', encoding='utf-8') as handle:
            raw = json.load(handle)
    except Exception as exc:
        if logger is not None:
            logger('Invalid config (%s), using defaults: %s' % (path, exc))
        return merge_and_validate_config({})

    merged = merge_and_validate_config(raw)
    if isinstance(raw, dict) and raw != merged:
        try:
            write_config(path, merged)
            if logger is not None:
                logger('Migrated config with new options/comments: %s' % path)
        except Exception as exc:
            if logger is not None:
                logger('Could not update config (%s): %s' % (path, exc))
    return merged
