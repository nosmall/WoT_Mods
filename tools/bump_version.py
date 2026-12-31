#!/usr/bin/env python3
"""Zero-dependency SemVer bumper, README syncer, and fail-closed release guard.

Keeps mods/<mod>/mod_meta.json as the Single Source of Truth for both mod
`version` (X.Y.Z) and `verified_wot_version` (A.B.C.D), syncs the root
README.md version table, and prevents releasing code changes under src/ or
res/ with a forgotten version bump.
"""

import argparse
import json
import re
import subprocess
import sys

from _common import MOD_NAME_RE, MODS_DIR, ROOT, discover_mods, load_meta
from build import sync_root_readme_versions

SEMVER_RE = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')
WOT_VER_RE = re.compile(r'^\d+\.\d+\.\d+\.\d+$')
CODE_SUBDIRS = ('src', 'res')


def parse_semver(version_str):
    match = SEMVER_RE.match(str(version_str).strip())
    if not match:
        raise ValueError(f'Invalid SemVer version (expected X.Y.Z): {version_str!r}')
    return tuple(int(part) for part in match.groups())


def compute_next_version(current, bump_spec):
    major, minor, patch = parse_semver(current)
    spec = bump_spec.strip().lower()
    if spec == 'patch':
        return f'{major}.{minor}.{patch + 1}'
    if spec == 'minor':
        return f'{major}.{minor + 1}.0'
    if spec == 'major':
        return f'{major + 1}.0.0'
    parse_semver(bump_spec)
    return bump_spec.strip()


def write_meta(mod_dir, meta):
    meta_path = mod_dir / 'mod_meta.json'
    meta_path.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8', newline='\n')


def bump_mod_version(mod_name, bump_spec):
    available = discover_mods()
    if not MOD_NAME_RE.match(mod_name) or mod_name not in available:
        raise RuntimeError(
            f"Unknown mod '{mod_name}'. Available: {', '.join(available)}"
        )
    mod_dir = MODS_DIR / mod_name
    meta = load_meta(mod_dir)
    old_ver = str(meta['version'])
    new_ver = compute_next_version(old_ver, bump_spec)
    if parse_semver(new_ver) <= parse_semver(old_ver):
        raise ValueError(
            f"New version '{new_ver}' must be strictly greater than '{old_ver}'."
        )
    meta['version'] = new_ver
    write_meta(mod_dir, meta)
    print(f'==> [{mod_name}] Bumped version: {old_ver} -> {new_ver}')
    sync_root_readme_versions()


def update_wot_version(wot_version, target_mod=None):
    ver = wot_version.strip()
    if not WOT_VER_RE.match(ver):
        raise ValueError(f'Invalid WoT version (expected A.B.C.D): {wot_version!r}')
    available = discover_mods()
    targets = [target_mod] if target_mod else available
    for mod_name in targets:
        if mod_name not in available:
            raise RuntimeError(
                f"Unknown mod '{mod_name}'. Available: {', '.join(available)}"
            )
        mod_dir = MODS_DIR / mod_name
        meta = load_meta(mod_dir)
        old_wot = str(meta.get('verified_wot_version') or '—')
        if old_wot != ver:
            meta['verified_wot_version'] = ver
            write_meta(mod_dir, meta)
            print(f'==> [{mod_name}] Updated verified_wot_version: {old_wot} -> {ver}')
        else:
            print(f'==> [{mod_name}] verified_wot_version already {ver}')
    sync_root_readme_versions()


def run_git(args):
    return subprocess.run(
        ['git', *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def find_latest_release_tag():
    res = run_git(['describe', '--tags', '--abbrev=0'])
    if res.returncode != 0:
        return ''
    return res.stdout.strip()


def load_meta_at_ref(ref, mod_name):
    res = run_git(['show', f'{ref}:mods/{mod_name}/mod_meta.json'])
    if res.returncode != 0:
        return None
    try:
        return json.loads(res.stdout)
    except ValueError:
        return None


def check_readme_sync():
    readme_path = ROOT / 'README.md'
    if not readme_path.is_file():
        return ['Missing root README.md']
    text = readme_path.read_text(encoding='utf-8')
    errors = []
    for mod_name in discover_mods():
        meta = load_meta(MODS_DIR / mod_name)
        expected_ver = str(meta['version'])
        expected_wot = str(meta.get('verified_wot_version') or '—')
        pattern = re.compile(
            rf'\(`{re.escape(mod_name)}`\)\s*\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|'
        )
        matches = pattern.findall(text)
        if not matches:
            errors.append(f"Mod '{mod_name}' is missing from root README.md overview table.")
            continue
        for found_ver, found_wot in matches:
            if found_ver != expected_ver or found_wot != expected_wot:
                errors.append(
                    f"Root README.md out of sync for '{mod_name}': "
                    f"README has ({found_ver}, WoT {found_wot}), "
                    f"mod_meta.json has ({expected_ver}, WoT {expected_wot}). "
                    'Run: python tools/bump_version.py --sync-only'
                )
    return errors


def check_release_readiness(base_ref='', allow_unchanged=False):
    errors = []
    available = discover_mods()
    for mod_name in available:
        meta = load_meta(MODS_DIR / mod_name)
        try:
            parse_semver(meta['version'])
        except ValueError as exc:
            errors.append(f'[{mod_name}] {exc}')
        wot_ver = str(meta.get('verified_wot_version') or '').strip()
        if wot_ver and not WOT_VER_RE.match(wot_ver):
            errors.append(f"[{mod_name}] Invalid verified_wot_version: {wot_ver!r}")

    errors.extend(check_readme_sync())

    resolved_base = base_ref.strip() or find_latest_release_tag()
    if not resolved_base:
        print('==> [check-release] No previous Git tag found; skipping diff version guard.')
    else:
        print(f'==> [check-release] Comparing mod sources against base tag/ref: {resolved_base}')
        for mod_name in available:
            old_meta = load_meta_at_ref(resolved_base, mod_name)
            cur_meta = load_meta(MODS_DIR / mod_name)
            if old_meta is None:
                print(f'  [NEW] {mod_name} v{cur_meta["version"]} (added since {resolved_base})')
                continue

            old_ver = str(old_meta.get('version', '0.0.0'))
            cur_ver = str(cur_meta['version'])
            if parse_semver(cur_ver) < parse_semver(old_ver):
                errors.append(
                    f"[{mod_name}] Version downgraded ({old_ver} -> {cur_ver}) since {resolved_base}."
                )
                continue

            diff_paths = [f'mods/{mod_name}/{sub}' for sub in CODE_SUBDIRS]
            diff_res = run_git(['diff', '--name-only', resolved_base, '--', *diff_paths])
            if diff_res.returncode != 0:
                errors.append(
                    f'[{mod_name}] git diff against {resolved_base} failed: {diff_res.stderr.strip()}'
                )
                continue
            changed_files = [line.strip() for line in diff_res.stdout.splitlines() if line.strip()]
            if not changed_files:
                print(f'  [OK]  {mod_name} v{cur_ver} (no src/res changes since {resolved_base})')
                continue

            if parse_semver(cur_ver) == parse_semver(old_ver):
                msg = (
                    f"[{mod_name}] {len(changed_files)} file(s) changed under src/res since "
                    f"'{resolved_base}' (e.g. {changed_files[0]}), but version in mod_meta.json "
                    f"is still '{cur_ver}'. Run: python tools/bump_version.py {mod_name} patch|minor|major"
                )
                if allow_unchanged:
                    print(f'  [WARN] {msg} (allowed via --allow-unchanged)')
                else:
                    errors.append(msg)
            else:
                print(f'  [OK]  {mod_name} bumped {old_ver} -> {cur_ver} ({len(changed_files)} file(s) changed)')

    if errors:
        print('\nRelease version guard FAILED:', file=sys.stderr)
        for err in errors:
            print(f'  - {err}', file=sys.stderr)
        raise SystemExit(1)

    print('==> [check-release] All version metadata and README tables are consistent.')


def main():
    parser = argparse.ArgumentParser(
        description='Bump mod SemVer / verified WoT version and guard releases.'
    )
    parser.add_argument('mod', nargs='?', help='Mod directory name under mods/ (for bumping).')
    parser.add_argument('bump', nargs='?', help='Bump kind: patch, minor, major, or explicit X.Y.Z.')
    parser.add_argument('--wot-version', help='Set verified_wot_version (A.B.C.D) in mod_meta.json.')
    parser.add_argument('--mod', dest='target_mod', help='Limit --wot-version to a single mod.')
    parser.add_argument('--sync-only', action='store_true', help='Only sync root README.md table from mod_meta.json.')
    parser.add_argument('--check-release', action='store_true', help='Fail if changed mods forgot to bump version or README is out of sync.')
    parser.add_argument('--base-ref', default='', help='Override base Git tag/ref for --check-release.')
    parser.add_argument('--allow-unchanged', action='store_true', help='Allow src/res changes without version bump (warn only).')
    args = parser.parse_args()

    if args.check_release:
        check_release_readiness(base_ref=args.base_ref, allow_unchanged=args.allow_unchanged)
        return
    if args.sync_only:
        sync_root_readme_versions()
        return
    if args.wot_version:
        update_wot_version(args.wot_version, target_mod=args.target_mod)
        return
    if args.mod and args.bump:
        bump_mod_version(args.mod, args.bump)
        return

    parser.print_help()
    sys.exit(2)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
