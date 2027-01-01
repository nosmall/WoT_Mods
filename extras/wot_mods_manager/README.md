# Nosmall WoT Mods Manager

[Česky](#česky) | [English](#english)

<p align="center">
  <img src="assets/preview.png" alt="Nosmall WoT Mods Manager" width="480">
</p>

---

## Česky

Přenosný Windows GUI správce pro módy z repozitáře `nosmall/WoT_Mods` (Go + systémový Edge WebView2, bez vlastního webu a bez hostingu).

### Co umí
* **Kontrola aktuálnosti přes GitHub Releases:** Stahuje statický `manifest.json` z `releases/latest/download/manifest.json` (bez API limitu 60 req/h) s `ETag` cache a offline režimem.
* **Instalace a aktualizace 1 kliknutím:** Stáhne `.wotmod` pouze z povolených GitHub domén, ověří **SHA-256** a `meta.xml` a atomicky nahradí starou verzi (včetně odstranění duplicit).
* **Volitelné herní menu:** Spravuje `ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`. Pokud je už nainstalované z modpacku (např. Aslain), označí jej jako externí a nikdy jej nepřepisuje ani nemaže.
* **Bezpečná odinstalace a úklid:** Odinstalace konkrétního modu nebo všech `nosmall.*` modů s výchozím **zachováním nastavení** (volitelný checkbox smaže `%APPDATA%` i legacy složku). Detekuje a uklízí staré `nosmall.*.wotmod` ze starších složek `mods/<verze>/`.
* **Ochrana klienta:** Blokuje zápis, pokud běží `WorldOfTanks.exe`. Při rozdílu mezi verzí hry (`paths.xml`) a `verified_wot_version` zobrazí varování s potvrzením.
* **Aktualizace samotného Manageru:** Nevtíravý banner při nové verzi + **1-Click Self-Update** (SHA-256 + PE kontrola + atomický Windows rename-trick a restart), s automatickým fallbackem na GitHub Release při složce bez práv zápisu.
* **Portable režim:** Ukládá `config.json` a `state.json` vedle `.exe` (fail-safe fallback na `%LOCALAPPDATA%\NosmallWoTModsManager\` u read-only složky). WebView2 cache žije vždy v `%LOCALAPPDATA%\NosmallWoTModsManager\WebView2`.
* **Editor nastavení modů (i před prvním spuštěním hry):** Upravuje `config.json` (`%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\<slug>\config.json`) podle kaskády schémat: `manifest.json` (online) → `config_schema.json` uvnitř nainstalovaného `.wotmod` (offline) → automatické `inferred` schéma z existujícího `config.json`. Při čisté instalaci vytvoří kompletní `config.json` předem, zachovává `_comments`, validuje rozsahy a při běžící hře povolí jen read-only náhled.
* **Bilingvní rozhraní:** Automatická detekce **CZ / EN** podle Windows + přepínač v hlavičce.

### Jak fungují aktualizace Manageru vs. modů
* **Univerzální pro mody:** V kódu Manageru nejsou natvrdo zapsané konkrétní mody. Přidání, aktualizace nebo odebrání modu v repozitáři se projeví automaticky z `manifest.json` bez nutnosti stahovat nové `.exe` (odebraný mod zůstane hráčům označený jako *Pouze lokálně* s ikonou koše).
* **Kdy vyskočí aktualizace Manageru:** Pouze když se povýší `version` v `extras/wot_mods_manager/manager_meta.json` (`python tools/bump_version.py manager patch|minor|major`). Pak se nahoře zobrazí banner s tlačítky **Aktualizovat**, **Co je nového** a **×** (přeskočit).
* **1-Click Self-Update:** Stáhne `Nosmall_WoT_Mods_Manager.zip`, ověří **SHA-256** ZIPu, vybalí `.exe.new`, ověří i **SHA-256** vnitřního `.exe` + Windows PE hlavičku (`MZ`), atomicky provede Windows rename-trick (`.exe → .exe.old`, `.exe.new → .exe` s rollbackem při chybě), spustí novou verzi a ta při startu uklidí `.exe.old`. U složky bez práv zápisu (např. `Program Files`) automaticky nabídne stažení z GitHub Release.
* **Povinná aktualizace (`min_manager_version`):** Při breaking změně formátu `manifest.json` nebo novém typu pole mimo `bool|select|number|integer|hotkey` se zvedne `min_manager_version` a starší Manager zobrazí nepřeskočitelnou výzvu k aktualizaci.

### Poznámka ke SmartScreenu a integritě
* Binárka není podepsána placeným Authenticode certifikátem, takže při prvním spuštění se může zobrazit Windows SmartScreen.
* SHA-256 kontrolní součet všech release souborů najdeš vždy v `SHA256SUMS.txt` u příslušného GitHub Release.

### Sestavení ze zdrojového kódu
Vyžaduje Go `1.24+` a Windows 10/11 (Edge WebView2 Runtime je součástí systému).

```powershell
powershell -ExecutionPolicy Bypass -File extras/wot_mods_manager/build.ps1
```

---

## English

A portable Windows GUI manager for mods published in `nosmall/WoT_Mods` (built with Go + system Edge WebView2, zero self-hosting required).

### Features
* **GitHub Releases manifest sync:** Fetches static `manifest.json` from `releases/latest/download/manifest.json` (bypasses the 60 req/h REST API limit) with `ETag` caching and offline mode.
* **One-click install & update:** Downloads only from allowlisted GitHub HTTPS hosts, verifies **SHA-256** and `meta.xml`, and atomically replaces older or duplicate versions.
* **Optional in-game menu:** Manages `ModsSettingsAPI` + `ModsListAPI` + `OpenWG Gameface`. Externally installed menu files (e.g. from a modpack) are detected and never overwritten or removed.
* **Safe uninstall & stale cleanup:** Uninstall individual mods or all `nosmall.*` mods while **keeping settings by default** (optional checkbox removes `%APPDATA%` + legacy configs). Detects and cleans leftover `nosmall.*.wotmod` files in older `mods/<version>/` folders.
* **Client safety:** Blocks writes while `WorldOfTanks.exe` is running. Displays an explicit confirmation dialog when the installed WoT patch differs from `verified_wot_version`.
* **Self-update:** Non-intrusive banner when a newer Manager version is available + **1-click self-update** (SHA-256 + PE header check + atomic Windows rename-trick and restart), falling back to GitHub Releases in read-only directories.
* **Portable storage:** Stores `config.json` and `state.json` beside the executable (falls back to `%LOCALAPPDATA%\NosmallWoTModsManager\` if read-only). WebView2 cache always lives in `%LOCALAPPDATA%\NosmallWoTModsManager\WebView2`.
* **Mod settings editor (including pre-launch setup):** Edits `config.json` (`%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\<slug>\config.json`) using a schema cascade: `manifest.json` (online) → `config_schema.json` inside the installed `.wotmod` (offline) → inferred schema from an existing `config.json`. On clean installs it pre-creates a complete `config.json` before launching the game, preserves `_comments`, validates bounds, and switches to read-only preview while WoT is running.
* **Bilingual UI:** Automatic **CZ / EN** detection from Windows locale with an in-app toggle.

### How Manager vs. Mod Updates Work
* **Data-driven for mods:** No specific mods are hardcoded inside the Manager. Adding, updating, or removing mods in the repository updates automatically via `manifest.json` without downloading a new `.exe` (removed mods appear as *Local only* with an uninstall button for players who still have them).
* **When a Manager update appears:** Only when `version` in `extras/wot_mods_manager/manager_meta.json` is bumped (`python tools/bump_version.py manager patch|minor|major`). Players see a top banner with **Update now**, **What's new**, and **×** (skip version).
* **1-Click Self-Update:** Downloads `Nosmall_WoT_Mods_Manager.zip`, verifies ZIP **SHA-256**, extracts `.exe.new`, verifies inner executable **SHA-256** and PE header (`MZ`), swaps atomically via the Windows rename-trick (`.exe → .exe.old`, `.exe.new → .exe` with rollback on error), restarts, and cleans up `.exe.old`. In read-only folders (e.g. `Program Files`) it falls back to opening GitHub Releases.
* **Mandatory update (`min_manager_version`):** For breaking `manifest.json` changes or new schema field types beyond `bool|select|number|integer|hotkey`, bump `min_manager_version`; older Managers show a non-dismissible update banner.

### SmartScreen & Integrity
* The executable is not signed with a commercial Authenticode certificate, so Windows SmartScreen may prompt on first launch.
* Verify downloaded binaries against `SHA256SUMS.txt` published with every GitHub Release.

### Building from source
Requires Go `1.24+` (cross-compiles cleanly with `CGO_ENABLED=0 GOOS=windows GOARCH=amd64`).

```powershell
powershell -ExecutionPolicy Bypass -File extras/wot_mods_manager/build.ps1
```
