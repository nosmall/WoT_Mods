#!/usr/bin/env python3
"""Shared constants and read-only helpers for WoT_Mods build and check tools."""

import json
import os
import re
import stat
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODS_DIR = ROOT / 'mods'
BUILD_DIR = ROOT / 'build'
DIST_DIR = ROOT / 'dist'
LOCAL_CONFIG_PATH = ROOT / 'config.local.json'

DOCKER_IMAGE = 'python:2.7.18-slim'
PY27_MAGIC = b'\x03\xf3\x0d\x0a'
MOD_NAME_RE = re.compile(r'^[a-z][a-z0-9_]{1,48}$')
VERSION_RE = re.compile(r'\b(\d+\.\d+\.\d+\.\d+)\b')


def force_remove_readonly(func, path, _exc_info):
    """shutil.rmtree error handler for read-only Docker bind-mount artifacts."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    except OSError:
        pass
    func(path)


def discover_mods():
    """Return sorted list of mod directory names containing mod_meta.json."""
    if not MODS_DIR.is_dir():
        return []
    return sorted(
        entry.name
        for entry in MODS_DIR.iterdir()
        if entry.is_dir() and (entry / 'mod_meta.json').is_file()
    )


def load_meta(mod_dir):
    """Load and validate required fields from mods/<mod>/mod_meta.json."""
    meta_path = mod_dir / 'mod_meta.json'
    with meta_path.open('r', encoding='utf-8') as handle:
        meta = json.load(handle)
    for key in ('id', 'version', 'name', 'description', 'entry_module'):
        if not meta.get(key):
            raise ValueError(f'Missing required field in {meta_path}: {key}')
    return meta


def read_game_version(wot_dir):
    """Read and parse the x.y.z.w client version from <WOT_DIR>/version.xml."""
    version_xml = Path(wot_dir) / 'version.xml'
    if not version_xml.is_file():
        raise RuntimeError(f'Missing version.xml: {version_xml}')
    tree = ET.parse(version_xml)
    text = (tree.findtext('version') or '').strip()
    match = VERSION_RE.search(text)
    if not match:
        raise RuntimeError(f'Could not parse game version from: {text!r}')
    return match.group(1)
