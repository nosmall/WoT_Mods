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

* Veškeré verze modů žijí výhradně v `mods/<mod_name>/mod_meta.json` (`version` a `verified_wot_version`); verze GUI správce žije v `extras/wot_mods_manager/manager_meta.json`.
* `tools/build.py` z nich při kompilaci generuje `_build_meta.py` (`MOD_ID`, `MOD_VERSION`), `meta.xml` a synchronizuje tabulku v kořenovém `README.md`.
* `tools/package_release.py` (s `tools/_manifest.py`) z nich skládá názvy `.wotmod`, `*_with_menu.zip`, `menu_dependencies.zip`, `manifest.json` (včetně `config_schema` ze souborů `mods/<mod>/config_schema.json`), automatický tag `wot-<ver>-rN`, balí `Nosmall_WoT_Mods_Manager.zip` (přes `--manager-exe`, bez holého `.exe` v release) i celé CZ/EN Release Notes.
* **Povinná synchronizace nastavení:** Pokud se v některém modu změní `DEFAULT_CONFIG`, musí se současně aktualizovat `mods/<mod>/config_schema.json` (ověřeno přes `--check-release` i unit testy).
* Povýšení verze GUI správce: `python tools/bump_version.py manager patch|minor|major`.
* **Nikdy** nepiš tvrdá čísla verzí do nadpisů README ani do nových docstringů zdrojáků.

## 2. Kdy a jak povyšovat verze (podle situace)

| Situace | Co povýšit | Příkaz |
| --- | --- | --- |
| Oprava chyby / kompatibilita po patchi v `src/` nebo `res/` | `patch` (`X.Y.Z → X.Y.(Z+1)`) | `python tools/bump_version.py <mod> patch` |
| Nová funkce / sběrač / nová volba v UI | `minor` (`X.Y.Z → X.(Y+1).0`) | `python tools/bump_version.py <mod> minor` |
| Zásadní přepis / breaking změna konfigurace | `major` (`X.Y.Z → (X+1).0.0`) | `python tools/bump_version.py <mod> major` |
| Nový patch WoT **bez změny kódu modu** | pouze `verified_wot_version` | `python tools/check_compat.py --all --update-verified` *(nebo `python tools/bump_version.py --wot-version A.B.C.D`)* |
| Změna jen v `extras/wot_antispy/`, `docs/`, `tools/` nebo upstream menu | `version` modů zůstává | Release dostane novou revizi tagu (`wot-<ver>-r(N+1)`) |
| Přidání / úprava / odebrání modu (včetně `config_schema.json`) bez změny GUI | `version` modu; **`manager_meta.json` neměnit** | Stávající Manager u hráčů načte vše dynamicky z `manifest.json` (nevyskočí falešná notifikace aktualizace `.exe`) |
| Změna kódu / UI / assetů v `extras/wot_mods_manager/` | `version` Manageru (`patch\|minor\|major`) | `python tools/bump_version.py manager patch\|minor\|major` (zobrazí u hráčů banner + 1-Click Self-Update) |
| Breaking změna `manifest.json` nebo nový typ pole v `config_schema.json` mimo `bool\|select\|number\|integer\|hotkey` | `version` **i** `min_manager_version` | Ručně upravit `min_manager_version` v `extras/wot_mods_manager/manager_meta.json` (starší Manager zobrazí povinnou výzvu bez křížku) |

## 3. Před-releasová kontrola (povinná před commitem `release:`)

```powershell
# 0. Rychlý read-only přehled stavu (WoT, compat, git diff, GitHub release, upstream menu)
python tools/check_status.py --fast

# 1. Fail-closed kontrola: zachytí zapomenutý bump po změně src/res, nesoulad README i rozjetý config_schema.json
python tools/bump_version.py --check-release

# 2. Unit testy release nástrojů (včetně AST kontroly DEFAULT_CONFIG <-> config_schema.json)
python -m unittest discover -s tools/tests -v

# 3. Lokální Python 2.7 testy + kompilace všech modů v Dockeru
python tools/build.py --all
```

* Exit kódy `python tools/check_status.py`: `0` = aktuální, `10` = vydat release, `20` = vyžaduje úpravu kódu/metadat. Pokud se lokální tag liší od GitHub latest release, stáhni tagy přes `git fetch --tags`.
* **Nový mod (`tools/build.py --new <mod_name>`):** `check_status.py` i `check_compat.py` jej objeví automaticky přes `discover_mods()`, ale před prvním releasem je nutné vyplnit `mods/<mod_name>/compat_checks.json` (všechny použité WoT `.pyc` symboly a metody), udržovat `mods/<mod_name>/config_schema.json` 1:1 s `DEFAULT_CONFIG`, doplnit `summary_cs`/`summary_en` v `mod_meta.json` a přidat řádek do tabulky v kořenovém `README.md` (CZ i EN). Nový externí nástroj pod `extras/` (mimo `wot_mods_manager` a `wot_antispy`) je nutné zaregistrovat v `tools/release_deps.json` / `tools/check_status.py`.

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

* **Retence GitHub Releases:** Workflow po úspěšném publikování automaticky ponechává poslední **3** GitHub Releases a starší maže (bez `--cleanup-tag`, takže Git tagy zůstávají zachovány pro číslování `-rN` a `bump_version.py --check-release`).

## 5. Upstream závislosti v `*_with_menu.zip`

* Konfigurace je v `tools/release_deps.json` (`izeberg/modssettingsapi` + `wot-public-mods/mods-list` → `me.poliroid.modslistapi_` + `net.openwg.gameface_`).
* Ve výchozím nastavení stahuje `"release_tag": "latest"`. Pokud někdy upstream vydá rozbitou verzi, přepni `"release_tag"` na konkrétní ověřený tag (např. `"1.7.2"`).

## 6. Nosmall WoT Mods Manager — self-update a dynamické mody

* **100 % datově řízený (univerzální):** V Go ani JS/HTML kódu Manageru nejsou natvrdo žádné konkrétní mody. Nový mod se po přidání do `mods/<slug>/` (`mod_meta.json` + `config_schema.json`) a vydání release automaticky objeví u hráčů včetně instalace, aktualizace, odinstalace i editoru nastavení. Odebraný mod se hráčům s lokální kopií označí jako `Pouze lokálně` s možností odinstalace.
* **Notifikace a 1-Click Self-Update:**
  1. Manager při startu porovnává svou zapečenou verzi (`guiVersion`) s `manifest.manager.version` a `manifest.min_manager_version`.
  2. Při `manifest.manager.version > guiVersion` se zobrazí horní banner s tlačítky `Aktualizovat`, `Co je nového` a `×` (přeskočit tuto verzi). Pokud `guiVersion < min_manager_version`, banner je povinný (bez možnosti přeskočit).
  3. Self-update stáhne `Nosmall_WoT_Mods_Manager.zip` (pouze z povolených GitHub HTTPS hostů), ověří **SHA-256** ZIPu, vybalí `.exe.new`, ověří **SHA-256** vnitřního `.exe` i Windows PE hlavičku (`MZ`), atomicky provede Windows rename-trick (`.exe → .exe.old`, `.exe.new → .exe` s automatickým rollbackem při chybě), spustí novou instanci a ta při startu uklidí `.exe.old`.
  4. Pokud složka s `.exe` nemá práva zápisu (např. `Program Files`), Manager automaticky nabídne otevření GitHub Release v prohlížeči.
* **Podporované typy polí v `config_schema.json`:** `bool`, `select`, `number`, `integer`, `hotkey`. Pokud bude někdy potřeba nový typ prvku, musí se přidat do Go/JS editoru i zvednout `version` a `min_manager_version` v `manager_meta.json`.
* **Kaskáda načítání schématu (včetně před-konfigurace před prvním spuštěním hry):** `manifest.json` (online) → `config_schema.json` uvnitř `.wotmod` (offline, přibaluje `tools/build.py` jako `ZIP_STORED`) → automatické `inferred` schéma z lokálního `config.json`.
