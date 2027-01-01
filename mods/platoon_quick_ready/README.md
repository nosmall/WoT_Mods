# Platoon Quick Ready (World of Tanks Mod)

[Česky](#česky) | [English](#english)

---

## Česky

Lehký open-source garážový mod pro **World of Tanks**, který odstraňuje zbytečné klikání v četě po návratu z bitvy (otevírání minimalizovaného okna čety a hledání malého tlačítka `Připraven!`).

### Přehled funkcí

* **Varianta A — Chytré horní tlačítko `BITVA!` / `Připraven!` (`smart_battle_button.enabled`, výchozí `false`):**
  * Když je horní tlačítko zašedlé kvůli nepřipravenosti v četě (`UNIT_RESTRICTION.NOT_READY_IN_SLOTS`, nebo u velitele náhodné čety s 2+ hráči `UNIT_RESTRICTION.COMMANDER_VEHICLE_NOT_SELECTED`) a tvůj tank je validní, zobrazí se jako aktivní **`Připraven!`** — klik tě označí jako připraveného bez otevírání okna čety.
  * Jakmile jsi připraven nebo může velitel vstoupit rovnou do bitvy (`isValid == true`), zůstane nativní červené **`BITVA!`**.
  * Při nevhodném nebo rozbitém tanku zůstává tlačítko zašedlé. Implementováno čistě přes nativní `PrebattlePresenter` / `PrebattleModel` (bez úprav HTML/JS/SWF).
* **Varianta B — Automatické otevírání okna čety (`auto_open_window.enabled`, výchozí `true`):**
  * Po návratu z bitvy do garáže automaticky otevře okno čety (s nastavitelným zpožděním a opakovanými pokusy při pomalejší synchronizaci).
  * Ve výchozím nastavení otevírá pouze tehdy, když jsi v četě, nejsi ve frontě ani ve vyhledávání, okno ještě není otevřené a jsi `Nepřipraven`.
* **Varianta C — Garážová klávesová zkratka (`hotkey.enabled`, výchozí `ALT+Q`):**
  * Přepíná stav `Připraven ↔ Nepřipraven` odkudkoli v garáži (i při zavřeném okně čety).
  * Volitelně lze zapnout `only_set_ready: true`, aby zkratka pouze nastavila `Připraven` (nechtěný druhý stisk stav nezruší).
  * **Tip ke zkratce:** výchozí je **`ALT+Q`** (levý `Alt`), protože `ALT+R` často odchytává `NVIDIA Overlay` nebo `AMD Adrenalin`. Na české klávesnici mod rozlišuje levý `Alt` od pravého `AltGr` (`CTRL+ALT`), takže `ALT+Q` nekoliduje se znakem `\`.
* **5s cooldown mezi přepínáním:** Wargaming tento limit (`5.0 s`, `REQUEST_TYPE.SET_PLAYER_STATE`) vynucuje přímo na straně serveru — nelze jej spolehlivě obejít z klienta, proto jej mod respektuje.

> **Fair Play:** Mod pracuje výhradně v garáži (lobby) a nezasahuje do bitevních mechanik.

### Technické parametry

* **ID balíčku:** `nosmall.platoon_quick_ready`
* **Aktuální verze:** viz [mod_meta.json](mod_meta.json) a přehled v hlavním [README.md](../../README.md)
* **Ověřeno proti klientu:** viz `verified_wot_version` v [mod_meta.json](mod_meta.json) a tabulka v hlavním [README.md](../../README.md) (Python `2.7.18`, `frameworks.wulf`, `PrebattlePresenter`, `IPlatoonController`, `IHangarSpace`)
* **Formát:** nekomprimovaný ZIP (`ZIP_STORED`), `.pyc` hlavička `03 f3 0d 0a`

### Instalace, aktualizace a rollback

Stáhni z **[GitHub Releases](https://github.com/nosmall/WoT_Mods/releases/latest)** buď čistý `nosmall.platoon_quick_ready_<verze>.wotmod`, nebo balíček `nosmall.platoon_quick_ready_<verze>_with_menu.zip` (včetně herního menu `ModsSettingsAPI` + `ModsListAPI`).

1. Zavři hru.
2. Zkopíruj soubor `nosmall.platoon_quick_ready_<verze>.wotmod` (případně všechny `.wotmod` soubory z `_with_menu.zip`) do `<WOT_DIR>/mods/<verze_hry>/` (při aktualizaci nejprve smaž starší verzi `nosmall.platoon_quick_ready_*.wotmod`).
3. Spusť hru — při prvním startu se automaticky vytvoří (nebo při aktualizaci bezpečně přenese ze staré cesty `mods/configs/nosmall/platoon_quick_ready/config.json` se zachováním tvých hodnot) konfigurační soubor v `%APPDATA%` s českými komentáři v klíči `_comments`.
4. **Rollback:** Zavři hru a smaž `nosmall.platoon_quick_ready_*.wotmod` (a volitelně složku `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\platoon_quick_ready\`).

### Sestavení ze zdrojového kódu

Požadavky: Docker Desktop / Engine a Python 3.x na hostiteli.

```powershell
# Spustí Python 2.7 unit testy v Dockeru, zkompiluje .pyc a zabalí dist/*.wotmod
python tools/build.py --mod platoon_quick_ready

# Volitelné nasazení do lokální hry (vyžaduje config.local.json a zavřenou hru)
python tools/build.py --mod platoon_quick_ready --deploy
python tools/build.py --mod platoon_quick_ready --deploy-only
```

### Volitelné herní nastavení (`ModsSettingsAPI`)

Pokud máš nainstalovaný `ModsSettingsAPI` (`izeberg.modssettingsapi` — **Mod configurator**), mod se automaticky zobrazí jako karta **`nosmall — Platoon Quick Ready`** hned vedle ostatních `nosmall` modů (např. `nosmall — Auto Collector`). Všechny změny se ukládají živě do `config.json` bez restartu hry. Bez `ModsSettingsAPI` se UI vrstva tiše přeskočí (nulová tvrdá závislost).

### Konfigurace (`config.json`)

Cesta: `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\platoon_quick_ready\config.json` *(přes `BigWorld.wg_getPreferencesFilePath()` — přežije smazání/reinstalaci složek `mods/` i `res_mods/` a patche hry; při prvním spuštění se automaticky zmigruje starý `<WOT_DIR>/mods/configs/nosmall/platoon_quick_ready/config.json`, pokud existuje; při použití volitelného `ModsSettingsAPI` lze měnit živě ve hře, jinak po ruční úpravě restartuj hru)*.

Protože standardní JSON nepodporuje `//` komentáře, je stručný popis každé volby přímo uvnitř `config.json` pod klíčem `_comments`.

```json
{
  "enabled": true,
  "debug_log": false,
  "auto_open_window": {
    "enabled": true,
    "after_battle": true,
    "on_lobby_enter": false,
    "only_when_not_ready": true,
    "only_when_commander": false,
    "delay_seconds": 0.8,
    "retry_delay_seconds": 0.5,
    "max_retries": 6
  },
  "hotkey": {
    "enabled": true,
    "combo": "ALT+Q",
    "only_set_ready": false,
    "skip_ammo_check": false
  },
  "smart_battle_button": {
    "enabled": false,
    "skip_ammo_check": false
  }
}
```

#### Referenční tabulka nastavení

| Klíč | Typ | Výchozí | Rozsah / hodnoty | Popis |
| --- | --- | --- | --- | --- |
| `enabled` | `bool` | `true` | `true` / `false` | Hlavní vypínač celého modu. |
| `debug_log` | `bool` | `false` | `true` / `false` | Podrobné diagnostické logování do `game.log`. |
| `auto_open_window.enabled` | `bool` | `true` | `true` / `false` | Zapíná automatické otevírání okna čety (Varianta B). |
| `auto_open_window.after_battle` | `bool` | `true` | `true` / `false` | Otevře okno čety po návratu z bitvy do garáže. |
| `auto_open_window.on_lobby_enter` | `bool` | `false` | `true` / `false` | Otevře okno čety i při prvním vstupu do garáže po startu hry. |
| `auto_open_window.only_when_not_ready` | `bool` | `true` | `true` / `false` | `true` otevírá jen ve stavu `Nepřipraven`; `false` otevírá vždy. |
| `auto_open_window.only_when_commander` | `bool` | `false` | `true` / `false` | `true` otevírá jen tehdy, když jsi velitel čety. |
| `auto_open_window.delay_seconds` | `float` | `0.8` | `0.0`–`10.0` | Zpoždění po načtení garáže před prvním pokusem (sekundy). |
| `auto_open_window.retry_delay_seconds` | `float` | `0.5` | `0.1`–`5.0` | Pauza mezi opakovanými pokusy při synchronizaci čety (sekundy). |
| `auto_open_window.max_retries` | `int` | `6` | `0`–`20` | Maximální počet opakovaných pokusů. |
| `hotkey.enabled` | `bool` | `true` | `true` / `false` | Zapíná klávesovou zkratku v garáži (Varianta C). |
| `hotkey.combo` | `string` | `"ALT+Q"` | např. `"ALT+Q"`, `"F8"`, `"CTRL+SHIFT+R"`, `""` | Kombinace kláves (`ALT`, `CTRL`/`CONTROL`, `SHIFT` + klávesa `Keys.KEY_*`; prázdné `""` vypne). |
| `hotkey.only_set_ready` | `bool` | `false` | `true` / `false` | `false` přepíná `Připraven ↔ Nepřipraven`; `true` pouze nastaví `Připraven` (nechtěným stiskem stav nezruší). |
| `hotkey.skip_ammo_check` | `bool` | `false` | `true` / `false` | `false` zachovává kontrolu munice hry; `true` ji přeskočí. |
| `smart_battle_button.enabled` | `bool` | `false` | `true` / `false` | Zapíná Variant A (chytré hlavní tlačítko `BITVA!` / `Připraven!`). |
| `smart_battle_button.skip_ammo_check` | `bool` | `false` | `true` / `false` | `false` zachovává kontrolu munice hry; `true` ji přeskočí. |

### Diagnostika

Záznamy hledej v `<WOT_DIR>/game.log` pod prefixem `[PlatoonQuickReady]`. Při potížích dočasně nastav `"debug_log": true`, restartuj hru a zkontroluj řádky `[PlatoonQuickReady] [DEBUG]`.

### Autor a licence

* Autor: **nosmall** ([GitHub](https://github.com/nosmall))
* Licence: [MIT](../../LICENSE)

---

## English

A lightweight open-source garage mod for **World of Tanks** that removes repetitive clicking in a platoon after returning from battle (opening the minimized platoon window and clicking the small `Ready!` button).

### Features

* **Variant A — Smart `Battle!` / `Ready!` Header Button (`smart_battle_button.enabled`, default `false`):**
  * When the top `Battle!` button is disabled due to unready platoon members (`UNIT_RESTRICTION.NOT_READY_IN_SLOTS`, or for the commander of a 2+ player random platoon `UNIT_RESTRICTION.COMMANDER_VEHICLE_NOT_SELECTED`) and your own vehicle is valid, it turns into an active **`Ready!`** button — clicking it marks you ready without opening the platoon window.
  * Once you are ready or the commander can queue directly (`isValid == true`), the native red **`Battle!`** button remains untouched.
  * If your own vehicle is invalid or damaged, the button stays disabled. Implemented purely through native `PrebattlePresenter` / `PrebattleModel` (no HTML/JS/SWF edits).
* **Variant B — Auto-Open Platoon Window (`auto_open_window.enabled`, default `true`):**
  * Automatically reopens the platoon window after returning to the garage from battle (with configurable delay and retries for slower server synchronization).
  * By default, opens only when you are in a platoon, not in queue/search, the window is not already open, and your state is `Not Ready`.
* **Variant C — Garage Hotkey (`hotkey.enabled`, default `ALT+Q`):**
  * Toggles `Ready ↔ Not Ready` from anywhere in the garage, even while the platoon window is closed.
  * Optionally set `only_set_ready: true` so the hotkey only marks you ready without accidentally unreadying.
  * **Hotkey tip:** the default is **`ALT+Q`** (left `Alt`) because `ALT+R` is commonly grabbed by `NVIDIA Overlay` or `AMD Adrenalin`. Exact modifier matching distinguishes left `Alt` from `AltGr` (`CTRL+ALT`) on non-US keyboards.
* **5s toggle cooldown:** Wargaming enforces this `5.0 s` limit (`REQUEST_TYPE.SET_PLAYER_STATE`) server-side — it cannot be reliably bypassed from the client, so the mod respects it.

> **Fair Play:** The mod operates strictly in the garage (lobby) and does not affect battle mechanics.

### Technical Details

* **Package ID:** `nosmall.platoon_quick_ready`
* **Current version:** see [mod_meta.json](mod_meta.json) and the root [README.md](../../README.md) table
* **Verified against:** see `verified_wot_version` in [mod_meta.json](mod_meta.json) and the root [README.md](../../README.md) table (Python `2.7.18`, `frameworks.wulf`, `PrebattlePresenter`, `IPlatoonController`, `IHangarSpace`)
* **Format:** uncompressed ZIP (`ZIP_STORED`), `.pyc` magic bytes `03 f3 0d 0a`

### Install, Update & Rollback

Download from **[GitHub Releases](https://github.com/nosmall/WoT_Mods/releases/latest)** either the standalone `nosmall.platoon_quick_ready_<version>.wotmod` or `nosmall.platoon_quick_ready_<version>_with_menu.zip` (bundled with `ModsSettingsAPI` + `ModsListAPI`).

1. Close the game.
2. Copy `nosmall.platoon_quick_ready_<version>.wotmod` (or all `.wotmod` files from `_with_menu.zip`) into `<WOT_DIR>/mods/<game_version>/` (when updating, delete the previous `nosmall.platoon_quick_ready_*.wotmod` first).
3. Launch the game — the config file is automatically created in `%APPDATA%` (or automatically migrated from legacy `mods/configs/nosmall/platoon_quick_ready/config.json` while keeping your values) with inline documentation in the `_comments` key.
4. **Rollback:** Close the game and delete `nosmall.platoon_quick_ready_*.wotmod` (and optionally `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\platoon_quick_ready\`).

### Building from Source

Requirements: Docker Desktop / Engine and Python 3.x on the host.

```powershell
# Run Python 2.7 unit tests in Docker, compile .pyc, and package dist/*.wotmod
python tools/build.py --mod platoon_quick_ready

# Optional local deploy (requires config.local.json and closed game)
python tools/build.py --mod platoon_quick_ready --deploy
python tools/build.py --mod platoon_quick_ready --deploy-only
```

### Optional In-Game UI (`ModsSettingsAPI`)

If `ModsSettingsAPI` (`izeberg.modssettingsapi` — **Mod configurator**) is installed, the mod registers as **`nosmall — Platoon Quick Ready`** right alongside other `nosmall` mods (such as `nosmall — Auto Collector`). Changes persist live to `config.json` without restarting the game. Without `ModsSettingsAPI`, the adapter is silently skipped (zero hard dependency).

### Configuration (`config.json`)

Path: `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\platoon_quick_ready\config.json` *(resolved via `BigWorld.wg_getPreferencesFilePath()` — survives wiping `mods/` / `res_mods/` and WoT patches; automatically migrates from legacy `<WOT_DIR>/mods/configs/nosmall/platoon_quick_ready/config.json` on first run; editable live in-game with optional `ModsSettingsAPI`)*.

Because standard JSON does not support `//` comments, option descriptions are stored inside `config.json` under the `_comments` key.

```json
{
  "enabled": true,
  "debug_log": false,
  "auto_open_window": {
    "enabled": true,
    "after_battle": true,
    "on_lobby_enter": false,
    "only_when_not_ready": true,
    "only_when_commander": false,
    "delay_seconds": 0.8,
    "retry_delay_seconds": 0.5,
    "max_retries": 6
  },
  "hotkey": {
    "enabled": true,
    "combo": "ALT+Q",
    "only_set_ready": false,
    "skip_ammo_check": false
  },
  "smart_battle_button": {
    "enabled": false,
    "skip_ammo_check": false
  }
}
```

#### Configuration Reference

| Key | Type | Default | Range / Values | Description |
| --- | --- | --- | --- | --- |
| `enabled` | `bool` | `true` | `true` / `false` | Master switch for the entire mod. |
| `debug_log` | `bool` | `false` | `true` / `false` | Verbose diagnostic logging in `game.log`. |
| `auto_open_window.enabled` | `bool` | `true` | `true` / `false` | Enables auto-opening the platoon window (Variant B). |
| `auto_open_window.after_battle` | `bool` | `true` | `true` / `false` | Opens the platoon window after returning to the garage from battle. |
| `auto_open_window.on_lobby_enter` | `bool` | `false` | `true` / `false` | Also opens the platoon window on initial garage load after login. |
| `auto_open_window.only_when_not_ready` | `bool` | `true` | `true` / `false` | `true` opens only while `Not Ready`; `false` always opens. |
| `auto_open_window.only_when_commander` | `bool` | `false` | `true` / `false` | `true` opens only when you are the platoon commander. |
| `auto_open_window.delay_seconds` | `float` | `0.8` | `0.0`–`10.0` | Delay after garage load before the first open attempt (seconds). |
| `auto_open_window.retry_delay_seconds` | `float` | `0.5` | `0.1`–`5.0` | Delay between retry attempts while platoon state syncs (seconds). |
| `auto_open_window.max_retries` | `int` | `6` | `0`–`20` | Maximum number of retry attempts. |
| `hotkey.enabled` | `bool` | `true` | `true` / `false` | Enables the garage hotkey (Variant C). |
| `hotkey.combo` | `string` | `"ALT+Q"` | e.g. `"ALT+Q"`, `"F8"`, `"CTRL+SHIFT+R"`, `""` | Key combination (`ALT`, `CTRL`/`CONTROL`, `SHIFT` + `Keys.KEY_*`; empty `""` disables). |
| `hotkey.only_set_ready` | `bool` | `false` | `true` / `false` | `false` toggles `Ready ↔ Not Ready`; `true` only sets `Ready` (never unsets it). |
| `hotkey.skip_ammo_check` | `bool` | `false` | `true` / `false` | `false` keeps the game's ammo check; `true` skips it. |
| `smart_battle_button.enabled` | `bool` | `false` | `true` / `false` | Enables Variant A (smart `Battle!` / `Ready!` header button). |
| `smart_battle_button.skip_ammo_check` | `bool` | `false` | `true` / `false` | `false` keeps the game's ammo check; `true` skips it. |

### Diagnostics

Look for `[PlatoonQuickReady]` entries in `<WOT_DIR>/game.log`. When troubleshooting, temporarily set `"debug_log": true`, restart the game, and check `[PlatoonQuickReady] [DEBUG]` lines.

### Author & License

* Author: **nosmall** ([GitHub](https://github.com/nosmall))
* License: [MIT](../../LICENSE)
