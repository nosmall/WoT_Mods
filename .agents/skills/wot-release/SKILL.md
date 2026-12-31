---
name: wot-release
description: >-
  Guides version bumping, pre-release verification, and publishing unified
  GitHub Releases for the WoT_Mods monorepo (standalone .wotmod, *_with_menu.zip
  with upstream ModsSettingsAPI/ModsListAPI, pack ZIP, WoT_AntiSpy.zip, and
  SHA256SUMS.txt). Use when bumping mod or WoT versions, preparing a release
  commit, or triggering a GitHub Release.
---

# WoT_Mods — Verzování a vydávání GitHub Releases

## 1. Jediný zdroj pravdy (Single Source of Truth)

* Veškeré verze žijí výhradně v `mods/<mod_name>/mod_meta.json` (`version` a `verified_wot_version`).
* `tools/build.py` z nich při kompilaci generuje `_build_meta.py` (`MOD_ID`, `MOD_VERSION`), `meta.xml` a synchronizuje tabulku v kořenovém `README.md`.
* `tools/package_release.py` z nich skládá názvy `.wotmod`, `*_with_menu.zip`, automatický tag `wot-<ver>-rN` i celé CZ/EN Release Notes.
* **Nikdy** nepiš tvrdá čísla verzí do nadpisů README ani do nových docstringů zdrojáků.

## 2. Kdy a jak povyšovat verze (podle situace)

| Situace | Co povýšit | Příkaz |
| --- | --- | --- |
| Oprava chyby / kompatibilita po patchi v `src/` nebo `res/` | `patch` (`X.Y.Z → X.Y.(Z+1)`) | `python tools/bump_version.py <mod> patch` |
| Nová funkce / sběrač / nová volba v UI | `minor` (`X.Y.Z → X.(Y+1).0`) | `python tools/bump_version.py <mod> minor` |
| Zásadní přepis / breaking změna konfigurace | `major` (`X.Y.Z → (X+1).0.0`) | `python tools/bump_version.py <mod> major` |
| Nový patch WoT **bez změny kódu modu** | pouze `verified_wot_version` | `python tools/check_compat.py --all --update-verified` *(nebo `python tools/bump_version.py --wot-version A.B.C.D`)* |
| Změna jen v `extras/wot_antispy/`, `docs/`, `tools/` nebo upstream menu | `version` modů zůstává | Release dostane novou revizi tagu (`wot-<ver>-r(N+1)`) |

## 3. Před-releasová kontrola (povinná před commitem `release:`)

```powershell
# 1. Fail-closed kontrola: zachytí zapomenutý bump po změně src/res i nesoulad README
python tools/bump_version.py --check-release

# 2. Lokální Python 2.7 testy + kompilace všech modů v Dockeru
python tools/build.py --all
```

## 4. Jak vydat nový GitHub Release

Workflow `.github/workflows/release.yml` běží **úsporně** (běžné commity na `main` nespouštějí Docker CI).

### Způsob A — Commit na `main` s prefixem `release:` (výchozí)
1. Po potvrzení od uživatele vytvoř commit s prvním řádkem začínajícím `release:`:
   * Automatický tag podle `verified_wot_version`:
     `git commit -m "release: Auto Collector v0.4.1 — <krátký popis>"` → vytvoří `wot-2.4.2.2-r2` (po novém WoT patchi `wot-<verze>-r1`).
   * Explicitní vlastní tag (začíná `v<číslice>` nebo `wot-`):
     `git commit -m "release: v1.0.0 — <krátký popis>"` → vytvoří tag `v1.0.0`.
2. Pushni na `origin main` (vždy až po výslovném souhlasu uživatele).
3. Sleduj běh: `gh run list --repo nosmall/WoT_Mods --limit 3` a `gh run watch <run_id> --exit-status`.

### Způsob B — Ruční spuštění v GitHub UI / CLI (`workflow_dispatch`)
* V GitHub UI: **Actions → Build & Publish Release Pack → Run workflow** (nebo `gh workflow run release.yml`).
* Volitelné parametry:
  * `tag_name` — vlastní tag (prázdné = automatický `wot-<ver>-rN`),
  * `release_title` — vlastní titulek,
  * `prerelease` — označit jako Pre-release,
  * `allow_unchanged_version` — povolit release i bez bumpu `version` (např. re-bundle kvůli novému upstream `ModsSettingsAPI` / `ModsListAPI`).

## 5. Upstream závislosti v `*_with_menu.zip`

* Konfigurace je v `tools/release_deps.json` (`izeberg/modssettingsapi` + `wot-public-mods/mods-list` → `me.poliroid.modslistapi_` + `net.openwg.gameface_`).
* Ve výchozím nastavení stahuje `"release_tag": "latest"`. Pokud někdy upstream vydá rozbitou verzi, přepni `"release_tag"` na konkrétní ověřený tag (např. `"1.7.2"`).
