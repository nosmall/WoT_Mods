#!/usr/bin/env python3
"""Read-only WoT patch compatibility checker for mods under mods/.

Reads <WOT_DIR>/version.xml and <WOT_DIR>/res/packages/scripts.pkg without
modifying the game folder, extracts only the targeted .pyc files into a
temporary directory, and inspects Python 2.7 bytecode symbols and method
signatures inside Docker (python:2.7.18-slim, --network none).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from _common import (
    BUILD_DIR,
    DOCKER_IMAGE,
    LOCAL_CONFIG_PATH,
    MODS_DIR,
    discover_mods,
    force_remove_readonly,
    load_meta,
    read_game_version,
)
from build import sync_root_readme_versions

INSPECTOR_PY27 = r"""
import json, marshal, os, sys, types

with open('/in/manifest.json', 'rb') as fh:
    manifest = json.load(fh)

def collect_names(code, out):
    for n in code.co_names:
        out.add(n)
    for v in code.co_varnames:
        out.add(v)
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            out.add(c.co_name)
            collect_names(c, out)
        elif isinstance(c, basestring):
            out.add(c)

def find_class(code, cls_name):
    for c in code.co_consts:
        if isinstance(c, types.CodeType) and c.co_name == cls_name:
            return c
    return None

def find_method(cls_code, method_name):
    for c in cls_code.co_consts:
        if isinstance(c, types.CodeType) and c.co_name == method_name:
            return c
    return None

results = []
for item in manifest['checks']:
    fname = item['local_file']
    fpath = os.path.join('/in', fname)
    errors = []
    if not os.path.isfile(fpath):
        results.append({'path': item['path'], 'severity': item['severity'], 'feature': item['feature'], 'errors': ['missing in scripts.pkg']})
        continue
    with open(fpath, 'rb') as fh:
        raw = fh.read()
    if raw[:4] != '\x03\xf3\x0d\x0a':
        results.append({'path': item['path'], 'severity': item['severity'], 'feature': item['feature'], 'errors': ['unexpected pyc magic: ' + raw[:4].encode('hex')]})
        continue
    try:
        code = marshal.loads(raw[8:])
    except Exception as exc:
        results.append({'path': item['path'], 'severity': item['severity'], 'feature': item['feature'], 'errors': ['marshal error: ' + str(exc)]})
        continue

    all_names = set()
    collect_names(code, all_names)

    for sym in item.get('symbols', []):
        if sym not in all_names:
            errors.append('missing symbol: ' + sym)

    for cls_name, cls_spec in item.get('classes', {}).items():
        cls_code = find_class(code, cls_name)
        if cls_code is None:
            errors.append('missing class: ' + cls_name)
            continue
        for m_name, expected_args in cls_spec.get('methods', {}).items():
            m_code = find_method(cls_code, m_name)
            if m_code is None:
                errors.append('missing method: %s.%s' % (cls_name, m_name))
                continue
            actual_args = list(m_code.co_varnames[:m_code.co_argcount])
            if expected_args and any(a.startswith('*') for a in expected_args):
                idx = m_code.co_argcount
                if m_code.co_flags & 0x04:
                    actual_args.append('*' + m_code.co_varnames[idx])
                    idx += 1
                if m_code.co_flags & 0x08:
                    actual_args.append('**' + m_code.co_varnames[idx])
            if expected_args and actual_args != list(expected_args):
                errors.append('signature changed: %s.%s expected=%s actual=%s' % (cls_name, m_name, expected_args, actual_args))

    results.append({
        'path': item['path'],
        'severity': item['severity'],
        'feature': item['feature'],
        'errors': errors,
    })

print(json.dumps(results))
"""


def resolve_wot_dir(cli_wot_dir):
    if cli_wot_dir:
        return Path(cli_wot_dir)
    if LOCAL_CONFIG_PATH.is_file():
        with LOCAL_CONFIG_PATH.open('r', encoding='utf-8') as handle:
            cfg = json.load(handle)
        val = cfg.get('wot_dir', '')
        if val and '<CHANGE_ME' not in val:
            return Path(val)
    raise RuntimeError('Specify --wot-dir or set wot_dir in config.local.json.')


class DockerUnavailableError(RuntimeError):
    """Raised when the Docker CLI is missing or the daemon is unreachable."""


_DOCKER_UNAVAILABLE_MARKERS = (
    'cannot connect to the docker daemon',
    'error during connect',
    'open //./pipe/docker',
    'is the docker daemon running',
)


def _is_docker_unavailable_stderr(stderr_text):
    lowered = (stderr_text or '').lower()
    return any(marker in lowered for marker in _DOCKER_UNAVAILABLE_MARKERS)


def _run_docker_inspector(mod_name, mod_tmp):
    cmd = [
        'docker', 'run', '--rm', '--network', 'none',
        '-v', f'{mod_tmp.resolve()}:/in:ro',
        DOCKER_IMAGE,
        'python', '-c', INSPECTOR_PY27,
    ]
    try:
        res = subprocess.run(
            cmd, stdin=subprocess.DEVNULL, check=False, text=True, capture_output=True
        )
    except FileNotFoundError as exc:
        raise DockerUnavailableError('Docker CLI not found in PATH.') from exc
    if res.returncode != 0:
        stderr = (res.stderr or '').strip()
        if _is_docker_unavailable_stderr(stderr):
            raise DockerUnavailableError(f'Docker daemon is unavailable: {stderr}')
        raise RuntimeError(f'[{mod_name}] Docker inspection failed: {stderr}')
    return json.loads(res.stdout)


def _inspect_single_mod(mod_name, pkg_cache, tmp_root):
    mod_dir = MODS_DIR / mod_name
    meta = load_meta(mod_dir)
    verified_ver = meta.get('verified_wot_version', 'unknown')
    checks_path = mod_dir / 'compat_checks.json'
    if not checks_path.is_file():
        return {
            'has_checks': False,
            'verified_wot_version': verified_ver,
            'ok': True,
            'critical_failures': [],
            'feature_warnings': [],
            'checks': [],
            'skipped_optional': [],
        }, meta

    with checks_path.open('r', encoding='utf-8') as handle:
        spec = json.load(handle)

    mod_tmp = tmp_root / mod_name
    if mod_tmp.exists():
        shutil.rmtree(mod_tmp, onerror=force_remove_readonly)
    mod_tmp.mkdir(parents=True)

    manifest_checks = []
    skipped_items = []
    for idx, item in enumerate(spec.get('checks', [])):
        pkg_name = item.get('pkg', 'scripts.pkg')
        optional_pkg = bool(item.get('optional_pkg', False))
        pkg_entry = pkg_cache.get(pkg_name)
        if pkg_entry is None:
            if optional_pkg:
                skipped_items.append(item)
                continue
            raise RuntimeError(f'Missing required package for {mod_name}: {pkg_name}')
        zf, znames = pkg_entry
        rel_path = item['path']
        local_file = f'{idx:02d}__{os.path.basename(rel_path)}'
        entry = dict(item)
        entry['local_file'] = local_file
        manifest_checks.append(entry)
        if rel_path in znames:
            (mod_tmp / local_file).write_bytes(zf.read(rel_path))

    if manifest_checks:
        (mod_tmp / 'manifest.json').write_text(
            json.dumps({'checks': manifest_checks}, indent=2), encoding='utf-8'
        )
        results = _run_docker_inspector(mod_name, mod_tmp)
    else:
        results = []

    critical_failures = []
    feature_warnings = []
    for r in results:
        if r['errors']:
            detail = {
                'feature': r['feature'],
                'path': r['path'],
                'errors': list(r['errors']),
            }
            if r['severity'] == 'critical':
                critical_failures.append(detail)
            else:
                feature_warnings.append(detail)

    return {
        'has_checks': True,
        'verified_wot_version': verified_ver,
        'ok': not critical_failures and not feature_warnings,
        'critical_failures': critical_failures,
        'feature_warnings': feature_warnings,
        'checks': results,
        'skipped_optional': skipped_items,
    }, meta


def _format_mod_compat_report(mod_name, entry, game_version):
    if not entry['has_checks']:
        print(f'==> [{mod_name}] No compat_checks.json found, skipping.')
        return
    results = entry['checks']
    skipped_items = entry['skipped_optional']
    verified_ver = entry['verified_wot_version']
    print(
        f'==> [{mod_name}] Game={game_version} | verified_wot_version={verified_ver} '
        f'| checks={len(results)} | skipped_optional={len(skipped_items)}'
    )
    for r in results:
        if not r['errors']:
            print(f"  [OK]   {r['feature']} ({r['path']})")
        else:
            tag = 'FAIL' if r['severity'] == 'critical' else 'WARN'
            print(f"  [{tag}] {r['feature']} ({r['path']}):")
            for err in r['errors']:
                print(f'         - {err}')
    for s in skipped_items:
        print(f"  [SKIP] {s['feature']} (optional {s.get('pkg')} not installed)")
    if entry['ok'] and verified_ver != game_version:
        print(
            f'  [INFO] API checks passed on WoT {game_version} '
            f'(currently marked verified for {verified_ver}). '
            'Run with --update-verified after a quick in-game test.'
        )


def check_mod_compat(mod_name, pkg_cache, tmp_root, game_version):
    entry, meta = _inspect_single_mod(mod_name, pkg_cache, tmp_root)
    _format_mod_compat_report(mod_name, entry, game_version)
    return entry['ok'], meta


def collect_compat_report(wot_dir, targets=None):
    """Run read-only bytecode compatibility checks and return a structured report."""
    wot_path = Path(wot_dir)
    game_version = read_game_version(wot_path)
    packages_dir = wot_path / 'res' / 'packages'
    scripts_pkg = packages_dir / 'scripts.pkg'
    if not scripts_pkg.is_file():
        raise RuntimeError(f'Missing scripts.pkg: {scripts_pkg}')

    available = discover_mods()
    if targets is None:
        selected = available
    else:
        selected = list(targets)
        for mod_name in selected:
            if mod_name not in available:
                raise RuntimeError(f"Unknown mod '{mod_name}'. Available: {', '.join(available)}")

    needed_pkgs = {'scripts.pkg'}
    for mod_name in selected:
        checks_path = MODS_DIR / mod_name / 'compat_checks.json'
        if checks_path.is_file():
            with checks_path.open('r', encoding='utf-8') as handle:
                spec = json.load(handle)
            for item in spec.get('checks', []):
                needed_pkgs.add(item.get('pkg', 'scripts.pkg'))

    tmp_root = BUILD_DIR / '_compat_tmp'
    opened_zips = []
    pkg_cache = {}
    mods_report = {}
    try:
        for pkg_name in sorted(needed_pkgs):
            pkg_path = packages_dir / pkg_name
            if pkg_path.is_file():
                zf = zipfile.ZipFile(pkg_path, 'r')
                opened_zips.append(zf)
                pkg_cache[pkg_name] = (zf, set(zf.namelist()))
            else:
                pkg_cache[pkg_name] = None
        for mod_name in selected:
            entry, _ = _inspect_single_mod(mod_name, pkg_cache, tmp_root)
            mods_report[mod_name] = entry
    finally:
        for zf in opened_zips:
            zf.close()
        if tmp_root.exists():
            shutil.rmtree(tmp_root, onerror=force_remove_readonly)

    return {'game_version': game_version, 'mods': mods_report}


def update_verified_version(mod_name, game_version):
    meta_path = MODS_DIR / mod_name / 'mod_meta.json'
    with meta_path.open('r', encoding='utf-8') as handle:
        meta = json.load(handle)
    if meta.get('verified_wot_version') != game_version:
        meta['verified_wot_version'] = game_version
        meta_path.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
        print(f'==> [{mod_name}] Updated verified_wot_version -> {game_version}')


def main():
    parser = argparse.ArgumentParser(
        description='Read-only WoT patch compatibility check against scripts.pkg.'
    )
    parser.add_argument('--mod', help='Mod directory name under mods/.')
    parser.add_argument('--all', action='store_true', dest='check_all', help='Check all mods.')
    parser.add_argument('--wot-dir', help='Override WoT installation directory.')
    parser.add_argument(
        '--update-verified',
        action='store_true',
        help='Update verified_wot_version in mod_meta.json (and sync README) when all checks pass.',
    )
    args = parser.parse_args()

    wot_dir = resolve_wot_dir(args.wot_dir)
    available = discover_mods()
    if args.check_all or (not args.mod and len(available) >= 1):
        targets = available
    elif args.mod in available:
        targets = [args.mod]
    else:
        raise RuntimeError(f"Unknown mod '{args.mod}'. Available: {', '.join(available)}")

    report = collect_compat_report(wot_dir, targets=targets)
    game_version = report['game_version']
    overall_ok = True
    for mod_name in targets:
        entry = report['mods'][mod_name]
        _format_mod_compat_report(mod_name, entry, game_version)
        if entry['ok'] and args.update_verified:
            update_verified_version(mod_name, game_version)
        if not entry['ok']:
            overall_ok = False

    if args.update_verified and overall_ok:
        sync_root_readme_versions()

    print(
        '\nNote: static API checks catch Python/module/class/method/signature changes, '
        'not runtime semantics or HTML/JS UI changes — still do a quick in-game check after major patches.'
    )
    if not overall_ok:
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
