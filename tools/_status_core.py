#!/usr/bin/env python3
"""Pure Core evaluation and formatting helpers for tools/check_status.py.

Contains zero filesystem, network, or subprocess I/O so every verdict rule
and output format can be verified quickly with standalone unit tests.
"""

import re

STATUS_UP_TO_DATE = 'UP_TO_DATE'
STATUS_RELEASE_NEEDED = 'RELEASE_NEEDED'
STATUS_ACTION_NEEDED = 'ACTION_NEEDED'

EXIT_UP_TO_DATE = 0
EXIT_RELEASE_NEEDED = 10
EXIT_ACTION_NEEDED = 20

_STATUS_EXIT = {
    STATUS_UP_TO_DATE: EXIT_UP_TO_DATE,
    STATUS_RELEASE_NEEDED: EXIT_RELEASE_NEEDED,
    STATUS_ACTION_NEEDED: EXIT_ACTION_NEEDED,
}

_STATUS_LABEL_CS = {
    STATUS_UP_TO_DATE: 'AKTUALNI',
    STATUS_RELEASE_NEEDED: 'VYDAT RELEASE',
    STATUS_ACTION_NEEDED: 'VYZADUJE UPRAVU',
}

_STATUS_SEVERITY = {
    STATUS_UP_TO_DATE: 0,
    STATUS_RELEASE_NEEDED: 1,
    STATUS_ACTION_NEEDED: 2,
}

_SEMVER_RE = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')
_REPO_HTTPS_RE = re.compile(r'github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$')
_LOG_CLIENT_VER_RE = re.compile(r'\bWoT\s+Client(?:\s+version)?\s*[:=]?\s*(\d+\.\d+\.\d+\.\d+)\b', re.IGNORECASE)
_LOG_ERROR_RE = re.compile(r'\b(ERROR|CRITICAL|Traceback|Exception|Failed to)\b', re.IGNORECASE)
_TRACEBACK_START_RE = re.compile(r'Traceback \(most recent call last\):')


def _parse_semver_tuple(ver):
    if not ver:
        return None
    match = _SEMVER_RE.match(str(ver).strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _upgrade_status(current, candidate):
    if _STATUS_SEVERITY[candidate] > _STATUS_SEVERITY[current]:
        return candidate
    return current


def _add_unique(items, value):
    if value and value not in items:
        items.append(value)


def parse_repo_slug_from_remote(remote_url, default='nosmall/WoT_Mods'):
    """Extract 'owner/repo' from an HTTPS or SSH GitHub remote URL."""
    url = str(remote_url or '').strip()
    if not url:
        return default
    match = _REPO_HTTPS_RE.search(url)
    if match:
        return match.group(1)
    return default


def scan_game_log_lines(lines, mod_markers, max_issues=10):
    """Scan game.log lines for client version and mod-related errors/tracebacks."""
    markers_lower = tuple(m.lower() for m in mod_markers if m)
    issues = []
    client_version = None
    buffered = []
    for line_no, raw_line in enumerate(lines, start=1):
        line = str(raw_line).rstrip('\r\n')
        if client_version is None and line_no <= 200:
            ver_match = _LOG_CLIENT_VER_RE.search(line)
            if ver_match:
                client_version = ver_match.group(1)
        buffered.append((line_no, line))
        if len(buffered) > 25:
            buffered.pop(0)
        if len(issues) >= max_issues:
            continue
        low = line.lower()
        if not markers_lower or not any(m in low for m in markers_lower):
            continue
        if _LOG_ERROR_RE.search(line):
            entry = {'line': line_no, 'text': line.strip()[:220]}
            tb_lines = []
            for b_no, b_text in reversed(buffered[:-1]):
                if _TRACEBACK_START_RE.search(b_text):
                    tb_lines.append(f'L{b_no}: {b_text.strip()[:140]}')
                    break
                if len(tb_lines) < 2 and b_text.strip():
                    tb_lines.append(f'L{b_no}: {b_text.strip()[:140]}')
            if tb_lines:
                entry['context'] = list(reversed(tb_lines))
            issues.append(entry)
    return {'client_version': client_version, 'issues': issues}


def _match_error_for_mod(errors, mod_name):
    token_bracket = f'[{mod_name}]'
    token_quote = f"'{mod_name}'"
    return [e for e in errors if token_bracket in e or token_quote in e]


def _evaluate_mod(mod, game_info, compat_info, github_info, meta_errors):
    name = mod['name']
    ver = str(mod.get('version') or '')
    base_ver = mod.get('base_version')
    verified_wot = str(mod.get('verified_wot_version') or '')
    changed_code = list(mod.get('changed_code_files') or [])
    changed_schema = bool(mod.get('changed_schema', False))
    is_new = bool(mod.get('is_new', False))
    deployed = list(mod.get('deployed_versions') or [])

    verdict = STATUS_UP_TO_DATE
    actions = []
    releases = []
    warnings = []

    compat_entry = (compat_info.get('mods') or {}).get(name) or {}
    compat_status = compat_info.get('status', 'skipped')
    crit_fails = list(compat_entry.get('critical_failures') or [])
    feat_warns = list(compat_entry.get('feature_warnings') or [])

    if compat_status != 'skipped':
        if compat_entry.get('has_checks') is False:
            warnings.append(
                f'[{name}] Chybi compat_checks.json — po WoT patchi nebude kontrolovano API.'
            )
        if crit_fails:
            verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
            actions.append(
                f'[{name}] Kriticka API nekompatibilita ({len(crit_fails)}x) — nutna oprava kodu.'
            )
        if feat_warns:
            verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
            actions.append(
                f'[{name}] Funkcni API zmena ({len(feat_warns)}x) — nutna kontrola/uprava.'
            )

    cur_tuple = _parse_semver_tuple(ver)
    base_tuple = _parse_semver_tuple(base_ver)
    if cur_tuple is None:
        verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
        actions.append(f'[{name}] Neplatna SemVer verze: {ver!r}.')
    elif not is_new and base_tuple is not None:
        if cur_tuple < base_tuple:
            verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
            actions.append(f'[{name}] Downgrade verze ({base_ver} -> {ver}).')
        elif changed_code and cur_tuple == base_tuple:
            verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
            actions.append(
                f'[{name}] {len(changed_code)} zmenenych souboru v src/res bez povyseni verze (stale {ver}).'
            )
        elif cur_tuple > base_tuple:
            verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
            releases.append(f'[{name}] Verze povysena {base_ver} -> {ver}, ceka na release.')
    elif is_new:
        verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
        releases.append(f'[{name}] Novy mod v{ver}, ceka na release.')

    if changed_schema and verdict != STATUS_ACTION_NEEDED:
        verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
        releases.append(f'[{name}] Zmeneno config_schema.json od posledniho tagu.')

    for err in meta_errors:
        verdict = _upgrade_status(verdict, STATUS_ACTION_NEEDED)
        actions.append(err)

    manifest_mods = github_info.get('manifest_mods') or {}
    if github_info.get('manifest_loaded') and name in manifest_mods:
        pub_ver = manifest_mods[name].get('version')
        pub_tuple = _parse_semver_tuple(pub_ver)
        if cur_tuple is not None and pub_tuple is not None and cur_tuple > pub_tuple:
            verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
            releases.append(
                f'[{name}] Lokalni verze v{ver} > publikovana GitHub v{pub_ver}.'
            )
    elif github_info.get('manifest_loaded') and name not in manifest_mods:
        verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
        releases.append(f'[{name}] Chybi v poslednim GitHub manifest.json.')

    game_ver = game_info.get('game_version')
    wot_mismatch = bool(game_info.get('available') and game_ver and verified_wot != game_ver)
    if wot_mismatch and not crit_fails and not feat_warns:
        verdict = _upgrade_status(verdict, STATUS_RELEASE_NEEDED)
        if compat_status == 'ok':
            releases.append(
                f'[{name}] Novy WoT {game_ver} (verified {verified_wot}), API checks OK -> smoke-test + --update-verified + release.'
            )
        else:
            releases.append(
                f'[{name}] Novy WoT {game_ver} (verified {verified_wot}), API checks preskoceny ({compat_info.get("reason", "?")}).'
            )

    deploy_state = 'unknown'
    if game_info.get('available') and game_ver:
        if ver in deployed and len(deployed) == 1:
            deploy_state = 'ok'
        elif ver in deployed and len(deployed) > 1:
            deploy_state = 'duplicate'
            warnings.append(
                f'[{name}] Ve hre jsou vice nez jedna verze ({", ".join(deployed)}).'
            )
        elif deployed:
            deploy_state = 'outdated'
            warnings.append(
                f'[{name}] Ve hre je stara verze ({", ".join(deployed)}), lokalne v{ver}.'
            )
        else:
            deploy_state = 'missing'
            warnings.append(
                f'[{name}] Neni nasazen ve hre (WoT {game_ver}).'
            )

    return {
        'name': name,
        'id': mod.get('id', ''),
        'version': ver,
        'base_version': base_ver,
        'verified_wot_version': verified_wot,
        'wot_mismatch': wot_mismatch,
        'changed_code_files': changed_code,
        'changed_schema': changed_schema,
        'is_new': is_new,
        'compat_status': 'skipped' if compat_status == 'skipped' else ('ok' if not (crit_fails or feat_warns) else 'fail'),
        'critical_failures': crit_fails,
        'feature_warnings': feat_warns,
        'deploy_state': deploy_state,
        'deployed_versions': deployed,
        'verdict': verdict,
        'actions': actions,
        'releases': releases,
        'warnings': warnings,
    }


def evaluate_status(snapshot):
    """Evaluate a collected repository/game/network snapshot into a status verdict."""
    game = snapshot.get('game') or {}
    compat = snapshot.get('compat') or {'status': 'skipped', 'reason': 'not run', 'mods': {}}
    git = snapshot.get('git') or {}
    mods = list(snapshot.get('mods') or [])
    manager = snapshot.get('manager') or {'present': False}
    extras = list(snapshot.get('extras') or [])
    meta_errs = snapshot.get('metadata_errors') or {}
    github = snapshot.get('github') or {'checked': False}
    upstream = snapshot.get('upstream_deps') or {'checked': False, 'items': []}
    game_log = snapshot.get('game_log') or {'checked': False, 'issues': []}

    readme_errors = list(meta_errs.get('readme_errors') or [])
    schema_errors = list(meta_errs.get('schema_errors') or [])
    other_meta_errors = list(meta_errs.get('meta_errors') or [])

    overall = STATUS_UP_TO_DATE
    action_items = []
    release_reasons = []
    warnings = []
    notes = []
    commands = []
    mod_reports = []

    needs_bump_mods = []
    failed_compat_mods = []
    needs_deploy = False
    wot_patch_only = False
    upstream_only = False

    for mod in mods:
        specific_errs = (
            _match_error_for_mod(readme_errors, mod['name'])
            + _match_error_for_mod(schema_errors, mod['name'])
            + _match_error_for_mod(other_meta_errors, mod['name'])
        )
        mr = _evaluate_mod(mod, game, compat, github, specific_errs)
        mod_reports.append(mr)
        overall = _upgrade_status(overall, mr['verdict'])
        for item in mr['actions']:
            _add_unique(action_items, item)
        for item in mr['releases']:
            _add_unique(release_reasons, item)
        for item in mr['warnings']:
            _add_unique(warnings, item)
        if mr['critical_failures'] or mr['feature_warnings']:
            _add_unique(failed_compat_mods, mr['name'])
        if mr['changed_code_files'] and not mr['is_new']:
            cur_t = _parse_semver_tuple(mr['version'])
            base_t = _parse_semver_tuple(mr['base_version'])
            if cur_t is not None and base_t is not None and cur_t == base_t:
                _add_unique(needs_bump_mods, mr['name'])
        if mr['deploy_state'] in ('missing', 'outdated', 'duplicate'):
            needs_deploy = True
        if mr['wot_mismatch'] and not mr['critical_failures'] and not mr['feature_warnings']:
            wot_patch_only = True

    unmatched_meta = []
    for err in readme_errors + schema_errors + other_meta_errors:
        if not any(err in mr['actions'] for mr in mod_reports):
            unmatched_meta.append(err)
    for err in unmatched_meta:
        overall = _upgrade_status(overall, STATUS_ACTION_NEEDED)
        _add_unique(action_items, err)

    mgr_verdict = STATUS_UP_TO_DATE
    mgr_needs_bump = False
    if manager.get('present'):
        mgr_ver = str(manager.get('version') or '')
        mgr_base = manager.get('base_version')
        mgr_changed = list(manager.get('changed_files') or [])
        mgr_winres = list(manager.get('winres_errors') or [])
        mgr_new = bool(manager.get('is_new', False))
        cur_t = _parse_semver_tuple(mgr_ver)
        base_t = _parse_semver_tuple(mgr_base)
        for err in mgr_winres:
            mgr_verdict = _upgrade_status(mgr_verdict, STATUS_ACTION_NEEDED)
            _add_unique(action_items, err)
        if cur_t is None:
            mgr_verdict = _upgrade_status(mgr_verdict, STATUS_ACTION_NEEDED)
            _add_unique(action_items, f'[manager] Neplatna SemVer verze: {mgr_ver!r}.')
        elif mgr_new:
            mgr_verdict = _upgrade_status(mgr_verdict, STATUS_RELEASE_NEEDED)
            _add_unique(release_reasons, f'[manager] Novy Manager v{mgr_ver}, ceka na release.')
        elif base_t is not None:
            if cur_t < base_t:
                mgr_verdict = _upgrade_status(mgr_verdict, STATUS_ACTION_NEEDED)
                _add_unique(action_items, f'[manager] Downgrade verze ({mgr_base} -> {mgr_ver}).')
            elif mgr_changed and cur_t == base_t:
                mgr_verdict = _upgrade_status(mgr_verdict, STATUS_ACTION_NEEDED)
                mgr_needs_bump = True
                _add_unique(
                    action_items,
                    f'[manager] {len(mgr_changed)} zmenenych souboru bez povyseni verze (stale {mgr_ver}).',
                )
            elif cur_t > base_t:
                mgr_verdict = _upgrade_status(mgr_verdict, STATUS_RELEASE_NEEDED)
                _add_unique(release_reasons, f'[manager] Verze povysena {mgr_base} -> {mgr_ver}, ceka na release.')
        pub_mgr_ver = github.get('manifest_manager_version')
        pub_mgr_t = _parse_semver_tuple(pub_mgr_ver)
        if github.get('manifest_loaded') and cur_t is not None and pub_mgr_t is not None and cur_t > pub_mgr_t:
            mgr_verdict = _upgrade_status(mgr_verdict, STATUS_RELEASE_NEEDED)
            _add_unique(release_reasons, f'[manager] Lokalni verze v{mgr_ver} > publikovana GitHub v{pub_mgr_ver}.')
        overall = _upgrade_status(overall, mgr_verdict)

    for extra in extras:
        ex_changed = list(extra.get('changed_files') or [])
        if ex_changed:
            overall = _upgrade_status(overall, STATUS_RELEASE_NEEDED)
            _add_unique(
                release_reasons,
                f"[{extra['name']}] {len(ex_changed)} zmenenych souboru od posledniho tagu.",
            )

    outdated_upstream = [it for it in (upstream.get('items') or []) if it.get('outdated')]
    non_upstream_releases = list(release_reasons)
    for item in outdated_upstream:
        overall = _upgrade_status(overall, STATUS_RELEASE_NEEDED)
        _add_unique(
            release_reasons,
            f"[upstream] {item['name']}: release ma {item.get('published_tag') or '?'}, "
            f"upstream ma {item.get('latest_tag') or '?'}.",
        )
    if outdated_upstream and not non_upstream_releases:
        upstream_only = True

    if game.get('available'):
        cfg_wot = str(game.get('config_wot_version') or '').strip()
        game_ver = str(game.get('game_version') or '').strip()
        if cfg_wot and game_ver and '<CHANGE_ME' not in cfg_wot and cfg_wot != game_ver:
            _add_unique(
                warnings,
                f'config.local.json ma wot_version={cfg_wot}, ale version.xml ma {game_ver}.',
            )
    elif game.get('error'):
        _add_unique(warnings, f"Hra nedetekovana: {game['error']}")

    if compat.get('status') == 'skipped' and compat.get('reason'):
        _add_unique(notes, f"API compat kontrola preskocena ({compat['reason']}).")
    if github.get('checked') and github.get('error'):
        _add_unique(warnings, f"GitHub release check nedostupny: {github['error']}")
    if upstream.get('checked') and upstream.get('error'):
        _add_unique(warnings, f"Upstream menu check nedostupny: {upstream['error']}")

    base_tag = git.get('base_tag') or ''
    gh_tag = github.get('latest_tag') or ''
    if base_tag and gh_tag and base_tag != gh_tag:
        _add_unique(notes, f'Lokalni tag {base_tag} se lisi od GitHub latest {gh_tag}.')

    commits_since = int(git.get('commits_since_tag') or 0)
    if commits_since > 0 and not release_reasons and not action_items:
        _add_unique(
            notes,
            f'Od tagu {base_tag} pribylo {commits_since} commit(u) bez zmeny verze mod/manager (pravdepodobne docs/CI).',
        )
    dirty_files = list(git.get('dirty_files') or [])
    if dirty_files:
        _add_unique(notes, f'Pracovni strom obsahuje {len(dirty_files)} necommitnutych zmen.')

    log_issues = list(game_log.get('issues') or [])
    if log_issues:
        _add_unique(warnings, f'game.log obsahuje {len(log_issues)} chybovych radku pro nase mody.')

    if failed_compat_mods:
        for m in failed_compat_mods:
            _add_unique(commands, f'python tools/check_compat.py --mod {m}')
        _add_unique(notes, 'Viz postup opravy: docs/03_PATCH_UPDATE_RUNBOOK.md')
    if needs_bump_mods:
        for m in needs_bump_mods:
            _add_unique(commands, f'python tools/bump_version.py {m} patch')
    if mgr_needs_bump:
        _add_unique(commands, 'python tools/bump_version.py manager patch')
    if readme_errors:
        _add_unique(commands, 'python tools/bump_version.py --sync-only')
    if wot_patch_only and overall != STATUS_ACTION_NEEDED:
        _add_unique(commands, 'python tools/build.py --all --deploy  # pri zavrene hre, pak kratky smoke-test')
        _add_unique(commands, 'python tools/check_compat.py --all --update-verified')
    elif needs_deploy:
        _add_unique(commands, 'python tools/build.py --all --deploy  # pri zavrene hre')

    if overall == STATUS_RELEASE_NEEDED:
        _add_unique(commands, 'python tools/bump_version.py --check-release')
        _add_unique(commands, 'python -m unittest discover -s tools/tests -v')
        _add_unique(commands, 'python tools/build.py --all')
        if upstream_only:
            _add_unique(commands, 'gh workflow run release.yml -f allow_unchanged_version=true')
        else:
            _add_unique(commands, 'git commit -m "release: <kratky popis>"  # pak git push origin main')

    return {
        'overall_status': overall,
        'status_label_cs': _STATUS_LABEL_CS[overall],
        'exit_code': _STATUS_EXIT[overall],
        'game': game,
        'compat_status': compat.get('status', 'skipped'),
        'compat_reason': compat.get('reason', ''),
        'git': git,
        'mods': mod_reports,
        'manager': manager,
        'manager_verdict': mgr_verdict,
        'extras': extras,
        'github': github,
        'upstream_deps': upstream,
        'game_log': game_log,
        'action_items': action_items,
        'release_reasons': release_reasons,
        'warnings': warnings,
        'notes': notes,
        'recommended_commands': commands,
    }


def format_human_report(evaluation):
    """Render a concise Czech status report safe for Windows PowerShell output."""
    status = evaluation['overall_status']
    label = evaluation['status_label_cs']
    game = evaluation.get('game') or {}
    git = evaluation.get('git') or {}
    github = evaluation.get('github') or {}
    lines = [
        '=' * 68,
        f'WoT_Mods Stav: {label} ({status}, exit={evaluation["exit_code"]})',
        '=' * 68,
    ]
    game_str = f"WoT {game['game_version']}" if game.get('game_version') else 'nedetekovana'
    tag_str = git.get('base_tag') or '(zadny tag)'
    gh_str = github.get('latest_tag') if github.get('latest_tag') else ('offline' if not github.get('checked') else 'nedostupny')
    lines.append(f'Hra: {game_str} | Lokalni tag: {tag_str} | GitHub latest: {gh_str}')
    lines.append(f'API compat: {evaluation["compat_status"]}' + (f' ({evaluation["compat_reason"]})' if evaluation.get('compat_reason') else ''))

    lines.append('')
    lines.append('Mody:')
    for mod in evaluation.get('mods') or []:
        tag = '[OK]' if mod['verdict'] == STATUS_UP_TO_DATE else ('[RELEASE]' if mod['verdict'] == STATUS_RELEASE_NEEDED else '[ACTION]')
        compat_txt = 'OK' if mod['compat_status'] == 'ok' else ('FAIL' if mod['compat_status'] == 'fail' else 'SKIP')
        deploy_txt = mod['deploy_state'] if mod['deploy_state'] != 'unknown' else '-'
        lines.append(
            f"  {tag:9s} {mod['name']} v{mod['version']} (WoT {mod['verified_wot_version']}) "
            f"| API={compat_txt} | deploy={deploy_txt}"
        )
        for detail in mod['critical_failures']:
            lines.append(f"            FAIL: {detail['feature']} ({detail['path']}): {', '.join(detail['errors'])}")
        for detail in mod['feature_warnings']:
            lines.append(f"            WARN: {detail['feature']} ({detail['path']}): {', '.join(detail['errors'])}")

    manager = evaluation.get('manager') or {}
    if manager.get('present'):
        m_v = evaluation['manager_verdict']
        m_tag = '[OK]' if m_v == STATUS_UP_TO_DATE else ('[RELEASE]' if m_v == STATUS_RELEASE_NEEDED else '[ACTION]')
        lines.append(f"  {m_tag:9s} manager v{manager.get('version')} (zmen={len(manager.get('changed_files') or [])})")
    for ex in evaluation.get('extras') or []:
        ex_changed = len(ex.get('changed_files') or [])
        ex_tag = '[RELEASE]' if ex_changed else '[OK]'
        lines.append(f"  {ex_tag:9s} {ex['name']} (zmen={ex_changed})")

    upstream = evaluation.get('upstream_deps') or {}
    if upstream.get('checked') and not upstream.get('error') and upstream.get('items'):
        lines.append('')
        lines.append('Upstream menu:')
        for it in upstream['items']:
            u_tag = '[RELEASE]' if it.get('outdated') else '[OK]'
            lines.append(
                f"  {u_tag:9s} {it['name']}: release={it.get('published_tag') or '?'} | upstream={it.get('latest_tag') or '?'}"
            )

    game_log = evaluation.get('game_log') or {}
    if game_log.get('checked'):
        issues = game_log.get('issues') or []
        if issues:
            lines.append('')
            lines.append(f'game.log: [WARN] {len(issues)} chybovych radku pro nase mody')
            for issue in issues[:5]:
                lines.append(f"  L{issue['line']}: {issue['text']}")
        else:
            lines.append('')
            lines.append('game.log: [OK] zadne chyby nasich modu')

    if evaluation.get('action_items'):
        lines.append('')
        lines.append('Vyzaduje upravu:')
        for item in evaluation['action_items']:
            lines.append(f'  [ACTION]  {item}')
    if evaluation.get('release_reasons'):
        lines.append('')
        lines.append('Duvody pro release:')
        for item in evaluation['release_reasons']:
            lines.append(f'  [RELEASE] {item}')
    if evaluation.get('warnings'):
        lines.append('')
        lines.append('Upozorneni:')
        for item in evaluation['warnings']:
            lines.append(f'  [WARN]    {item}')
    if evaluation.get('notes'):
        lines.append('')
        lines.append('Poznamky:')
        for item in evaluation['notes']:
            lines.append(f'  [INFO]    {item}')
    if evaluation.get('recommended_commands'):
        lines.append('')
        lines.append('Doporucene prikazy:')
        for cmd in evaluation['recommended_commands']:
            lines.append(f'  > {cmd}')
    return '\n'.join(lines)


def format_ai_brief(evaluation):
    """Render an ultra-compact problem-only brief to minimize AI token usage."""
    status = evaluation['overall_status']
    if status == STATUS_UP_TO_DATE and not (evaluation.get('game_log') or {}).get('issues'):
        return 'STATUS: UP_TO_DATE (no AI action needed)'

    game = evaluation.get('game') or {}
    git = evaluation.get('git') or {}
    out = [
        f"STATUS: {status} (exit={evaluation['exit_code']})",
        f"ENV: wot={game.get('game_version') or 'unknown'} base_tag={git.get('base_tag') or 'none'} compat={evaluation['compat_status']}",
    ]
    for item in evaluation.get('action_items') or []:
        out.append(f'ACTION: {item}')
    for mod in evaluation.get('mods') or []:
        for detail in mod['critical_failures']:
            out.append(f"COMPAT_FAIL[{mod['name']}]: {detail['path']} :: {'; '.join(detail['errors'])}")
        for detail in mod['feature_warnings']:
            out.append(f"COMPAT_WARN[{mod['name']}]: {detail['path']} :: {'; '.join(detail['errors'])}")
    for item in evaluation.get('release_reasons') or []:
        out.append(f'RELEASE: {item}')
    for issue in ((evaluation.get('game_log') or {}).get('issues') or [])[:5]:
        out.append(f"LOG L{issue['line']}: {issue['text']}")
    for cmd in (evaluation.get('recommended_commands') or [])[:5]:
        out.append(f'CMD: {cmd}')
    return '\n'.join(out)
