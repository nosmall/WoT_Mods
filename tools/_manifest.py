#!/usr/bin/env python3
"""Manifest, PE verification, and menu bundle helpers for GitHub Releases."""

import ast
import datetime
import hashlib
import json
import re
import zipfile
from pathlib import Path

from _common import MODS_DIR, ROOT, discover_mods

MANAGER_DIR = ROOT / 'extras' / 'wot_mods_manager'
MANAGER_META_PATH = MANAGER_DIR / 'manager_meta.json'
MANIFEST_SCHEMA_VERSION = 1
MENU_BUNDLE_ZIP_NAME = 'menu_dependencies.zip'
MANIFEST_FILENAME = 'manifest.json'
CONFIG_SCHEMA_FILENAME = 'config_schema.json'
VALID_SCHEMA_FIELD_TYPES = ('bool', 'select', 'number', 'integer', 'hotkey')
MAX_MANAGER_EXE_BYTES = 50 * 1024 * 1024
SAFE_ASSET_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')


def sha256_file(path):
    """Compute lowercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load_manager_meta(meta_path=None):
    """Load and validate extras/wot_mods_manager/manager_meta.json."""
    path = Path(meta_path) if meta_path is not None else MANAGER_META_PATH
    with path.open('r', encoding='utf-8') as handle:
        meta = json.load(handle)
    for key in ('id', 'name', 'version', 'asset_name'):
        if not str(meta.get(key) or '').strip():
            raise ValueError(f'Missing required field in {path}: {key}')
    asset_name = str(meta['asset_name']).strip()
    if not SAFE_ASSET_NAME_RE.match(asset_name) or '..' in asset_name:
        raise ValueError(f'Unsafe manager asset_name in {path}: {asset_name!r}')
    zip_name = str(meta.get('zip_name') or f'{Path(asset_name).stem}.zip').strip()
    if not SAFE_ASSET_NAME_RE.match(zip_name) or '..' in zip_name or not zip_name.lower().endswith('.zip'):
        raise ValueError(f'Unsafe manager zip_name in {path}: {zip_name!r}')
    meta['zip_name'] = zip_name
    return meta


def verify_pe_executable(path):
    """Verify that path is a non-empty Windows PE executable starting with MZ."""
    exe_path = Path(path)
    if not exe_path.is_file():
        raise RuntimeError(f'Missing manager executable: {exe_path}')
    size = exe_path.stat().st_size
    if size <= 0 or size > MAX_MANAGER_EXE_BYTES:
        raise RuntimeError(
            f'Unexpected manager executable size ({size} bytes): {exe_path}'
        )
    with exe_path.open('rb') as handle:
        magic = handle.read(2)
    if magic != b'MZ':
        raise RuntimeError(f'Manager executable is not a valid PE (missing MZ): {exe_path}')
    return size


def write_menu_dependencies_zip(dest_zip, menu_files, notices_txt):
    """Create a small ZIP containing only upstream menu .wotmod files and notices."""
    dest_path = Path(dest_zip)
    with zipfile.ZipFile(dest_path, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        for item in menu_files:
            zf.write(item['path'], arcname=item['filename'])
        if notices_txt:
            zf.writestr('THIRD_PARTY_NOTICES.txt', notices_txt.encode('utf-8'))
    return dest_path


def write_manager_zip(dest_zip, exe_path, version, repo_slug='nosmall/WoT_Mods'):
    """Package Nosmall_WoT_Mods_Manager.exe with a short CZ/EN README into a ZIP archive."""
    src_exe = Path(exe_path)
    verify_pe_executable(src_exe)
    root_folder = 'Nosmall_WoT_Mods_Manager'
    readme_txt = (
        '========================================================================\n'
        f'Nosmall WoT Mods Manager v{version}\n'
        f'GitHub: https://github.com/{repo_slug}\n'
        '========================================================================\n\n'
        '[CZ] POUZITI\n'
        '1. Rozbal celou slozku Nosmall_WoT_Mods_Manager na libovolne misto\n'
        '   s pravy zapisu (napr. C:\\Tools\\ nebo na Plochu — ne do Program Files).\n'
        f'2. Spust {src_exe.name}.\n'
        '3. Manager uklada config.json a state.json vedle .exe (portable rezim).\n'
        '   Poznamka: Binarka neni podepsana komercnim certifikatem; pri prvnim\n'
        '   spusteni muze Windows SmartScreen zobrazit vyzvu — klikni na\n'
        '   "Dalsi informace" -> "Presto spustit".\n'
        '   Kontrolni soucty SHA-256 jsou v SHA256SUMS.txt u kazdeho release.\n\n'
        '[EN] USAGE\n'
        '1. Extract the Nosmall_WoT_Mods_Manager folder to any writable location\n'
        '   (avoid Program Files so portable mode and self-updates work smoothly).\n'
        f'2. Run {src_exe.name}.\n'
        '3. config.json and state.json are stored next to the executable.\n'
        '   Note: The binary is not commercially Authenticode-signed, so Windows\n'
        '   SmartScreen may prompt on first launch ("More info" -> "Run anyway").\n'
        '   SHA-256 checksums are published in SHA256SUMS.txt on each release.\n'
    )
    dest_path = Path(dest_zip)
    with zipfile.ZipFile(dest_path, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(src_exe, arcname=f'{root_folder}/{src_exe.name}')
        zf.writestr(f'{root_folder}/README_CZ_EN.txt', readme_txt.encode('utf-8'))
    return dest_path


def _download_url(repo_slug, tag, asset_name):
    return f'https://github.com/{repo_slug}/releases/download/{tag}/{asset_name}'


def _resolve_ast_dict_keys(node, const_dicts, prefix=()):
    """Extract leaf tuple key paths from an AST dict or dict(CONST) expression."""
    if isinstance(node, ast.Name) and node.id in const_dicts:
        node = const_dicts[node.id]
    elif (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == 'dict'
        and len(node.args) == 1
        and not node.keywords
    ):
        arg = node.args[0]
        if isinstance(arg, ast.Name) and arg.id in const_dicts:
            node = const_dicts[arg.id]
    if not isinstance(node, ast.Dict):
        return None
    paths = set()
    for k_node, v_node in zip(node.keys, node.values):
        if not isinstance(k_node, ast.Constant) or not isinstance(k_node.value, str):
            continue
        key = k_node.value
        if key == '_comments':
            continue
        cur = prefix + (key,)
        nested = _resolve_ast_dict_keys(v_node, const_dicts, cur)
        if nested is not None:
            paths.update(nested)
        else:
            paths.add(cur)
    return paths


def extract_default_config_paths(init_py_path):
    """Safely extract all non-_comments leaf key paths from DEFAULT_CONFIG via AST."""
    tree = ast.parse(Path(init_py_path).read_text(encoding='utf-8'), filename=str(init_py_path))
    const_dicts = {}
    default_node = None
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            if isinstance(stmt.value, ast.Dict):
                const_dicts[name] = stmt.value
            if name == 'DEFAULT_CONFIG':
                default_node = stmt.value
    if default_node is None:
        return None
    return _resolve_ast_dict_keys(default_node, const_dicts)


def load_mod_config_schema(mod_dir):
    """Load and validate mods/<slug>/config_schema.json if present."""
    schema_path = Path(mod_dir) / CONFIG_SCHEMA_FILENAME
    if not schema_path.is_file():
        return None
    with schema_path.open('r', encoding='utf-8') as handle:
        schema = json.load(handle)
    if not isinstance(schema, dict) or schema.get('schema_version') != 1:
        raise ValueError(f'{schema_path}: expected schema_version == 1')
    sections = schema.get('sections')
    if not isinstance(sections, list) or not sections:
        raise ValueError(f'{schema_path}: expected non-empty sections list')
    seen_paths = set()
    for sec in sections:
        if not isinstance(sec, dict) or not sec.get('id') or not isinstance(sec.get('fields'), list):
            raise ValueError(f'{schema_path}: invalid section entry')
        for field in sec['fields']:
            ftype = field.get('type')
            fpath = field.get('path')
            if ftype not in VALID_SCHEMA_FIELD_TYPES:
                raise ValueError(f'{schema_path}: unsupported field type {ftype!r}')
            if not isinstance(fpath, list) or not fpath or not all(isinstance(p, str) and p for p in fpath):
                raise ValueError(f'{schema_path}: invalid field path {fpath!r}')
            key = tuple(fpath)
            if key in seen_paths:
                raise ValueError(f'{schema_path}: duplicate field path {key}')
            seen_paths.add(key)
            if ftype == 'select' and not field.get('options'):
                raise ValueError(f'{schema_path}: select field {key} missing options')
    return schema


def validate_mod_config_schemas(mods_root=None):
    """Verify every mod with DEFAULT_CONFIG has an in-sync config_schema.json."""
    root = Path(mods_root) if mods_root is not None else MODS_DIR
    errors = []
    mod_names = (
        sorted(e.name for e in root.iterdir() if e.is_dir() and (e / 'mod_meta.json').is_file())
        if mods_root is not None else discover_mods()
    )
    for mod_name in mod_names:
        mod_dir = root / mod_name
        init_py = mod_dir / 'src' / 'gui' / 'mods' / mod_name / '__init__.py'
        if not init_py.is_file():
            continue
        expected = extract_default_config_paths(init_py)
        if expected is None:
            continue
        schema_path = mod_dir / CONFIG_SCHEMA_FILENAME
        if not schema_path.is_file():
            errors.append(
                f'[{mod_name}] Missing {CONFIG_SCHEMA_FILENAME} for GUI Manager '
                f'(DEFAULT_CONFIG defines {len(expected)} setting(s)).'
            )
            continue
        try:
            schema = load_mod_config_schema(mod_dir)
        except Exception as exc:
            errors.append(f'[{mod_name}] Invalid {CONFIG_SCHEMA_FILENAME}: {exc}')
            continue
        actual = {
            tuple(field['path'])
            for sec in schema['sections']
            for field in sec['fields']
        }
        missing = sorted('.'.join(p) for p in expected - actual)
        extra = sorted('.'.join(p) for p in actual - expected)
        if missing:
            errors.append(
                f'[{mod_name}] {CONFIG_SCHEMA_FILENAME} is missing key(s) from DEFAULT_CONFIG: '
                + ', '.join(missing)
            )
        if extra:
            errors.append(
                f'[{mod_name}] {CONFIG_SCHEMA_FILENAME} contains key(s) not in DEFAULT_CONFIG: '
                + ', '.join(extra)
            )
    return errors


def build_manifest_dict(
    tag,
    wot_ver,
    repo_slug,
    mods,
    staged_mod_paths,
    menu_files=None,
    menu_zip_path=None,
    manager_meta=None,
    staged_manager_path=None,
    staged_manager_zip_path=None,
    published_at=None,
):
    """Build schema_version=1 manifest dictionary for WoT Mods Manager."""
    if not published_at:
        published_at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    min_manager_ver = '1.0.0'
    if manager_meta and str(manager_meta.get('min_manager_version') or '').strip():
        min_manager_ver = str(manager_meta['min_manager_version']).strip()

    manifest = {
        'schema_version': MANIFEST_SCHEMA_VERSION,
        'min_manager_version': min_manager_ver,
        'release_tag': tag,
        'published_at': published_at,
        'wot_version': wot_ver,
        'repo': repo_slug,
        'release_url': f'https://github.com/{repo_slug}/releases/tag/{tag}',
        'mods': [],
    }

    if manager_meta and staged_manager_zip_path is not None and staged_manager_path is not None:
        zip_path = Path(staged_manager_zip_path)
        exe_path = Path(staged_manager_path)
        if zip_path.is_file() and exe_path.is_file():
            manifest['manager'] = {
                'version': str(manager_meta['version']),
                'asset_name': zip_path.name,
                'exe_name': exe_path.name,
                'download_url': _download_url(repo_slug, tag, zip_path.name),
                'sha256': sha256_file(zip_path),
                'exe_sha256': sha256_file(exe_path),
                'size_bytes': zip_path.stat().st_size,
            }
    elif manager_meta and staged_manager_path is not None:
        mgr_path = Path(staged_manager_path)
        if mgr_path.is_file():
            exe_hash = sha256_file(mgr_path)
            manifest['manager'] = {
                'version': str(manager_meta['version']),
                'asset_name': mgr_path.name,
                'exe_name': mgr_path.name,
                'download_url': _download_url(repo_slug, tag, mgr_path.name),
                'sha256': exe_hash,
                'exe_sha256': exe_hash,
                'size_bytes': mgr_path.stat().st_size,
            }

    for mod_rec, staged_path in zip(mods, staged_mod_paths):
        meta = mod_rec['meta']
        slug = mod_rec['dir_name']
        asset_path = Path(staged_path)
        desc = str(meta['description'])
        mod_entry = {
            'id': str(meta['id']),
            'slug': slug,
            'name': str(meta['name']),
            'version': str(meta['version']),
            'verified_wot_version': str(meta.get('verified_wot_version') or wot_ver),
            'description': desc,
            'summary_cs': str(meta.get('summary_cs') or desc),
            'summary_en': str(meta.get('summary_en') or desc),
            'asset_name': asset_path.name,
            'download_url': _download_url(repo_slug, tag, asset_path.name),
            'sha256': sha256_file(asset_path),
            'size_bytes': asset_path.stat().st_size,
            'docs_url': f'https://github.com/{repo_slug}/blob/main/mods/{slug}/README.md',
            'config_appdata_subpath': ['mods', 'nosmall', slug],
            'config_legacy_relpath': f'mods/configs/nosmall/{slug}',
        }
        mod_dir = MODS_DIR / slug
        schema = load_mod_config_schema(mod_dir) if mod_dir.is_dir() else None
        if schema is not None:
            mod_entry['config_schema'] = schema
        manifest['mods'].append(mod_entry)

    if menu_zip_path is not None and menu_files:
        mzip = Path(menu_zip_path)
        if mzip.is_file():
            packages = []
            for item in menu_files:
                pkg_path = Path(item['path'])
                packages.append({
                    'name': str(item['dep_name']),
                    'author': str(item['author']),
                    'repo': str(item['repo']),
                    'tag': str(item['tag']),
                    'license': str(item['license']),
                    'filename': str(item['filename']),
                    'sha256': sha256_file(pkg_path),
                    'size_bytes': pkg_path.stat().st_size,
                })
            manifest['menu_bundle'] = {
                'asset_name': mzip.name,
                'download_url': _download_url(repo_slug, tag, mzip.name),
                'sha256': sha256_file(mzip),
                'size_bytes': mzip.stat().st_size,
                'packages': packages,
            }

    return manifest


def write_manifest(output_dir, manifest_dict):
    """Write manifest.json with deterministic UTF-8 formatting."""
    out_path = Path(output_dir) / MANIFEST_FILENAME
    out_path.write_text(
        json.dumps(manifest_dict, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
        newline='\n',
    )
    return out_path
