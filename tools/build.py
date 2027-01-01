#!/usr/bin/env python3
"""Zero-dependency monorepo build, test, scaffold, and safe deploy tool.

Builds isolated Python 2.7 mods under mods/<name>/ inside Docker
(python:2.7.18-slim), verifies CPython 2.7 .pyc magic bytes, and packages
uncompressed ZIP_STORED .wotmod archives into dist/.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from _common import (
    BUILD_DIR,
    DIST_DIR,
    DOCKER_IMAGE,
    LOCAL_CONFIG_PATH,
    MOD_NAME_RE,
    MODS_DIR,
    PY27_MAGIC,
    ROOT,
    discover_mods,
    force_remove_readonly,
    load_meta,
    read_game_version,
)
from scaffold import create_mod_scaffold

FORBIDDEN_ARCHIVE_PATHS = {
    'res/scripts/client/gui/mods/__init__.pyc',
}
REPRODUCIBLE_EPOCH = 1767225600  # 2026-01-01T00:00:00Z
REPRODUCIBLE_ZIP_DT = (2026, 1, 1, 0, 0, 0)


def resolve_target_mods(mod_name, build_all):
    available = discover_mods()
    if not available:
        raise RuntimeError('No mods with mod_meta.json found under mods/.')
    if build_all:
        return available
    if mod_name:
        if not MOD_NAME_RE.match(mod_name):
            raise ValueError(f"Invalid mod name: '{mod_name}'.")
        if mod_name not in available:
            raise RuntimeError(
                f"Mod '{mod_name}' not found. Available: {', '.join(available)}"
            )
        return [mod_name]
    if len(available) == 1:
        return available
    raise RuntimeError(
        f"Specify --mod <name> or --all. Available: {', '.join(available)}"
    )


def render_meta_xml(meta):
    root = ET.Element('root')
    for key in ('id', 'version', 'name', 'description'):
        elem = ET.SubElement(root, key)
        elem.text = str(meta[key])
    ET.indent(root, space='    ')
    return ET.tostring(root, encoding='utf-8', xml_declaration=False) + b'\n'


def run_docker_python27(script_code, mounts, workdir='/workspace'):
    cmd = [
        'docker', 'run', '--rm', '--network', 'none',
        '-e', 'PYTHONDONTWRITEBYTECODE=1',
    ]
    if hasattr(os, 'getuid') and hasattr(os, 'getgid'):
        cmd.extend(['--user', f'{os.getuid()}:{os.getgid()}'])
    for host_path, container_path, mode in mounts:
        cmd.extend(['-v', f'{Path(host_path).resolve()}:{container_path}:{mode}'])
    cmd.extend([
        '-w', workdir,
        DOCKER_IMAGE,
        'python', '-c', script_code,
    ])
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, check=False)
    if result.returncode != 0:
        raise RuntimeError(f'Docker Python 2.7 command failed (exit {result.returncode})')


def run_tests(mod_name):
    mod_dir = MODS_DIR / mod_name
    if not (mod_dir / 'tests').is_dir():
        print(f'==> [{mod_name}] No tests directory found, skipping tests.')
        return
    print(f'==> [{mod_name}] Running Python 2.7 unit tests in Docker...')
    run_docker_python27(
        "import unittest; "
        "suite = unittest.defaultTestLoader.discover('tests'); "
        "res = unittest.TextTestRunner(verbosity=2).run(suite); "
        "raise SystemExit(0 if res.wasSuccessful() else 1)",
        mounts=[(mod_dir, '/mod', 'ro')],
        workdir='/mod',
    )


def write_build_meta(mod_dir, meta):
    """Generate ephemeral _build_meta.py inside the mod package during build."""
    pkg_name = mod_dir.name
    meta_py = mod_dir / 'src' / 'gui' / 'mods' / pkg_name / '_build_meta.py'
    if not meta_py.parent.is_dir():
        return None
    target_dir = BUILD_DIR / pkg_name / 'generated' / 'gui' / 'mods' / pkg_name
    target_dir.mkdir(parents=True, exist_ok=True)
    gen_path = target_dir / '_build_meta.py'
    gen_path.write_text(
        '# -*- coding: utf-8 -*-\n'
        '"""Auto-generated from mod_meta.json during build."""\n\n'
        f"MOD_ID = str({meta['id']!r})\n"
        f"MOD_VERSION = str({meta['version']!r})\n",
        encoding='utf-8',
    )
    return BUILD_DIR / pkg_name / 'generated'


def compile_sources(mod_name, meta):
    print(f'==> [{mod_name}] Compiling src/ with Python 2.7 inside Docker...')
    mod_build = BUILD_DIR / mod_name
    if mod_build.exists():
        shutil.rmtree(mod_build, onerror=force_remove_readonly)
    pyc_dir = mod_build / 'pyc'
    pyc_dir.mkdir(parents=True, exist_ok=True)

    gen_root = write_build_meta(MODS_DIR / mod_name, meta)
    mounts = [
        (MODS_DIR / mod_name / 'src', '/src', 'ro'),
        (pyc_dir, '/out', 'rw'),
    ]
    container_roots = ['/src']
    if gen_root:
        mounts.append((gen_root, '/gen', 'ro'))
        container_roots.append('/gen')

    run_docker_python27(
        "import os, py_compile, struct\n"
        f"roots = [r for r in {container_roots!r} if os.path.isdir(r)]\n"
        f"fixed_mtime = struct.pack('<I', {REPRODUCIBLE_EPOCH})\n"
        "out_root = '/out'\n"
        "for src_root in roots:\n"
        "    for cur, _, files in os.walk(src_root):\n"
        "        for name in sorted(files):\n"
        "            if not name.endswith('.py'):\n"
        "                continue\n"
        "            src_path = os.path.join(cur, name)\n"
        "            rel = os.path.relpath(src_path, src_root)\n"
        "            dst_path = os.path.join(out_root, rel + 'c')\n"
        "            dst_dir = os.path.dirname(dst_path)\n"
        "            if not os.path.isdir(dst_dir):\n"
        "                os.makedirs(dst_dir)\n"
        "            py_compile.compile(src_path, cfile=dst_path, dfile=rel, doraise=True)\n"
        "            with open(dst_path, 'r+b') as fh:\n"
        "                fh.seek(4)\n"
        "                fh.write(fixed_mtime)\n"
        "            print('Compiled: ' + rel + 'c')\n",
        mounts=mounts,
        workdir='/out',
    )
    return pyc_dir


def sync_root_readme_versions():
    """Update mod version and verified WoT columns in root README.md from mod_meta.json."""
    readme_path = ROOT / 'README.md'
    if not readme_path.is_file():
        return
    text = readme_path.read_text(encoding='utf-8')
    updated = text
    for mod_name in discover_mods():
        meta = load_meta(MODS_DIR / mod_name)
        wot_ver = str(meta.get('verified_wot_version') or '—')
        pattern = re.compile(
            rf'(\(`{re.escape(mod_name)}`\)\s*\|\s*`)([^`]+)(`\s*\|\s*`)([^`]+)(`\s*\|)'
        )
        updated, count = pattern.subn(
            rf'\g<1>{meta["version"]}\g<3>{wot_ver}\g<5>', updated
        )
        if count == 0:
            print(f"WARNING: Mod '{mod_name}' was not found in root README.md table.")
    if updated != text:
        readme_path.write_text(updated, encoding='utf-8', newline='\n')
        print('==> Synced mod and verified WoT versions in root README.md from mod_meta.json.')


def verify_pyc_files(mod_name, pyc_root):
    pycs = sorted(pyc_root.rglob('*.pyc'))
    if not pycs:
        raise RuntimeError(f'[{mod_name}] No .pyc files were generated.')
    for pyc in pycs:
        header = pyc.read_bytes()[:4]
        if header != PY27_MAGIC:
            raise RuntimeError(
                f'[{mod_name}] Invalid Python 2.7 magic bytes in {pyc}: {header.hex()}'
            )
    print(f'==> [{mod_name}] Verified {len(pycs)} Python 2.7 .pyc files (magic {PY27_MAGIC.hex()}).')
    return pycs


def package_wotmod(mod_name, mod_dir, meta, pyc_root, pycs):
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    archive_name = f"{meta['id']}_{meta['version']}.wotmod"
    archive_path = DIST_DIR / archive_name
    meta_xml = render_meta_xml(meta)
    res_dir = mod_dir / 'res'

    def write_stored(zf, arcname, data, is_dir=False):
        zi = zipfile.ZipInfo(filename=arcname, date_time=REPRODUCIBLE_ZIP_DT)
        zi.compress_type = zipfile.ZIP_STORED
        zi.external_attr = ((0o755 << 16) | 0x10) if is_dir else (0o644 << 16)
        zf.writestr(zi, data)

    with zipfile.ZipFile(archive_path, mode='w', compression=zipfile.ZIP_STORED) as zf:
        write_stored(zf, 'meta.xml', meta_xml)
        config_schema_path = mod_dir / 'config_schema.json'
        if config_schema_path.is_file():
            write_stored(zf, 'config_schema.json', config_schema_path.read_bytes())
        seen_dirs = set()

        def ensure_dir(rel_dir):
            norm = rel_dir.replace('\\', '/').strip('/')
            if not norm:
                return
            parts = norm.split('/')
            acc = ''
            for part in parts:
                acc = f'{acc}/{part}' if acc else part
                entry = acc + '/'
                if entry not in seen_dirs:
                    seen_dirs.add(entry)
                    write_stored(zf, entry, b'', is_dir=True)

        for pyc in pycs:
            rel = pyc.relative_to(pyc_root).as_posix()
            arcname = f'res/scripts/client/{rel}'
            if arcname in FORBIDDEN_ARCHIVE_PATHS:
                raise RuntimeError(f'Refusing to package forbidden override: {arcname}')
            ensure_dir(os.path.dirname(arcname))
            write_stored(zf, arcname, pyc.read_bytes())

        if res_dir.is_dir():
            for asset in sorted(res_dir.rglob('*')):
                if not asset.is_file():
                    continue
                if asset.suffix in ('.py', '.pyc'):
                    raise RuntimeError(f'Put Python sources under src/, not res/: {asset}')
                rel = asset.relative_to(res_dir).as_posix()
                arcname = f'res/{rel}'
                ensure_dir(os.path.dirname(arcname))
                write_stored(zf, arcname, asset.read_bytes())

    with zipfile.ZipFile(archive_path, mode='r') as zf:
        for info in zf.infolist():
            if info.compress_type != zipfile.ZIP_STORED:
                raise RuntimeError(f'Non-STORED entry detected: {info.filename}')
        names = set(zf.namelist())
        entry_arc = f"res/scripts/client/gui/mods/{meta['entry_module']}.pyc"
        if entry_arc not in names:
            raise RuntimeError(f'Missing entry point in archive: {entry_arc}')

    print(f'==> [{mod_name}] Packaged {archive_path} ({archive_path.stat().st_size} bytes, ZIP_STORED).')
    return archive_path


def is_game_running():
    if os.name == 'nt':
        res = subprocess.run(
            ['tasklist', '/FI', 'IMAGENAME eq WorldOfTanks.exe', '/NH'],
            capture_output=True,
            text=True,
            check=False,
        )
        return 'WorldOfTanks.exe' in res.stdout
    return False


def deploy_wotmod(meta, archive_path):
    if not LOCAL_CONFIG_PATH.is_file():
        raise RuntimeError(
            'Missing config.local.json (copy config.example.json and fill wot_dir/wot_version).'
        )
    if is_game_running():
        raise RuntimeError('WorldOfTanks.exe is currently running! Close the game first.')

    with LOCAL_CONFIG_PATH.open('r', encoding='utf-8') as handle:
        local_cfg = json.load(handle)

    wot_dir = Path(local_cfg['wot_dir'])
    wot_version = str(local_cfg['wot_version']).strip()
    if '<CHANGE_ME' in str(wot_dir) or '<CHANGE_ME' in wot_version:
        raise RuntimeError('config.local.json still contains placeholder values.')

    installed_ver = read_game_version(wot_dir)
    if installed_ver != wot_version:
        raise RuntimeError(
            f"Game version mismatch: version.xml has '{installed_ver}', "
            f"but config.local.json sets '{wot_version}'."
        )

    target_dir = wot_dir / 'mods' / wot_version
    if not target_dir.is_dir():
        raise RuntimeError(f'Target mod directory does not exist: {target_dir}')

    target_path = target_dir / archive_path.name
    tmp_path = target_dir / f'.{archive_path.name}.tmp'
    try:
        shutil.copy2(archive_path, tmp_path)
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    prefix = f"{meta['id']}_"
    for existing in target_dir.glob(f'{prefix}*.wotmod'):
        if existing.name != archive_path.name:
            existing.unlink()
            print(f'==> Removed previous build: {existing}')

    print(f'==> Deployed ONLY own package to: {target_path}')


def main():
    parser = argparse.ArgumentParser(description='Build, scaffold, and deploy WoT mods.')
    parser.add_argument('--mod', help='Mod directory name under mods/.')
    parser.add_argument('--all', action='store_true', dest='build_all', help='Build all mods.')
    parser.add_argument('--new', dest='new_mod', help='Create a new mod scaffold under mods/.')
    parser.add_argument('--author', default='nosmall', help='Author prefix for --new.')
    parser.add_argument('--skip-tests', action='store_true', help='Skip unit tests.')
    parser.add_argument('--deploy', action='store_true', help='Deploy .wotmod to mods/<version>.')
    parser.add_argument('--deploy-only', action='store_true', help='Deploy existing dist/*.wotmod without rebuilding.')
    args = parser.parse_args()

    if args.new_mod:
        created = create_mod_scaffold(MODS_DIR, args.new_mod, author=args.author)
        print(f'==> Created new mod scaffold: {created}')
        return

    targets = resolve_target_mods(args.mod, args.build_all)
    for mod_name in targets:
        mod_dir = MODS_DIR / mod_name
        meta = load_meta(mod_dir)
        if args.deploy_only:
            archive_path = DIST_DIR / f"{meta['id']}_{meta['version']}.wotmod"
            if not archive_path.is_file():
                raise RuntimeError(f'Missing archive for --deploy-only: {archive_path}')
            deploy_wotmod(meta, archive_path)
            continue

        if not args.skip_tests:
            run_tests(mod_name)
        pyc_root = compile_sources(mod_name, meta)
        pycs = verify_pyc_files(mod_name, pyc_root)
        archive_path = package_wotmod(mod_name, mod_dir, meta, pyc_root, pycs)
        if args.deploy:
            deploy_wotmod(meta, archive_path)

    if not args.deploy_only:
        sync_root_readme_versions()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
