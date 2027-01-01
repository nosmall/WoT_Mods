#!/usr/bin/env python3
"""Zero-dependency GitHub Release packager for WoT_Mods.

Packages built .wotmod archives (standalone + bundled with optional in-game menu
dependencies fetched from official upstream GitHub Releases), builds the clean
WoT_AntiSpy.zip extra, generates SHA256SUMS.txt, and renders bilingual CZ/EN
GitHub Release Notes.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from _common import DIST_DIR, MODS_DIR, ROOT, discover_mods, load_meta
from _manifest import (
    MENU_BUNDLE_ZIP_NAME,
    build_manifest_dict,
    load_manager_meta,
    sha256_file,
    verify_pe_executable,
    write_manager_zip,
    write_manifest,
    write_menu_dependencies_zip,
)

DEPS_CONFIG_PATH = ROOT / 'tools' / 'release_deps.json'
GITHUB_API_BASE = 'https://api.github.com/repos'
ALLOWED_DOWNLOAD_HOSTS = (
    'https://github.com/',
    'https://objects.githubusercontent.com/',
    'https://release-assets.githubusercontent.com/',
)
SAFE_TAG_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
SAFE_FILENAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
EXPLICIT_TAG_RE = re.compile(
    r'^release(?:\([^)]*\))?:\s*((?:v\d|wot-)[A-Za-z0-9._-]*)\b',
    re.IGNORECASE,
)
USER_PROFILE_RE = re.compile(r'(?i)C:\\Users\\(?!Public\\)[^\\\s"]+')
RFC1918_RE = re.compile(
    r'\b(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}'
    r'|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b'
)
HTTP_TIMEOUT_SEC = 30
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024


def load_deps_config():
    with DEPS_CONFIG_PATH.open('r', encoding='utf-8') as handle:
        return json.load(handle)


def collect_mod_records():
    mods = []
    for mod_name in discover_mods():
        mod_dir = MODS_DIR / mod_name
        meta = load_meta(mod_dir)
        wotmod_name = f"{meta['id']}_{meta['version']}.wotmod"
        mods.append({
            'dir_name': mod_name,
            'meta': meta,
            'wotmod_name': wotmod_name,
            'wotmod_path': DIST_DIR / wotmod_name,
        })
    if not mods:
        raise RuntimeError('No mods discovered under mods/.')
    return mods


def resolve_common_wot_version(mods):
    versions = sorted({
        str(m['meta'].get('verified_wot_version') or '').strip()
        for m in mods
        if str(m['meta'].get('verified_wot_version') or '').strip()
    })
    return versions[-1] if versions else '0.0.0.0'


def list_existing_git_tags():
    res = subprocess.run(
        ['git', 'tag', '--list'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return set()
    return {line.strip() for line in res.stdout.splitlines() if line.strip()}


def resolve_release_metadata(mods, commit_message='', explicit_tag='', explicit_title=''):
    """Determine a unique, validated tag name and human-readable release title."""
    wot_ver = resolve_common_wot_version(mods)
    existing_tags = list_existing_git_tags()
    first_line = (commit_message or '').splitlines()[0].strip() if commit_message else ''

    tag = explicit_tag.strip()
    if not tag and first_line:
        match = EXPLICIT_TAG_RE.match(first_line)
        if match:
            tag = match.group(1)

    if not tag:
        prefix = f'wot-{wot_ver}-r'
        rev = 1
        while f'{prefix}{rev}' in existing_tags:
            rev += 1
        tag = f'{prefix}{rev}'

    if not SAFE_TAG_RE.match(tag) or '..' in tag:
        raise ValueError(f'Unsafe release tag name: {tag!r}')
    if tag in existing_tags:
        raise RuntimeError(f"Release tag '{tag}' already exists in Git.")

    title = ' '.join(explicit_title.splitlines()).strip()
    if not title:
        title = f'WoT_Mods {tag} (WoT {wot_ver})'

    return {'tag': tag, 'title': title, 'wot_version': wot_ver}


def github_headers(accept='application/vnd.github+json'):
    headers = {
        'Accept': accept,
        'User-Agent': 'WoT_Mods-ReleaseBuilder',
        'X-GitHub-Api-Version': '2022-11-28',
    }
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN') or ''
    if token.strip():
        headers['Authorization'] = f'Bearer {token.strip()}'
    return headers


def fetch_json(url):
    req = urllib.request.Request(url, headers=github_headers())
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'GitHub API HTTP {exc.code} for {url}') from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f'Network error fetching {url}: {exc}') from exc


def download_file(url, dest_path):
    if not any(url.startswith(prefix) for prefix in ALLOWED_DOWNLOAD_HOSTS):
        raise RuntimeError(f'Refusing untrusted download URL: {url}')
    req = urllib.request.Request(url, headers=github_headers(accept='application/octet-stream'))
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
        data = resp.read(MAX_DOWNLOAD_BYTES + 1)
    if not data or len(data) > MAX_DOWNLOAD_BYTES:
        raise RuntimeError(f'Unexpected download size ({len(data)} bytes) for {url}')
    dest_path.write_bytes(data)


def verify_wotmod_archive(path, require_stored=False):
    if not path.is_file() or not zipfile.is_zipfile(path):
        raise RuntimeError(f'Invalid .wotmod ZIP archive: {path}')
    with zipfile.ZipFile(path, mode='r') as zf:
        infos = zf.infolist()
        if not infos:
            raise RuntimeError(f'Empty .wotmod archive: {path}')
        names = {info.filename for info in infos}
        if 'meta.xml' not in names:
            raise RuntimeError(f'Missing meta.xml in .wotmod archive: {path}')
        if require_stored:
            for info in infos:
                if info.compress_type != zipfile.ZIP_STORED:
                    raise RuntimeError(
                        f'Non-STORED entry in own .wotmod {path.name}: {info.filename}'
                    )


def fetch_menu_dependencies(deps_cfg, cache_dir):
    cache_dir.mkdir(parents=True, exist_ok=True)
    fetched = []
    for dep in deps_cfg.get('menu_dependencies', []):
        repo = dep['repo']
        release_tag = dep.get('release_tag', 'latest')
        if release_tag == 'latest':
            api_url = f'{GITHUB_API_BASE}/{repo}/releases/latest'
        else:
            api_url = f'{GITHUB_API_BASE}/{repo}/releases/tags/{release_tag}'
        release = fetch_json(api_url)
        resolved_tag = str(release.get('tag_name') or release_tag)
        release_url = str(release.get('html_url') or f'https://github.com/{repo}/releases')
        assets = release.get('assets') or []

        for prefix in dep['asset_prefixes']:
            matches = [
                a for a in assets
                if str(a.get('name', '')).startswith(prefix)
                and str(a.get('name', '')).endswith('.wotmod')
            ]
            if len(matches) != 1:
                found = [a.get('name') for a in matches]
                raise RuntimeError(
                    f"Expected exactly 1 .wotmod asset matching '{prefix}*.wotmod' in "
                    f'{repo}@{resolved_tag}, found: {found}'
                )
            asset = matches[0]
            filename = str(asset['name'])
            if not SAFE_FILENAME_RE.match(filename) or '..' in filename:
                raise RuntimeError(f'Unsafe upstream asset filename: {filename!r}')
            dest = cache_dir / filename
            download_file(str(asset['browser_download_url']), dest)
            verify_wotmod_archive(dest, require_stored=False)
            fetched.append({
                'dep_name': dep['name'],
                'author': dep['author'],
                'repo': repo,
                'license': dep['license'],
                'tag': resolved_tag,
                'release_url': release_url,
                'filename': filename,
                'path': dest,
            })
            print(f'==> Downloaded upstream dependency: {filename} ({repo} {resolved_tag})')
    return fetched


def render_install_txt(wot_ver, mod_files, menu_files):
    own_list = '\n'.join(f'  - {name}' for name in mod_files)
    menu_list = '\n'.join(f'  - {item["filename"]}' for item in menu_files)
    return (
        '========================================================================\n'
        'WoT_Mods — Instalace (CZ) / Installation (EN)\n'
        '========================================================================\n\n'
        '[CZ] INSTALACE\n'
        '1. Zavri hru World of Tanks.\n'
        f'2. Zkopiruj VSECHNY soubory *.wotmod z tohoto ZIPu do slozky:\n'
        f'   <WOT_DIR>\\mods\\{wot_ver}\\  (nebo do aktualni verze hry)\n'
        '   Poznamka: Pokud uz mas ModsSettingsAPI / ModsListAPI nainstalovane\n'
        '   (napr. z Aslain ModPacku), staci zkopirovat jen nase nosmall.*.wotmod.\n'
        '3. Pri aktualizaci nejdrive smaz starsi verze nosmall.*_*.wotmod.\n'
        '4. Spust hru — nastaveni najdes v garazi vpravo dole v Mod configurator\n'
        '   (ikona ozubeneho kola / ModsList) i v <WOT_DIR>\\mods\\configs\\nosmall\\.\n\n'
        '[EN] INSTALLATION\n'
        '1. Close World of Tanks.\n'
        f'2. Copy ALL *.wotmod files from this ZIP into:\n'
        f'   <WOT_DIR>\\mods\\{wot_ver}\\  (or your current game version folder)\n'
        '   Note: If you already have ModsSettingsAPI / ModsListAPI installed\n'
        '   (e.g. via Aslain ModPack), you only need our nosmall.*.wotmod files.\n'
        '3. When updating, delete previous nosmall.*_*.wotmod versions first.\n'
        '4. Launch the game — open Mod configurator from the bottom-right\n'
        '   ModsList button in the garage, or edit <WOT_DIR>\\mods\\configs\\nosmall\\.\n\n'
        'Included nosmall mod(s):\n'
        f'{own_list}\n\n'
        'Included optional in-game menu dependencies:\n'
        f'{menu_list}\n'
    )


def render_third_party_notices(menu_files):
    lines = [
        'THIRD-PARTY NOTICES / LICENCE TRETICH STRAN',
        '===========================================',
        '',
        'Our own nosmall.*.wotmod packages are licensed under the MIT License.',
        'For player convenience, this *_with_menu.zip bundle also includes',
        'unmodified upstream .wotmod packages required for the optional in-game',
        'settings UI (Mod configurator). All rights belong to their authors:',
        '',
    ]
    seen_repos = set()
    for item in menu_files:
        repo = item['repo']
        if repo in seen_repos:
            continue
        seen_repos.add(repo)
        repo_files = [f['filename'] for f in menu_files if f['repo'] == repo]
        lines.extend([
            f"* {item['dep_name']} ({item['tag']})",
            f"  Author:  {item['author']}",
            f"  Source:  https://github.com/{repo}",
            f"  Release: {item['release_url']}",
            f"  License: {item['license']}",
            f"  Files:   {', '.join(repo_files)}",
            '',
        ])
    return '\n'.join(lines)


def write_bundle_zip(dest_zip, own_paths, menu_files, wot_ver):
    install_txt = render_install_txt(wot_ver, [p.name for p in own_paths], menu_files)
    notices_txt = render_third_party_notices(menu_files)
    with zipfile.ZipFile(dest_zip, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        for path in own_paths:
            zf.write(path, arcname=path.name)
        for item in menu_files:
            zf.write(item['path'], arcname=item['filename'])
        zf.writestr('INSTALL_CZ_EN.txt', install_txt.encode('utf-8'))
        zf.writestr('THIRD_PARTY_NOTICES.txt', notices_txt.encode('utf-8'))
    print(f'==> Created bundle ZIP: {dest_zip.name} ({dest_zip.stat().st_size} bytes)')


def build_wot_antispy_zip(deps_cfg, output_dir):
    spec = deps_cfg.get('wot_antispy')
    if not spec:
        return None
    src_dir = ROOT / spec['src_dir']
    root_folder = spec['root_folder']
    ascii_exts = {ext.lower() for ext in spec.get('ascii_only_extensions', [])}
    dest_zip = output_dir / spec['zip_name']

    with zipfile.ZipFile(dest_zip, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in spec['files']:
            src_path = src_dir / rel
            if not src_path.is_file():
                raise RuntimeError(f'Missing whitelisted WoT_AntiSpy file: {src_path}')
            raw = src_path.read_bytes()
            if src_path.suffix.lower() in ascii_exts:
                non_ascii = sum(1 for b in raw if b > 127)
                if non_ascii:
                    raise RuntimeError(
                        f'WoT_AntiSpy script {rel} contains {non_ascii} non-ASCII byte(s).'
                    )
            text = raw.decode('utf-8', errors='replace')
            if USER_PROFILE_RE.search(text):
                raise RuntimeError(f'WoT_AntiSpy file {rel} contains a user profile path.')
            if RFC1918_RE.search(text):
                raise RuntimeError(f'WoT_AntiSpy file {rel} contains a private RFC1918 IPv4.')
            arcname = f'{root_folder}/{rel.replace(chr(92), "/")}'
            zf.writestr(arcname, raw)

    print(f'==> Packaged extra: {dest_zip.name} ({dest_zip.stat().st_size} bytes)')
    return dest_zip


def write_sha256sums(output_dir):
    files = sorted(
        p for p in output_dir.iterdir()
        if p.is_file() and p.name != 'SHA256SUMS.txt'
    )
    lines = [f'{sha256_file(p)}  {p.name}' for p in files]
    sums_path = output_dir / 'SHA256SUMS.txt'
    sums_path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print(f'==> Wrote {sums_path.name} ({len(lines)} entries)')
    return sums_path


def render_release_notes(
    tag,
    wot_ver,
    repo_slug,
    mods,
    menu_files,
    pack_zip_name,
    extra_zip_name,
    manager_exe_name='',
):
    mod_rows_cz = []
    mod_rows_en = []
    for m in mods:
        meta = m['meta']
        name = meta['name']
        ver = meta['version']
        m_wot = meta.get('verified_wot_version') or wot_ver
        doc_url = f"https://github.com/{repo_slug}/blob/main/mods/{m['dir_name']}/README.md"
        mod_rows_cz.append(
            f"| **{name}** | `{ver}` | `{m_wot}` | `{m['wotmod_name']}` | "
            f"`{meta['id']}_{ver}_with_menu.zip` | [README]({doc_url}) |"
        )
        mod_rows_en.append(
            f"| **{name}** | `{ver}` | `{m_wot}` | `{m['wotmod_name']}` | "
            f"`{meta['id']}_{ver}_with_menu.zip` | [README]({doc_url}) |"
        )

    menu_lines = []
    for item in menu_files:
        menu_lines.append(
            f"- `{item['filename']}` — [{item['repo']}](https://github.com/{item['repo']}) "
            f"(`{item['tag']}`, {item['license']})"
        )
    menu_block = '\n'.join(menu_lines) if menu_lines else '- *(menu bundle skipped)*'

    pack_line_cz = (
        f"- **Všechny mody + herní menu (1 ZIP):** `{pack_zip_name}`\n"
        if pack_zip_name else ''
    )
    pack_line_en = (
        f"- **All mods + in-game menu (1 ZIP):** `{pack_zip_name}`\n"
        if pack_zip_name else ''
    )
    manager_line_cz = (
        f"- **Správce modů pro Windows (GUI, ZIP):** `{manager_exe_name}` — rozbal a spusť `Nosmall_WoT_Mods_Manager.exe` pro 1-click kontrolu aktualizací, instalaci, editor nastavení i bezpečnou odinstalaci ([dokumentace](https://github.com/{repo_slug}/blob/main/extras/wot_mods_manager/README.md)).\n"
        if manager_exe_name else ''
    )
    manager_line_en = (
        f"- **Windows Mods Manager (GUI, ZIP):** `{manager_exe_name}` — extract and run `Nosmall_WoT_Mods_Manager.exe` for 1-click update checks, installs, settings editor, and safe uninstalls ([docs](https://github.com/{repo_slug}/blob/main/extras/wot_mods_manager/README.md)).\n"
        if manager_exe_name else ''
    )
    extra_line_cz = (
        f"- **Doporučený doplněk mimo hru:** `{extra_zip_name}` — volitelný PowerShell nástroj pro omezení Wargaming telemetrie ([dokumentace](https://github.com/{repo_slug}/blob/main/extras/wot_antispy/README.md)).\n"
        if extra_zip_name else ''
    )
    extra_line_en = (
        f"- **Optional standalone extra:** `{extra_zip_name}` — Windows PowerShell utility to limit Wargaming telemetry ([docs](https://github.com/{repo_slug}/blob/main/extras/wot_antispy/README.md)).\n"
        if extra_zip_name else ''
    )

    return (
        f'## Česky — Balík modů `{tag}` (ověřeno pro WoT `{wot_ver}`)\n\n'
        '### Co stáhnout?\n'
        f'{manager_line_cz}'
        '- **Čistý `.wotmod`** — pokud už máš nainstalované `ModsSettingsAPI` + `ModsListAPI` (např. z modpacku) nebo upravuješ nastavení jen v `config.json`.\n'
        '- **`*_with_menu.zip`** — obsahuje náš mod **včetně herního menu** (`ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`). Stačí rozbalit všechny `.wotmod` soubory do `<WOT_DIR>/mods/<verze_hry>/`.\n'
        f'{pack_line_cz}'
        f'{extra_line_cz}\n'
        '| Mod | Verze | WoT | Čistý `.wotmod` | ZIP s herním menu | Dokumentace |\n'
        '| --- | --- | --- | --- | --- | --- |\n'
        + '\n'.join(mod_rows_cz)
        + '\n\n---\n\n'
        f'## English — Mod Pack `{tag}` (verified for WoT `{wot_ver}`)\n\n'
        '### What to download?\n'
        f'{manager_line_en}'
        '- **Standalone `.wotmod`** — if you already have `ModsSettingsAPI` + `ModsListAPI` installed (e.g. from a modpack) or prefer editing `config.json` directly.\n'
        '- **`*_with_menu.zip`** — includes our mod **plus the optional in-game menu** (`ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`). Extract all `.wotmod` files into `<WOT_DIR>/mods/<game_version>/`.\n'
        f'{pack_line_en}'
        f'{extra_line_en}\n'
        '| Mod | Version | WoT | Standalone `.wotmod` | ZIP with in-game menu | Docs |\n'
        '| --- | --- | --- | --- | --- | --- |\n'
        + '\n'.join(mod_rows_en)
        + '\n\n### Bundled In-Game Menu Dependencies (Third-Party Credits)\n'
        f'{menu_block}\n\n'
        '### Integrity Verification\n'
        '- SHA-256 checksums for all release artifacts are published in `SHA256SUMS.txt`.\n'
    )


def main():
    parser = argparse.ArgumentParser(description='Package GitHub Release assets for WoT_Mods.')
    parser.add_argument('--resolve-tag', action='store_true', help='Print resolved tag/title JSON and exit.')
    parser.add_argument('--commit-message', default='', help='Head commit message for --resolve-tag.')
    parser.add_argument('--tag', default='', help='Release tag name (e.g. wot-2.4.2.2-r1).')
    parser.add_argument('--title', default='', help='Optional release title override.')
    parser.add_argument('--output-dir', default=str(DIST_DIR / 'release'), help='Directory for release assets.')
    parser.add_argument('--notes-file', default='', help='Path to write generated Markdown release notes.')
    parser.add_argument(
        '--repo-slug',
        default=os.environ.get('GITHUB_REPOSITORY', 'nosmall/WoT_Mods'),
        help='GitHub owner/repo slug used for documentation links.',
    )
    parser.add_argument('--manager-exe', default='', help='Optional path to compiled WoT_Mods_Manager.exe to bundle.')
    parser.add_argument('--skip-menu-download', action='store_true', help='Skip downloading upstream menu .wotmod files (offline test mode).')
    args = parser.parse_args()

    mods = collect_mod_records()
    if args.resolve_tag:
        info = resolve_release_metadata(
            mods,
            commit_message=args.commit_message,
            explicit_tag=args.tag,
            explicit_title=args.title,
        )
        print(json.dumps(info))
        return

    tag = args.tag.strip()
    if not tag:
        info = resolve_release_metadata(mods, commit_message=args.commit_message)
        tag = info['tag']
    elif not SAFE_TAG_RE.match(tag) or '..' in tag:
        raise ValueError(f'Unsafe release tag name: {tag!r}')

    wot_ver = resolve_common_wot_version(mods)
    deps_cfg = load_deps_config()
    output_dir = Path(args.output_dir).resolve()
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    own_paths = []
    for m in mods:
        src_wotmod = m['wotmod_path']
        verify_wotmod_archive(src_wotmod, require_stored=True)
        dst_wotmod = output_dir / m['wotmod_name']
        shutil.copy2(src_wotmod, dst_wotmod)
        own_paths.append(dst_wotmod)
        print(f'==> Staged standalone mod: {dst_wotmod.name}')

    menu_files = []
    menu_zip_path = None
    pack_zip_name = ''
    if not args.skip_menu_download:
        cache_dir = DIST_DIR / '_upstream_menu_cache'
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
        menu_files = fetch_menu_dependencies(deps_cfg, cache_dir)
        for m, staged_path in zip(mods, own_paths):
            meta = m['meta']
            bundle_zip = output_dir / f"{meta['id']}_{meta['version']}_with_menu.zip"
            write_bundle_zip(bundle_zip, [staged_path], menu_files, wot_ver)
        pack_zip_name = f'nosmall.wot_mods_pack_{tag}_with_menu.zip'
        write_bundle_zip(output_dir / pack_zip_name, own_paths, menu_files, wot_ver)
        menu_zip_path = output_dir / MENU_BUNDLE_ZIP_NAME
        write_menu_dependencies_zip(menu_zip_path, menu_files, render_third_party_notices(menu_files))
        print(f'==> Created menu bundle: {menu_zip_path.name} ({menu_zip_path.stat().st_size} bytes)')

    manager_meta = None
    staged_manager_path = None
    staged_manager_zip_path = None
    manager_asset_name = ''
    if args.manager_exe.strip():
        src_exe = Path(args.manager_exe.strip()).resolve()
        verify_pe_executable(src_exe)
        manager_meta = load_manager_meta()
        manager_asset_name = str(manager_meta['zip_name'])
        staged_manager_path = src_exe
        staged_manager_zip_path = output_dir / manager_asset_name
        write_manager_zip(
            staged_manager_zip_path,
            src_exe,
            str(manager_meta['version']),
            repo_slug=args.repo_slug,
        )
        print(f'==> Packaged manager ZIP: {manager_asset_name} ({staged_manager_zip_path.stat().st_size} bytes)')
    elif (ROOT / 'extras' / 'wot_mods_manager' / 'manager_meta.json').is_file():
        manager_meta = load_manager_meta()

    extra_zip = build_wot_antispy_zip(deps_cfg, output_dir)
    extra_zip_name = extra_zip.name if extra_zip else ''
    manifest_data = build_manifest_dict(
        tag=tag,
        wot_ver=wot_ver,
        repo_slug=args.repo_slug,
        mods=mods,
        staged_mod_paths=own_paths,
        menu_files=menu_files,
        menu_zip_path=menu_zip_path,
        manager_meta=manager_meta,
        staged_manager_path=staged_manager_path,
        staged_manager_zip_path=staged_manager_zip_path,
    )
    manifest_path = write_manifest(output_dir, manifest_data)
    print(f'==> Wrote {manifest_path.name} ({manifest_path.stat().st_size} bytes)')
    write_sha256sums(output_dir)

    if args.notes_file:
        notes_path = Path(args.notes_file)
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        notes_md = render_release_notes(
            tag=tag,
            wot_ver=wot_ver,
            repo_slug=args.repo_slug,
            mods=mods,
            menu_files=menu_files,
            pack_zip_name=pack_zip_name,
            extra_zip_name=extra_zip_name,
            manager_exe_name=manager_asset_name,
        )
        notes_path.write_text(notes_md, encoding='utf-8', newline='\n')
        print(f'==> Wrote release notes: {notes_path}')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
