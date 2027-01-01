# WoT_Mods

[![Latest Release](https://img.shields.io/github/v/release/nosmall/WoT_Mods?label=Download%20Latest&color=2ea44f)](https://github.com/nosmall/WoT_Mods/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Česky](#česky) | [English](#english)

---

## Česky

Monorepo open-source garážových modů pro **World of Tanks** (kompilace do Python 2.7.18 přes Docker, balení do nekomprimovaného `ZIP_STORED` `.wotmod`).

### Stažení (GitHub Releases)

Hotové balíčky najdeš na stránce **[Latest Release](https://github.com/nosmall/WoT_Mods/releases/latest)**:

* **`Nosmall_WoT_Mods_Manager.zip`** — volitelný přenosný Windows GUI správce (rozbal do zapisovatelné složky a spusť `Nosmall_WoT_Mods_Manager.exe` pro 1-click kontrolu aktualizací, instalaci, editor nastavení i bezpečnou odinstalaci).
* **Čistý `.wotmod`** (`nosmall.<mod>_<verze>.wotmod`) — pokud už máš nainstalované `ModsSettingsAPI` + `ModsListAPI` (např. z modpacku) nebo upravuješ nastavení přes `config.json`.
* **`*_with_menu.zip`** — obsahuje vybraný mod **včetně volitelného herního menu** (`ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`) a návodu.
* **`nosmall.wot_mods_pack_*_with_menu.zip`** — všechny naše mody + herní menu v jednom ZIPu.
* **`WoT_AntiSpy.zip`** — volitelný samostatný PowerShell nástroj mimo hru.

> **Instalace:** Zavři hru, rozbal / zkopíruj soubory `*.wotmod` do `<WOT_DIR>/mods/<verze_hry>/` (při aktualizaci nejprve smaž starší `nosmall.*_*.wotmod`) a spusť hru.

### Přehled modů

| Mod | Verze | WoT | Funkce | Dokumentace |
| --- | --- | --- | --- | --- |
| **Platoon Quick Ready** (`platoon_quick_ready`) | `0.4.0` | `2.4.2.2` | Auto-open okna čety po bitvě (B), garážová klávesová zkratka (C), volitelné chytré horní tlačítko `BITVA!` / `Připraven!` (A) a volitelné nastavení v `ModsSettingsAPI` (`Mod configurator`). | [README (CZ/EN)](mods/platoon_quick_ready/README.md) |
| **Auto Collector** (`auto_collector`) | `0.5.0` | `2.4.2.2` | Bezpečný sběr bezplatných odměn (klanové Mise turnusu, synergie psa, post-progrese posádky, Holiday Ops zdroje/měšec/pytle zdarma/přátelé, advent zdarma, Zimní nájezd) s přehledným stromem, read-only připomínkami ručního výběru, volitelným `ModsSettingsAPI` a přísným zákazem velkých lootboxů. | [README (CZ/EN)](mods/auto_collector/README.md) |

### Doporučená rozšíření (mimo `.wotmod`)

| Nástroj | Účel | Dokumentace |
| --- | --- | --- |
| **Nosmall WoT Mods Manager** (`extras/wot_mods_manager`) | Přenosný Windows GUI nástroj (Go + WebView2) pro kontrolu aktualizací, instalaci/aktualizaci `.wotmod` i volitelného herního menu, úpravu nastavení modů, bezpečnou odinstalaci, úklid starých složek a 1-click self-update přes GitHub Releases (`manifest.json`). | [Návod (CZ/EN)](extras/wot_mods_manager/README.md) |
| **WoT_AntiSpy** (`extras/wot_antispy`) | Volitelný Windows PowerShell nástroj pro omezení Wargaming telemetrie (úprava `hosts`, pravidel Windows Firewallu pro WGC/CEF a volitelného autostartu; obsahuje čistý uninstall a zálohy pro rollback). | [Přehled](extras/wot_antispy/README.md) · [Návod](extras/wot_antispy/src/README.md) |

> Poznámka: Rozšíření ve složce `extras/` **nejsou** `.wotmod` balíčky a spouštějí se samostatně mimo hru (u `WoT_AntiSpy` na vlastní rozhodnutí s právy správce).

<p align="center">
  <img src="extras/wot_mods_manager/assets/preview.png" alt="Nosmall WoT Mods Manager" width="460">
</p>

### Struktura repozitáře

```text
WoT_Mods/
├── .agents/                   # sdílené projektové AI skills (např. wot-release)
├── .github/                   # šablony Issues/PR a release workflow (GitHub Actions)
├── AGENTS.md                  # pravidla projektu a vývoje
├── Dockerfile                 # společný python:2.7.18-slim builder
├── LICENSE                    # licence MIT
├── config.example.json        # šablona lokální konfigurace (wot_dir, wot_version)
├── docs/                      # společná dokumentace a bezpečný workflow
├── tools/
│   ├── build.py               # testy, kompilace, balení a deploy (--mod, --all, --new)
│   ├── bump_version.py        # povýšení SemVer / WoT verze + fail-closed release guard
│   ├── check_compat.py        # read-only kontrola API kompatibility po patchi WoT
│   ├── check_status.py        # read-only souhrnna kontrola (WoT, compat, release, upstream)
│   ├── package_release.py     # tvorba release assetů (.wotmod, *_with_menu.zip, pack, SHA256)
│   ├── release_deps.json      # konfigurace upstream menu závislostí a whitelistu WoT_AntiSpy
│   └── scaffold.py            # generátor kostry nového izolovaného modu
├── mods/
│   └── <mod_name>/
│       ├── mod_meta.json      # metadata balíčku (.wotmod)
│       ├── README.md          # uživatelská dokumentace modu (CZ/EN)
│       ├── src/               # zdrojové kódy Python 2.7
│       ├── res/               # volitelné assety (ikony, překlady, Gameface UI)
│       └── tests/             # jednotkové testy (Python 2.7)
├── extras/
│   └── wot_antispy/           # doporučený externí nástroj (mimo .wotmod pipeline)
├── build/                     # ignorováno v Gitu
└── dist/                      # ignorováno v Gitu (výsledné .wotmod balíčky)
```

### Požadavky a příkazy

* **Docker Desktop / Docker Engine** (kompilace a testy v `python:2.7.18-slim`)
* **Python 3.x** na hostiteli (spouštění `tools/build.py`)

```powershell
# Sestavit a otestovat konkrétní mod
python tools/build.py --mod platoon_quick_ready

# Sestavit a otestovat všechny mody v mods/
python tools/build.py --all

# Založit nový izolovaný mod ze šablony
python tools/build.py --new nazev_modu

# Nasadit do lokální hry (vyžaduje config.local.json a zavřenou hru)
python tools/build.py --mod platoon_quick_ready --deploy
python tools/build.py --mod platoon_quick_ready --deploy-only

# Rychlá read-only kontrola stavu (šetří čas i AI tokeny: exit 0=OK, 10=release, 20=úprava)
python tools/check_status.py
python tools/check_status.py --fast
python tools/check_status.py --fast --ai-brief

# Po aktualizaci hry: read-only kontrola API proti scripts.pkg
python tools/check_compat.py --all
python tools/check_compat.py --all --update-verified

# Povýšení SemVer verze modu (automaticky synchronizuje README) a kontrola před releasem
python tools/bump_version.py auto_collector patch
python tools/bump_version.py --check-release
```

* Verze modu (`version`) i ověřená verze hry (`verified_wot_version`) mají jediný zdroj pravdy v `mods/<mod_name>/mod_meta.json` — tabulka výše se aktualizuje automaticky při buildu, `bump_version.py` nebo `--update-verified`.
* **Automatický GitHub Release:** Commit na `main` se zprávou začínající `release:` (např. `release: WoT <verze>`) nebo ruční spuštění `Actions → Build & Publish Release Pack` nejprve ověří povýšení verzí (`bump_version.py --check-release`), spustí Python 2.7 testy v Dockeru, sestaví všechny mody, stáhne nejnovější `ModsSettingsAPI` / `ModsListAPI` / `OpenWG Gameface`, zabalí čisté `.wotmod`, `*_with_menu.zip`, kompletní pack i `WoT_AntiSpy.zip` a publikuje nový GitHub Release.

### Bezpečnost a dokumentace

* [Technický průvodce vývojem modů](docs/01_WOT_MODDING_GUIDE.md)
* [Bezpečný workflow pro ostrou instalaci](docs/02_SAFE_WORKFLOW_CHECKLIST.md)
* [Runbook po aktualizaci WoT (co ověřovat a opravovat jako první)](docs/03_PATCH_UPDATE_RUNBOOK.md)
* Každý mod pracuje izolovaně ve vlastní složce a nikdy nepřepisuje systémové soubory klienta ani `gui/mods/__init__.pyc`.

### Autor a licence

* Autor: **nosmall** ([GitHub](https://github.com/nosmall))
* Licence: [MIT](LICENSE)

---

## English

A monorepo of open-source garage UX mods for **World of Tanks** (compiled with Python 2.7.18 inside Docker and packaged as uncompressed `ZIP_STORED` `.wotmod` archives).

### Download (GitHub Releases)

Prebuilt packages are published on the **[Latest Release](https://github.com/nosmall/WoT_Mods/releases/latest)** page:

* **`Nosmall_WoT_Mods_Manager.zip`** — optional portable Windows GUI manager (extract to a writable folder and run `Nosmall_WoT_Mods_Manager.exe` for 1-click update checks, install/update, mod settings editor, and safe uninstall).
* **Standalone `.wotmod`** (`nosmall.<mod>_<version>.wotmod`) — if you already have `ModsSettingsAPI` + `ModsListAPI` installed (e.g. via a modpack) or prefer editing `config.json`.
* **`*_with_menu.zip`** — includes the mod **plus the optional in-game menu** (`ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`) and install instructions.
* **`nosmall.wot_mods_pack_*_with_menu.zip`** — all mods + in-game menu in a single ZIP archive.
* **`WoT_AntiSpy.zip`** — optional standalone Windows PowerShell extra (outside the game).

> **Install:** Close the game, copy/extract the `*.wotmod` files into `<WOT_DIR>/mods/<game_version>/` (remove older `nosmall.*_*.wotmod` files when updating), and start the game.

### Mods Overview

| Mod | Version | WoT | Features | Docs |
| --- | --- | --- | --- | --- |
| **Platoon Quick Ready** (`platoon_quick_ready`) | `0.4.0` | `2.4.2.2` | Auto-opens the platoon window after battle (B), configurable garage hotkey (C), optional smart `Battle!` / `Ready!` header button (A), and optional `ModsSettingsAPI` (`Mod configurator`) UI. | [README (CZ/EN)](mods/platoon_quick_ready/README.md) |
| **Auto Collector** (`auto_collector`) | `0.5.0` | `2.4.2.2` | Safely collects free rewards (Clan Supply Tour of Duty, pet first-click synergy, crew post-progression, Holiday Ops resources/piggy bank/free sacks/friends, Advent free doors, Winter Raid) with grouped startup status, read-only manual-choice reminders, optional `ModsSettingsAPI` UI, and strict exclusion of large lootboxes. | [README (CZ/EN)](mods/auto_collector/README.md) |

### Recommended Extras (non-`.wotmod`)

| Tool | Purpose | Docs |
| --- | --- | --- |
| **Nosmall WoT Mods Manager** (`extras/wot_mods_manager`) | Portable Windows GUI utility (Go + WebView2) for update checks, installing/updating `.wotmod` packages and optional in-game menu, editing mod settings, safe uninstall, stale-folder cleanup, and 1-click self-update via GitHub Releases (`manifest.json`). | [Guide (CZ/EN)](extras/wot_mods_manager/README.md) |
| **WoT_AntiSpy** (`extras/wot_antispy`) | Optional Windows PowerShell utility to limit Wargaming telemetry (manages `hosts`, Windows Firewall rules for WGC/CEF, and optional autostart; includes clean uninstall and rollback backups). | [Overview](extras/wot_antispy/README.md) · [Guide](extras/wot_antispy/src/README.md) |

> Note: Tools under `extras/` are **not** `.wotmod` packages and run standalone outside the game (`WoT_AntiSpy` requires Administrator rights and is strictly optional).

<p align="center">
  <img src="extras/wot_mods_manager/assets/preview.png" alt="Nosmall WoT Mods Manager" width="460">
</p>

### Repository Layout

```text
WoT_Mods/
├── .agents/                   # shared project AI skills (e.g. wot-release)
├── .github/                   # issue/PR templates and GitHub Actions release workflow
├── AGENTS.md                  # repository guidelines
├── Dockerfile                 # shared python:2.7.18-slim builder
├── LICENSE                    # MIT license
├── config.example.json        # local deploy config template (wot_dir, wot_version)
├── docs/                      # shared modding docs and safe workflow
├── tools/
│   ├── build.py               # test, compile, package, deploy (--mod, --all, --new)
│   ├── bump_version.py        # SemVer / WoT version bumper & fail-closed release guard
│   ├── check_compat.py        # read-only API compatibility check after a WoT patch
│   ├── check_status.py        # read-only status summary (WoT, compat, release, upstream)
│   ├── package_release.py     # release packager (.wotmod, *_with_menu.zip, pack, SHA256)
│   ├── release_deps.json      # upstream menu dependency config & WoT_AntiSpy whitelist
│   └── scaffold.py            # isolated mod scaffold generator
├── mods/
│   └── <mod_name>/
│       ├── mod_meta.json      # .wotmod package metadata
│       ├── README.md          # mod documentation (CZ/EN)
│       ├── src/               # Python 2.7 sources
│       ├── res/               # optional assets (icons, translations, Gameface UI)
│       └── tests/             # Python 2.7 unit tests
├── extras/
│   └── wot_antispy/           # recommended standalone extra (outside .wotmod pipeline)
├── build/                     # git-ignored
└── dist/                      # git-ignored (built .wotmod packages)
```

### Requirements & Commands

* **Docker Desktop / Docker Engine** (compilation and unit tests inside `python:2.7.18-slim`)
* **Python 3.x** on the host (to run `tools/build.py`)

```powershell
# Test and build a single mod
python tools/build.py --mod platoon_quick_ready

# Test and build all mods under mods/
python tools/build.py --all

# Scaffold a new isolated mod
python tools/build.py --new my_new_mod

# Deploy to local game folder (requires config.local.json and closed game)
python tools/build.py --mod platoon_quick_ready --deploy
python tools/build.py --mod platoon_quick_ready --deploy-only

# Quick read-only status check (saves time & AI tokens: exit 0=OK, 10=release, 20=action)
python tools/check_status.py
python tools/check_status.py --fast
python tools/check_status.py --fast --ai-brief

# After a WoT patch: read-only API compatibility check against scripts.pkg
python tools/check_compat.py --all
python tools/check_compat.py --all --update-verified

# Bump a mod SemVer version (auto-syncs README) and run the pre-release guard
python tools/bump_version.py auto_collector patch
python tools/bump_version.py --check-release
```

* Both mod `version` and `verified_wot_version` have a single source of truth in `mods/<mod_name>/mod_meta.json` — the table above syncs automatically during build, `bump_version.py`, or `--update-verified`.
* **Automated GitHub Releases:** Pushing a commit to `main` starting with `release:` (e.g. `release: WoT <version>`) or manually running `Actions → Build & Publish Release Pack` verifies version bumps (`bump_version.py --check-release`), runs Python 2.7 tests in Docker, compiles all mods, fetches the latest `ModsSettingsAPI` / `ModsListAPI` / `OpenWG Gameface`, packages standalone `.wotmod` files, `*_with_menu.zip` bundles, the all-in-one pack, and `WoT_AntiSpy.zip`, and publishes a GitHub Release.

### Safety & Documentation

* [Technical Modding Guide](docs/01_WOT_MODDING_GUIDE.md)
* [Safe Workflow Checklist](docs/02_SAFE_WORKFLOW_CHECKLIST.md)
* [Patch Update Runbook (what to check and fix first)](docs/03_PATCH_UPDATE_RUNBOOK.md)
* Each mod lives in an isolated package and never overrides game system files or `gui/mods/__init__.pyc`.

### Author & License

* Author: **nosmall** ([GitHub](https://github.com/nosmall))
* License: [MIT](LICENSE)
