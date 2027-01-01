#!/usr/bin/env python3
"""Read-only status checker for WoT_Mods to save AI tokens.

Checks installed WoT version, optional Docker bytecode API compatibility,
Git diff/version bumps, config_schema.json/README sync, published GitHub
Release manifest, upstream menu dependencies, and game.log mod errors.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from _common import (
    LOCAL_CONFIG_PATH,
    MODS_DIR,
    discover_mods,
    load_meta,
    read_game_version,
)
from _manifest import MANAGER_META_PATH, load_manager_meta, validate_mod_config_schemas
from _status_core import (
    evaluate_status,
    format_ai_brief,
    format_human_report,
    parse_repo_slug_from_remote,
    scan_game_log_lines,
)
from bump_version import (
    CODE_SUBDIRS,
    MANAGER_CODE_PATHS,
    check_manager_winres_sync,
    check_readme_sync,
    find_latest_release_tag,
    load_manager_meta_at_ref,
    load_meta_at_ref,
    run_git,
)
from check_compat import DockerUnavailableError, collect_compat_report, resolve_wot_dir
from package_release import (
    ALLOWED_DOWNLOAD_HOSTS,
    GITHUB_API_BASE,
    github_headers,
    load_deps_config,
)

NETWORK_TIMEOUT_SEC = 10
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_GAME_LOG_BYTES = 5 * 1024 * 1024
WOTMOD_FILE_RE = re.compile(r'^(.+)_(\d+\.\d+\.\d+)\.wotmod$')


def _configure_utf8_stdout():
    reconfigure = getattr(sys.stdout, 'reconfigure', None)
    if callable(reconfigure):
        try:
            reconfigure(encoding='utf-8', errors='replace')
        except (OSError, ValueError):
            pass


def _read_local_config_wot_version():
    if not LOCAL_CONFIG_PATH.is_file():
        return ''
    try:
        data = json.loads(LOCAL_CONFIG_PATH.read_text(encoding='utf-8'))
        return str(data.get('wot_version') or '').strip()
    except (OSError, ValueError):
        return ''


def _fetch_json_short(url):
    req = urllib.request.Request(url, headers=github_headers())
    try:
        with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT_SEC) as resp:
            raw = resp.read(MAX_MANIFEST_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'HTTP {exc.code} for {url}') from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f'network error: {exc.reason}') from exc
    if not raw or len(raw) > MAX_MANIFEST_BYTES:
        raise RuntimeError(f'unexpected response size ({len(raw)} bytes)')
    return json.loads(raw.decode('utf-8'))


def _fetch_manifest_json(url):
    if not any(url.startswith(prefix) for prefix in ALLOWED_DOWNLOAD_HOSTS):
        raise RuntimeError(f'untrusted manifest host: {url}')
    req = urllib.request.Request(url, headers=github_headers(accept='application/octet-stream'))
    try:
        with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT_SEC) as resp:
            raw = resp.read(MAX_MANIFEST_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'HTTP {exc.code} downloading manifest.json') from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f'network error downloading manifest.json: {exc.reason}') from exc
    if not raw or len(raw) > MAX_MANIFEST_BYTES:
        raise RuntimeError(f'unexpected manifest size ({len(raw)} bytes)')
    return json.loads(raw.decode('utf-8'))


def collect_game_info(cli_wot_dir):
    config_wot_ver = _read_local_config_wot_version()
    info = {
        'available': False,
        'wot_dir_configured': False,
        'wot_dir': None,
        'game_version': None,
        'config_wot_version': config_wot_ver,
        'installed_wotmods': {},
        'error': None,
    }
    try:
        wot_dir = resolve_wot_dir(cli_wot_dir)
    except RuntimeError as exc:
        info['error'] = str(exc)
        return info

    info['wot_dir_configured'] = True
    info['wot_dir'] = wot_dir
    if not wot_dir.is_dir():
        info['error'] = f'WOT_DIR neexistuje: {wot_dir}'
        return info

    try:
        game_ver = read_game_version(wot_dir)
    except Exception as exc:
        info['error'] = str(exc)
        return info

    info['available'] = True
    info['game_version'] = game_ver

    mods_folder = wot_dir / 'mods' / game_ver
    installed = {}
    if mods_folder.is_dir():
        for entry in mods_folder.iterdir():
            if not entry.is_file() or not entry.name.startswith('nosmall.'):
                continue
            match = WOTMOD_FILE_RE.match(entry.name)
            if not match:
                continue
            mod_id, mod_ver = match.group(1), match.group(2)
            installed.setdefault(mod_id, []).append(mod_ver)
    for mod_id in installed:
        installed[mod_id].sort()
    info['installed_wotmods'] = installed
    return info


def collect_compat_info(game_info, targets, skip_docker):
    if skip_docker:
        return {'status': 'skipped', 'reason': '--fast', 'mods': {}}
    if not game_info.get('available'):
        return {'status': 'skipped', 'reason': 'hra nedetekovana', 'mods': {}}
    wot_dir = game_info['wot_dir']
    try:
        report = collect_compat_report(wot_dir, targets=targets)
    except DockerUnavailableError:
        return {'status': 'skipped', 'reason': 'Docker nebezi nebo neni dostupny', 'mods': {}}
    except Exception as exc:
        return {'status': 'skipped', 'reason': f'chyba compat kontroly: {exc}', 'mods': {}}

    any_failed = any(not entry['ok'] for entry in report['mods'].values())
    return {
        'status': 'failed' if any_failed else 'ok',
        'reason': '',
        'mods': report['mods'],
    }


def _git_diff_names(base_ref, paths):
    if not base_ref or not paths:
        return []
    res = run_git(['diff', '--name-only', base_ref, '--', *paths])
    if res.returncode != 0:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def collect_repo_info(targets, base_ref_override, repo_override, game_info):
    base_tag = base_ref_override.strip() or find_latest_release_tag()
    branch_res = run_git(['rev-parse', '--abbrev-ref', 'HEAD'])
    branch = branch_res.stdout.strip() if branch_res.returncode == 0 else ''
    remote_res = run_git(['remote', 'get-url', 'origin'])
    remote_url = remote_res.stdout.strip() if remote_res.returncode == 0 else ''
    repo_slug = repo_override.strip() or parse_repo_slug_from_remote(remote_url)

    commits_since = 0
    if base_tag:
        cnt_res = run_git(['rev-list', '--count', f'{base_tag}..HEAD'])
        if cnt_res.returncode == 0 and cnt_res.stdout.strip().isdigit():
            commits_since = int(cnt_res.stdout.strip())

    status_res = run_git(['status', '--porcelain'])
    dirty_files = [line.strip() for line in status_res.stdout.splitlines() if line.strip()] if status_res.returncode == 0 else []

    installed_map = game_info.get('installed_wotmods') or {}
    meta_errors = []
    mod_records = []
    for mod_name in targets:
        mod_dir = MODS_DIR / mod_name
        try:
            meta = load_meta(mod_dir)
        except Exception as exc:
            meta_errors.append(f'[{mod_name}] {exc}')
            continue
        old_meta = load_meta_at_ref(base_tag, mod_name) if base_tag else None
        is_new = bool(base_tag and old_meta is None)
        base_ver = str(old_meta.get('version')) if isinstance(old_meta, dict) and old_meta.get('version') else None
        code_paths = [f'mods/{mod_name}/{sub}' for sub in CODE_SUBDIRS]
        changed_code = _git_diff_names(base_tag, code_paths) if not is_new else []
        changed_schema = bool(_git_diff_names(base_tag, [f'mods/{mod_name}/config_schema.json'])) if not is_new else False
        mod_id = str(meta['id'])
        mod_records.append({
            'name': mod_name,
            'id': mod_id,
            'version': str(meta['version']),
            'verified_wot_version': str(meta.get('verified_wot_version') or ''),
            'base_version': base_ver,
            'changed_code_files': changed_code,
            'changed_schema': changed_schema,
            'deployed_versions': list(installed_map.get(mod_id) or []),
            'is_new': is_new,
        })

    manager_info = {'present': False}
    if MANAGER_META_PATH.is_file():
        try:
            mgr_meta = load_manager_meta()
            old_mgr = load_manager_meta_at_ref(base_tag) if base_tag else None
            mgr_new = bool(base_tag and old_mgr is None)
            mgr_base_ver = str(old_mgr.get('version')) if isinstance(old_mgr, dict) and old_mgr.get('version') else None
            mgr_changed = _git_diff_names(base_tag, list(MANAGER_CODE_PATHS)) if not mgr_new else []
            winres_errs = check_manager_winres_sync(str(mgr_meta['version']))
            manager_info = {
                'present': True,
                'version': str(mgr_meta['version']),
                'base_version': mgr_base_ver,
                'changed_files': mgr_changed,
                'winres_errors': winres_errs,
                'is_new': mgr_new,
            }
        except Exception as exc:
            manager_info = {
                'present': True,
                'version': '',
                'base_version': None,
                'changed_files': [],
                'winres_errors': [f'[manager] {exc}'],
                'is_new': False,
            }

    extras_info = []
    try:
        deps_cfg = load_deps_config()
    except Exception:
        deps_cfg = {}
    antispy_cfg = deps_cfg.get('wot_antispy') or {}
    antispy_src = str(antispy_cfg.get('src_dir') or '').strip()
    if antispy_src:
        extras_info.append({
            'name': 'wot_antispy',
            'changed_files': _git_diff_names(base_tag, [antispy_src]),
        })

    readme_errors = check_readme_sync()
    schema_errors = validate_mod_config_schemas()

    return {
        'git': {
            'base_tag': base_tag,
            'commits_since_tag': commits_since,
            'dirty_files': dirty_files,
            'branch': branch,
            'repo_slug': repo_slug,
        },
        'mods': mod_records,
        'manager': manager_info,
        'extras': extras_info,
        'metadata_errors': {
            'readme_errors': readme_errors,
            'schema_errors': schema_errors,
            'meta_errors': meta_errors,
        },
        'deps_cfg': deps_cfg,
    }


def _match_published_menu_pkg(packages, repo, prefix):
    for pkg in packages:
        if pkg.get('repo') == repo and str(pkg.get('filename') or '').startswith(prefix):
            return pkg
    return None


def collect_network_info(repo_slug, deps_cfg, offline):
    if offline:
        return (
            {'checked': False, 'error': None, 'manifest_loaded': False},
            {'checked': False, 'error': None, 'items': []},
        )

    github_info = {
        'checked': True,
        'error': None,
        'latest_tag': '',
        'latest_published_at': '',
        'manifest_loaded': False,
        'manifest_mods': {},
        'manifest_manager_version': '',
        'manifest_menu_packages': [],
    }
    try:
        rel = _fetch_json_short(f'{GITHUB_API_BASE}/{repo_slug}/releases/latest')
        github_info['latest_tag'] = str(rel.get('tag_name') or '')
        github_info['latest_published_at'] = str(rel.get('published_at') or '')
        assets = rel.get('assets') or []
        manifest_asset = next((a for a in assets if a.get('name') == 'manifest.json'), None)
        if manifest_asset and manifest_asset.get('browser_download_url'):
            manifest = _fetch_manifest_json(str(manifest_asset['browser_download_url']))
            github_info['manifest_loaded'] = True
            for mod_entry in manifest.get('mods') or []:
                slug = str(mod_entry.get('slug') or '').strip()
                if slug:
                    github_info['manifest_mods'][slug] = mod_entry
            mgr_entry = manifest.get('manager') or {}
            github_info['manifest_manager_version'] = str(mgr_entry.get('version') or '')
            menu_bundle = manifest.get('menu_bundle') or {}
            github_info['manifest_menu_packages'] = list(menu_bundle.get('packages') or [])
    except Exception as exc:
        github_info['error'] = str(exc)

    upstream_info = {'checked': True, 'error': None, 'items': []}
    published_pkgs = github_info['manifest_menu_packages']
    errors = []
    for dep in deps_cfg.get('menu_dependencies') or []:
        repo = str(dep.get('repo') or '').strip()
        cfg_tag = str(dep.get('release_tag') or 'latest').strip()
        dep_name = str(dep.get('name') or repo)
        if not repo:
            continue
        url = (
            f'{GITHUB_API_BASE}/{repo}/releases/latest'
            if cfg_tag == 'latest'
            else f'{GITHUB_API_BASE}/{repo}/releases/tags/{cfg_tag}'
        )
        try:
            rel = _fetch_json_short(url)
            latest_tag = str(rel.get('tag_name') or cfg_tag)
            assets = rel.get('assets') or []
            for prefix in dep.get('asset_prefixes') or []:
                match = next(
                    (
                        a for a in assets
                        if str(a.get('name', '')).startswith(prefix)
                        and str(a.get('name', '')).endswith('.wotmod')
                    ),
                    None,
                )
                latest_asset = str(match.get('name')) if match else ''
                pub_pkg = _match_published_menu_pkg(published_pkgs, repo, prefix)
                pub_tag = str(pub_pkg.get('tag') or '') if pub_pkg else ''
                pub_asset = str(pub_pkg.get('filename') or '') if pub_pkg else ''
                outdated = bool(
                    github_info['manifest_loaded']
                    and (
                        (latest_tag and pub_tag and latest_tag != pub_tag)
                        or (latest_asset and pub_asset and latest_asset != pub_asset)
                        or (latest_asset and not pub_pkg)
                    )
                )
                upstream_info['items'].append({
                    'name': f'{dep_name} ({prefix.rstrip("_")})',
                    'repo': repo,
                    'configured_tag': cfg_tag,
                    'latest_tag': latest_tag,
                    'latest_asset': latest_asset,
                    'published_tag': pub_tag,
                    'published_asset': pub_asset,
                    'outdated': outdated,
                })
        except Exception as exc:
            errors.append(f'{dep_name}: {exc}')
    if errors:
        upstream_info['error'] = '; '.join(errors)

    return github_info, upstream_info


def _build_mod_markers(mod_records):
    markers = []
    for mod in mod_records:
        name = mod['name']
        mod_id = mod.get('id') or ''
        pascal = ''.join(part.capitalize() for part in name.split('_'))
        for token in (pascal, mod_id, f'mod_{name}', name):
            if token and token not in markers:
                markers.append(token)
    return markers


def collect_game_log_info(game_info, mod_records, no_log):
    if no_log or not game_info.get('available') or game_info.get('wot_dir') is None:
        return {'checked': False, 'path_found': False, 'issues': [], 'error': None}
    log_path = Path(game_info['wot_dir']) / 'game.log'
    if not log_path.is_file():
        return {'checked': True, 'path_found': False, 'issues': [], 'error': None}
    try:
        size = log_path.stat().st_size
        with log_path.open('rb') as handle:
            if size > MAX_GAME_LOG_BYTES:
                handle.seek(size - MAX_GAME_LOG_BYTES)
                handle.readline()
            data = handle.read()
        lines = data.decode('utf-8', errors='replace').splitlines()
        scanned = scan_game_log_lines(lines, _build_mod_markers(mod_records))
        return {
            'checked': True,
            'path_found': True,
            'client_version': scanned['client_version'],
            'issues': scanned['issues'],
            'error': None,
        }
    except OSError as exc:
        return {'checked': True, 'path_found': True, 'issues': [], 'error': str(exc)}


def _json_safe(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def main():
    _configure_utf8_stdout()
    parser = argparse.ArgumentParser(
        description='Read-only status check for WoT_Mods (saves AI tokens).'
    )
    parser.add_argument('--mod', help='Limit check to a single mod directory name.')
    parser.add_argument('--wot-dir', help='Override WoT installation directory.')
    parser.add_argument('--fast', action='store_true', help='Skip Docker bytecode compatibility check.')
    parser.add_argument('--no-docker', action='store_true', dest='fast', help='Alias for --fast.')
    parser.add_argument('--offline', action='store_true', help='Skip GitHub Release and upstream menu checks.')
    parser.add_argument('--no-log', action='store_true', help='Skip scanning <WOT_DIR>/game.log.')
    parser.add_argument('--json', action='store_true', dest='as_json', help='Print structured JSON report.')
    parser.add_argument('--ai-brief', action='store_true', help='Print compact problem-only brief for AI prompts.')
    parser.add_argument('--base-ref', default='', help='Override base Git tag/ref.')
    parser.add_argument('--repo', default='', help='Override GitHub owner/repo slug.')
    args = parser.parse_args()

    available = discover_mods()
    if args.mod:
        if args.mod not in available:
            raise RuntimeError(f"Unknown mod '{args.mod}'. Available: {', '.join(available)}")
        targets = [args.mod]
    else:
        targets = available

    game_info = collect_game_info(args.wot_dir)
    compat_info = collect_compat_info(game_info, targets, skip_docker=args.fast)
    repo_info = collect_repo_info(targets, args.base_ref, args.repo, game_info)
    github_info, upstream_info = collect_network_info(
        repo_info['git']['repo_slug'],
        repo_info['deps_cfg'],
        offline=args.offline,
    )
    game_log_info = collect_game_log_info(game_info, repo_info['mods'], no_log=args.no_log)

    snapshot = {
        'game': game_info,
        'compat': compat_info,
        'git': repo_info['git'],
        'mods': repo_info['mods'],
        'manager': repo_info['manager'],
        'extras': repo_info['extras'],
        'metadata_errors': repo_info['metadata_errors'],
        'github': github_info,
        'upstream_deps': upstream_info,
        'game_log': game_log_info,
    }
    evaluation = evaluate_status(snapshot)

    if args.as_json:
        print(json.dumps(_json_safe(evaluation), indent=2, ensure_ascii=False))
    elif args.ai_brief:
        print(format_ai_brief(evaluation))
    else:
        print(format_human_report(evaluation))

    sys.exit(evaluation['exit_code'])


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
