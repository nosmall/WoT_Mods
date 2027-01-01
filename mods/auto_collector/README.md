# Auto Collector (World of Tanks Mod)

[Česky](#česky) | [English](#english)

---

## Česky

Bezpečný open-source garážový mod pro **World of Tanks**, který průběžně zjišťuje a sbírá **výhradně bezplatné odměny bez volby hráče a bez otevírání velkých lootboxů**. Automaticky se lokalizuje do **češtiny / angličtiny** podle jazyka klienta (`cs` → CZ, jinak EN).

### Přehled sběračů

Pořadí odpovídá zobrazení ve startovací kartě (od stálých garážových funkcí po sezónní akce):

| Skupina | Klíč (`collectors.<id>`) | Co sbírá | Výchozí režim | Bezpečnostní pojistka |
| --- | --- | --- | --- | --- |
| Stálé | `clan_supply` | Klan (Turnus) — Mise turnusu | `"auto"` | Pouze v klanu při `REWARD_AVAILABLE` nebo nenulovém `previous_rewards` (nikdy nákup etap). |
| Stálé | `pet_synergy` | Pes (synergie) — denní první klik | `"auto"` | Pouze čistý zisk bodů synergie (nikdy nemění aktivní bonus). |
| Stálé | `pet_event` | Pes (událost) — bezplatné události/dárky psa | `"auto"` | Pouze aktivní událost odemčeného psa mimo promo/fullscreen (kredity/zálohy + body synergie, bez volby hráče). |
| Stálé | `crew_post_progression` | Posádka (manuál) — univerzální manuál | `"auto"` | Vyzvedne 1 univerzální výcvikový manuál, jakmile přebytečné XP posádky dosáhnou limitu. |
| Holiday Ops | `ho_resources` | Zdroje — denní sběr ze saní/rolby | `"auto"` | Pouze při cooldownu `0` a ve vlastním hangáru. |
| Holiday Ops | `ho_piggy_bank` | Měšec (Piggy Bank) | `"auto"` | Pouze pokud `completed > received`. |
| Holiday Ops | `ho_sacks` | Pytle zdarma — **již vlastněné** `hoSack` | `"auto"` | Čtyřnásobný filtr (`SackLootBox.TYPE == 'hoSack'`, `category in SackLootBox.ALL`, volitelně jen `LEVEL_1`, `inventoryCount > 0`). **Nikdy** nekupuje pytle ani neotevírá Velké magické krabičky. |
| Holiday Ops | `ho_friends` | Přátelé — zdroje u nejlepších přátel | `"auto"` | Dočasně přepne do hangáru přítele, sebere a **vždy vrátí do tvého hangáru a vozidla** (`finally` + watchdog). |
| Holiday Ops | `ho_gift_machine` | Dárkový automat — již vlastněné žetony | `"off"` | Výchozí vypnuto. Po zapnutí točí **jen již vlastněné žetony** přes `ApplyHOCoinProcessor` (po `1` kusu, reaktivně přes `onHOCoinsUpdate`, dynamický timeout, nikdy nekupuje žetony). |
| Sezónní | `advent_calendar` | Adventní kalendář — dnešní/včerejší okénka | `"auto"` | Pouze aktivní fáze a `READY_TO_OPEN` s prázdnou měnou `''` (`2,0 s` pauza + 1 retry při `COOLDOWN`). |
| Sezónní | `grinch_progression` | Zimní nájezd (`grinch_progression`) — kroky postupu | `"auto"` | Sbírá pouze odemčené bezplatné kroky aktivních kapitol (`1,0 s` rozestup). |

### Připomínky na ruční výběr (`reminders` — čistě read-only)

Mod **nikdy nekliká za hráče**, ale volitelně zobrazí jednu decentní informační připomínku (se zapnutým dedupingem, aby nespamovala po každé bitvě), pokud reálně čeká odměna vyžadující ruční volbu:

* `battle_pass_choice` — nevybrané odměny s volbou v Battle Passu (`getNotChosenRewardCount() > 0`).
* `seniority_awards` — nevyzvednutá Zasloužená odměna, výběr tanku nebo nevyužité žetony.
* `ho_gift_machine` — nevyužité žetony do dárkového automatu Holiday Ops (automaticky se potlačí, pokud je sběrač `collectors.ho_gift_machine` přepnut z `"off"` na `"auto"` nebo `"notify"`).
* `personal_missions` — dokončené Osobní mise čekající na ruční vyzvednutí / výběr členky posádky (`needToGetReward()`).
* `depot_offers` — nevyzvednuté viditelné nabídky / zásilky s výběrem odměny ve Skladu (`IOffersDataProvider.getAvailableOffers(onlyVisible=True)`).
* `pet_bonus_unset` — odemčený pes s dostupnými bonusy, ale bez vybraného aktivního denního bonusu (`BonusItem.getActiveBonus() == 0`).

### Volitelné herní nastavení (`ModsSettingsAPI`)

Pokud máš nainstalovaný `ModsSettingsAPI` (`izeberg.modssettingsapi`), mod se do něj automaticky zaregistruje (bez jakékoli tvrdé závislosti) a umožní měnit režimy sběračů, notifikace, připomínky i spustit tlačítko **„Zkontrolovat teď“** živě přímo z garáže (pokud nečekají žádné nové odměny ani připomínky, potvrdí to krátkou hláškou). Změny se vždy ukládají do stejného `config.json`. Pokud `ModsSettingsAPI` není k dispozici (nebo ho rozbije budoucí patch WoT), adaptér se tiše přeskočí a mod dál funguje z `config.json`.

### Co mod NIKDY nedělá (tvrdý zákaz)

* **Neotevírá Velké magické ani jiné placené/eventové krabičky** (`LootBoxOpenProcessor` je globálně zakázaný; `HOLootBoxOpenProcessor` je povolen výhradně v `ho_sacks.py` a přísně zamčen na `SackLootBox.TYPE == 'hoSack'`).
* **Neutrácí žádné herní měny ani suroviny** (neotevírá zmeškaná placená okénka adventu, nekupuje pytle `buySack`, **nikdy nekupuje žetony do automatu** `BuyHOCoinProcessor` / `buyNyCoins`, nekupuje klanové etapy `PurchaseProgressionStageCtx`). Sběrač dárkového automatu (`ApplyHOCoinProcessor`) je ve výchozím nastavení **`"off"`** a po ručním zapnutí točí výhradně již vlastněné žetony.
* **Nevybírá odměny s volbou hráče** (Battle Pass výběry, Nabídky ve skladu, One-Time Gift větve, denní bonus psa `SelectPetActiveBonusProcessor`).

> **Fair Play:** Mod pracuje výhradně v garáži (lobby) a nezasahuje do bitevních mechanik.

### Notifikace v Centru oznámení

* **Úvodní stavová karta (`notify_on_startup`, výchozí `true`):** 1× za přihlášení zobrazí rozbalený strom seskupený od stálých funkcí po sezónní akce (**Stálé → Holiday Ops → Sezónní akce**), používá nativní WoT odrážku `•` a krátké čitelné stavy:
  * zelená `•` — `automat` (aktivní ve hře + `auto`),
  * žlutá `•` — `na klik` (aktivní ve hře + `notify`),
  * šedá `•` — `neaktivní` (mimo sezónu / mimo klan; lze skrýt přes `startup_show_inactive: false`),
  * červená `•` — `vypnuto` (vypnuto v `config.json` / UI).
  * Pokud se při přihlášení zároveň něco sebralo, souhrn se **sloučí do té samé jediné karty**.
* **Připomínky k ručnímu výběru (`notify_reminders`, výchozí `true`):** zobrazí se jen tehdy, když opravdu čeká odměna s volbou (s dedupingem během sezení).
* **Souhrn po automatickém sběru (`notify_on_auto_collect`, výchozí `true`):** decentní karta po bitvě, pouze pokud se skutečně něco nového sebralo nebo selhalo.
* **Interaktivní karta (`notify_interactive`, výchozí `true`):** pro sběrače v režimu `"notify"` — u jediné položky zobrazí kompaktní tlačítka **`Sebrat (N)`** / **`Zavřít`**, u více položek inline odkazy **`[Sebrat]`** + spodní tlačítka **`Sebrat vše (N)`** / **`Zavřít`**.

### Technické parametry

* **ID balíčku:** `nosmall.auto_collector`
* **Aktuální verze:** viz [mod_meta.json](mod_meta.json) a tabulka v hlavním [README.md](../../README.md)
* **Ověřeno proti klientu:** viz `verified_wot_version` v [mod_meta.json](mod_meta.json) (Python `2.7.18`, `NotificationMVC`, `MessageDecorator`, `messenger.g_settings.msgTemplates`, `IHangarSpace`, `IPlatoonController`, `IPetSystemController`, `ClanSupplyProvider`, `IHolidayOpsController`, `IAdventCalendarController`, `IGrinchProgressionController`)
* **Formát:** nekomprimovaný ZIP (`ZIP_STORED`), `.pyc` hlavička `03 f3 0d 0a`
* **Odolnost napříč patchy:** sezónní moduly (`holiday_ops`, `advent_calendar`, `grinch_progression`) používají izolovaný `try/except ImportError`, takže po skončení akce se tiše přepnou do stavu `mimo sezónu / neaktivní` bez pádu modu.

### Instalace, aktualizace a rollback

Stáhni z **[GitHub Releases](https://github.com/nosmall/WoT_Mods/releases/latest)** buď čistý `nosmall.auto_collector_<verze>.wotmod`, nebo balíček `nosmall.auto_collector_<verze>_with_menu.zip` (včetně herního menu `ModsSettingsAPI` + `ModsListAPI`).

1. Zavři hru.
2. Zkopíruj soubor `nosmall.auto_collector_<verze>.wotmod` (případně všechny `.wotmod` soubory z `_with_menu.zip`) do `<WOT_DIR>/mods/<verze_hry>/` (při aktualizaci nejprve smaž starší `nosmall.auto_collector_*.wotmod`).
3. Pokud používáš samostatné duplicitní mody (`aslain.clanrewardsautoclaim_*`, `gravity.pet_gift_auto_claim*`, `gravity.crew_book_auto_claim*`), doporučujeme je odstranit, ať si navzájem nekonkurují.
4. Spusť hru — při prvním startu se automaticky vytvoří (nebo při aktualizaci bezpečně přenese ze staré cesty `mods/configs/nosmall/auto_collector/config.json` se zachováním tvých voleb) externí konfigurační soubor v `%APPDATA%` s českými komentáři v `_comments`.
5. **Rollback:** Zavři hru a smaž `nosmall.auto_collector_*.wotmod` (a volitelně `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\auto_collector\`).

### Sestavení ze zdrojového kódu

Požadavky: Docker Desktop / Engine a Python 3.x na hostiteli.

```powershell
# Spustí Python 2.7 unit testy v Dockeru, zkompiluje .pyc a zabalí dist/*.wotmod
python tools/build.py --mod auto_collector

# Read-only kontrola API proti scripts.pkg a volitelným sezónním .pkg
python tools/check_compat.py --mod auto_collector

# Volitelné nasazení do lokální hry (vyžaduje config.local.json a zavřenou hru)
python tools/build.py --mod auto_collector --deploy
python tools/build.py --mod auto_collector --deploy-only
```

### Konfigurace (`config.json`)

Cesta: `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\auto_collector\config.json` *(přes `BigWorld.wg_getPreferencesFilePath()` — přežije smazání/reinstalaci složek `mods/` i `res_mods/` a patche hry; při prvním spuštění se automaticky zmigruje starý `<WOT_DIR>/mods/configs/nosmall/auto_collector/config.json`, pokud existuje)*.

```json
{
  "enabled": true,
  "language": "auto",
  "initial_delay_sec": 2.5,
  "step_delay_sec": 1.0,
  "friend_step_delay_sec": 1.5,
  "error_cooldown_sec": 300.0,
  "notify_on_startup": true,
  "startup_show_inactive": true,
  "notify_on_auto_collect": true,
  "notify_interactive": true,
  "notify_reminders": true,
  "ho_sacks_only_level1": false,
  "debug_log": false,
  "collectors": {
    "clan_supply": "auto",
    "pet_synergy": "auto",
    "pet_event": "auto",
    "crew_post_progression": "auto",
    "ho_resources": "auto",
    "ho_piggy_bank": "auto",
    "ho_sacks": "auto",
    "ho_friends": "auto",
    "ho_gift_machine": "off",
    "advent_calendar": "auto",
    "grinch_progression": "auto"
  },
  "reminders": {
    "battle_pass_choice": true,
    "seniority_awards": true,
    "ho_gift_machine": true,
    "personal_missions": true,
    "depot_offers": true,
    "pet_bonus_unset": true
  }
}
```

#### Referenční tabulka nastavení

| Klíč | Typ | Výchozí | Rozsah / hodnoty | Popis |
| --- | --- | --- | --- | --- |
| `enabled` | `bool` | `true` | `true` / `false` | Hlavní vypínač celého modu. |
| `language` | `string` | `"auto"` | `"auto"`, `"cs"`, `"en"` | Jazyk notifikací (`"auto"` používá `helpers.getClientLanguage()`: `cs` → CZ, vše ostatní → EN). |
| `initial_delay_sec` | `float` | `2.5` | `0.5`–`30.0` | Zpoždění před první kontrolou odměn po načtení hangáru (sekundy). |
| `step_delay_sec` | `float` | `1.0` | `0.5`–`15.0` | Pauza mezi jednotlivými sběrači ve frontě (sekundy). |
| `friend_step_delay_sec` | `float` | `1.5` | `0.5`–`15.0` | Pauza po návštěvě přítele v Holiday Ops před návratem/dalším přítelem (sekundy). |
| `error_cooldown_sec` | `float` | `300.0` | `30.0`–`3600.0` | Cooldown po chybě stejného sběrače proti opakovanému spamu (sekundy). |
| `notify_on_startup` | `bool` | `true` | `true` / `false` | Zobrazí 1 úvodní stavovou kartu po přihlášení (sloučenou s prvním sběrem). |
| `startup_show_inactive` | `bool` | `true` | `true` / `false` | Zobrazuje ve startovací kartě i neaktivní / mimo-sezónní sběrače. |
| `notify_on_auto_collect` | `bool` | `true` | `true` / `false` | Odešle souhrnnou notifikaci po automatickém sběru po bitvě. |
| `notify_interactive` | `bool` | `true` | `true` / `false` | Zobrazuje interaktivní kartu s tlačítky pro sběrače v režimu `"notify"`. |
| `notify_reminders` | `bool` | `true` | `true` / `false` | Hlavní vypínač read-only připomínek na odměny s ručním výběrem. |
| `ho_sacks_only_level1` | `bool` | `false` | `true` / `false` | `true` omezí `ho_sacks` výhradně na základní pytle úrovně 1 (`hoSackLevel1`); úrovně 1–5 jsou pytle od psa za denní mise podle jeho vylepšení (mod nikdy nic nekupuje ani neotevírá Velké magické krabičky). Běžně nech `false`. |
| `debug_log` | `bool` | `false` | `true` / `false` | Podrobné diagnostické logování do `game.log`. |
| `collectors.<id>` | `string` | `"auto"` (kromě `ho_gift_machine`: `"off"`) | `"auto"`, `"notify"`, `"off"` | Samostatný režim pro každý z 11 sběračů. |
| `reminders.<id>` | `bool` | `true` | `true` / `false` | Samostatné zapnutí každé z 6 read-only připomínek. |

### Diagnostika

Záznamy hledej v `<WOT_DIR>/game.log` pod prefixem `[AutoCollector]`. Při potížích dočasně nastav `"debug_log": true`, restartuj hru a zkontroluj řádky `[AutoCollector] [DEBUG]`.

```powershell
Select-String -Path '<WOT_DIR>\game.log' -Pattern '\[AutoCollector\]|nosmall\.auto_collector|Traceback'
```

### Autor a licence

* Autor: **nosmall** ([GitHub](https://github.com/nosmall))
* Licence: [MIT](../../LICENSE)

---

## English

A safe open-source garage UX mod for **World of Tanks** that detects and collects **strictly free, non-choice rewards without ever opening large lootboxes**. Automatically localizes to **Czech or English** using `helpers.getClientLanguage()` (`cs` → CZ, everything else → EN).

### Supported Collectors

Ordered from permanent garage features to seasonal events (matching the startup status card):

| Group | Key (`collectors.<id>`) | What it collects | Default mode | Safety guard |
| --- | --- | --- | --- | --- |
| Permanent | `clan_supply` | Clan (Tour) — Tour of Duty missions | `"auto"` | Only while in a clan with `REWARD_AVAILABLE` or non-zero `previous_rewards` (never buys stages). |
| Permanent | `pet_synergy` | Pet (synergy) — daily first-click | `"auto"` | Pure synergy points gain only (never changes active bonus). |
| Permanent | `pet_event` | Pet (event) — free pet events/gifts | `"auto"` | Only active events for an unlocked pet outside promo/fullscreen (credits/reserves + synergy points, no player choice). |
| Permanent | `crew_post_progression` | Crew (manual) — universal training manual | `"auto"` | Claims 1 free universal training manual when excess crew XP reaches threshold. |
| Holiday Ops | `ho_resources` | Resources — daily snowcat/sleigh resources | `"auto"` | Only when cooldown is `0` and in your own hangar. |
| Holiday Ops | `ho_piggy_bank` | Piggy Bank rewards | `"auto"` | Only when `completed > received`. |
| Holiday Ops | `ho_sacks` | Free sacks — **already-owned** `hoSack` | `"auto"` | Quadruple fail-closed filter (`SackLootBox.TYPE == 'hoSack'`, `category in SackLootBox.ALL`, optional `LEVEL_1` only, `inventoryCount > 0`). **Never** buys sacks or opens Large Magic Boxes. |
| Holiday Ops | `ho_friends` | Friends — best friends resources | `"auto"` | Enters friend hangar, collects, and **always restores your own hangar and tank** (`finally` + watchdog). |
| Holiday Ops | `ho_gift_machine` | Gift Machine — already-owned tokens | `"off"` | Off by default. When enabled, spins **only already-owned tokens** via `ApplyHOCoinProcessor` (1 at a time, reactive `onHOCoinsUpdate`, dynamic timeout, never buys tokens). |
| Seasonal | `advent_calendar` | Advent Calendar — today/yesterday doors | `"auto"` | Active phase only, `READY_TO_OPEN`, empty currency `''` (`2.0 s` gap + 1 retry on `COOLDOWN`). |
| Seasonal | `grinch_progression` | Winter Raid (`grinch_progression`) — progression steps | `"auto"` | Claims only unlocked free steps in active chapters (`1.0 s` gap). |

### Read-Only Manual-Choice Reminders (`reminders`)

The mod **never clicks choices on your behalf**, and can optionally display one concise reminder (deduplicated per session) when manual-claim rewards are waiting:

* `battle_pass_choice` — unclaimed Battle Pass choice rewards (`getNotChosenRewardCount() > 0`).
* `seniority_awards` — unclaimed Well-Deserved Reward pack, vehicle selection, or unspent tokens.
* `ho_gift_machine` — unspent Holiday Ops Gift Machine tokens (automatically suppressed when `collectors.ho_gift_machine` is set to `"auto"` or `"notify"`).
* `personal_missions` — completed Personal Missions awaiting manual claim / crew member choice (`needToGetReward()`).
* `depot_offers` — unclaimed visible Depot offers awaiting manual gift selection (`IOffersDataProvider.getAvailableOffers(onlyVisible=True)`).
* `pet_bonus_unset` — unlocked pet with available bonuses, but no active daily bonus selected (`BonusItem.getActiveBonus() == 0`).

### Optional In-Game UI (`ModsSettingsAPI`)

If `ModsSettingsAPI` (`izeberg.modssettingsapi`) is installed, Auto Collector registers automatically with **zero hard dependency**, allowing live toggling of collectors, notifications, reminders, and a **"Check now"** button persisted to the same `config.json` (confirming when no new rewards or reminders are pending). If absent or broken by a future WoT patch, it is silently skipped.

### Hard Denylist

* **Never opens Large Magic Boxes or other paid/event lootboxes** (`LootBoxOpenProcessor` is globally forbidden; `HOLootBoxOpenProcessor` is restricted strictly to `collectors/ho_sacks.py` with `SackLootBox.TYPE == 'hoSack'` and `category in SackLootBox.ALL`).
* **Never spends currencies or tokens** (no expired paid advent doors, no `buySack`, **never buys Gift Machine tokens** `BuyHOCoinProcessor` / `buyNyCoins`, no Clan Supply stage purchases `PurchaseProgressionStageCtx`). The optional Gift Machine spinner (`ApplyHOCoinProcessor`) defaults to **`"off"`** and only spins already-owned tokens when explicitly enabled.
* **Never makes player reward choices** (Battle Pass selections, Depot offers, One-Time Gift branches, pet bonus selection `SelectPetActiveBonusProcessor`).

> **Fair Play:** Operates strictly in the garage (lobby) with zero impact on battle mechanics.

### Notification Center UX

* **Startup status card (`notify_on_startup`, default `true`):** Shown once per login as an expanded tree ordered **Permanent → Holiday Ops → Seasonal events**, using WoT's native `•` bullet (`•` green = `auto`, `•` yellow = `on click`, `•` grey = `inactive` — hideable via `startup_show_inactive: false`, `•` red = `off`). Any initial auto-collect summary is **merged into the same single card**.
* **Manual-choice reminders (`notify_reminders`, default `true`):** Shown only when manual-choice rewards are actually waiting (deduplicated per session).
* **Auto-collect summary (`notify_on_auto_collect`, default `true`):** Shown after battle only when something new was collected or failed.
* **Interactive card (`notify_interactive`, default `true`):** For collectors set to `"notify"` — compact **`Collect (N)`** / **`Close`** buttons for a single item, or inline **`[Collect]`** links plus **`Collect all (N)`** / **`Close`** for multiple items.

### Technical Details

* **Package ID:** `nosmall.auto_collector`
* **Current version:** see [mod_meta.json](mod_meta.json) and the root [README.md](../../README.md) table
* **Verified against:** see `verified_wot_version` in [mod_meta.json](mod_meta.json) (Python `2.7.18`, `NotificationMVC`, `MessageDecorator`, `messenger.g_settings.msgTemplates`, `IHangarSpace`, `IPlatoonController`, `IPetSystemController`, `ClanSupplyProvider`, `IHolidayOpsController`, `IAdventCalendarController`, `IGrinchProgressionController`)
* **Format:** uncompressed ZIP (`ZIP_STORED`), `.pyc` magic bytes `03 f3 0d 0a`
* **Patch resilience:** seasonal packages (`holiday_ops`, `advent_calendar`, `grinch_progression`) use isolated `try/except ImportError` so off-season modules gracefully report `off-season / inactive` without breaking the mod.

### Install, Update & Rollback

Download from **[GitHub Releases](https://github.com/nosmall/WoT_Mods/releases/latest)** either the standalone `nosmall.auto_collector_<version>.wotmod` or `nosmall.auto_collector_<version>_with_menu.zip` (bundled with `ModsSettingsAPI` + `ModsListAPI`).

1. Close the game.
2. Copy `nosmall.auto_collector_<version>.wotmod` (or all `.wotmod` files from `_with_menu.zip`) into `<WOT_DIR>/mods/<game_version>/` (when updating, delete the previous `nosmall.auto_collector_*.wotmod` first).
3. Remove overlapping standalone auto-claim mods if present (`aslain.clanrewardsautoclaim_*`, `gravity.pet_gift_auto_claim*`, `gravity.crew_book_auto_claim*`).
4. Launch the game — the config file is created automatically in `%APPDATA%` (or automatically migrated from the legacy `mods/configs/nosmall/auto_collector/config.json` while keeping your values).
5. **Rollback:** Close the game and delete `nosmall.auto_collector_*.wotmod` (and optionally `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\auto_collector\`).

### Building from Source

```powershell
# Run Python 2.7 unit tests in Docker, compile .pyc, and package dist/*.wotmod
python tools/build.py --mod auto_collector

# Read-only API check against scripts.pkg and optional seasonal .pkg archives
python tools/check_compat.py --mod auto_collector

# Optional local deploy (requires config.local.json and closed game)
python tools/build.py --mod auto_collector --deploy
python tools/build.py --mod auto_collector --deploy-only
```

### Configuration (`config.json`)

Path: `%APPDATA%\Wargaming.net\WorldOfTanks\mods\nosmall\auto_collector\config.json` *(resolved via `BigWorld.wg_getPreferencesFilePath()` — survives wiping `mods/` / `res_mods/` and WoT patches; automatically migrates from legacy `<WOT_DIR>/mods/configs/nosmall/auto_collector/config.json` on first run)*.

| Key | Type | Default | Range / Values | Description |
| --- | --- | --- | --- | --- |
| `enabled` | `bool` | `true` | `true` / `false` | Master switch for the entire mod. |
| `language` | `string` | `"auto"` | `"auto"`, `"cs"`, `"en"` | Notification language (`"auto"` reads `helpers.getClientLanguage()`: `cs` → CZ, else EN). |
| `initial_delay_sec` | `float` | `2.5` | `0.5`–`30.0` | Delay after hangar load before initial probe scan (seconds). |
| `step_delay_sec` | `float` | `1.0` | `0.5`–`15.0` | Delay between queued collectors (seconds). |
| `friend_step_delay_sec` | `float` | `1.5` | `0.5`–`15.0` | Delay after each Holiday Ops friend visit before returning/next friend (seconds). |
| `error_cooldown_sec` | `float` | `300.0` | `30.0`–`3600.0` | Cooldown after a collector error to prevent retry spam (seconds). |
| `notify_on_startup` | `bool` | `true` | `true` / `false` | Show 1 startup status card per login (merged with initial collect summary). |
| `startup_show_inactive` | `bool` | `true` | `true` / `false` | Show off-season / inactive collectors in the startup status card. |
| `notify_on_auto_collect` | `bool` | `true` | `true` / `false` | Send summary notification after post-battle auto-collection. |
| `notify_interactive` | `bool` | `true` | `true` / `false` | Show interactive Notification Center card for `"notify"` collectors. |
| `notify_reminders` | `bool` | `true` | `true` / `false` | Master switch for read-only manual-choice reminders. |
| `ho_sacks_only_level1` | `bool` | `false` | `true` / `false` | When `true`, `ho_sacks` opens only basic level 1 sacks (`hoSackLevel1`); levels 1–5 are daily Holiday Ops dog sacks based on dog upgrades (the mod never buys sacks or opens Large Magic Boxes). Normally leave `false`. |
| `debug_log` | `bool` | `false` | `true` / `false` | Verbose diagnostic logging in `game.log`. |
| `collectors.<id>` | `string` | `"auto"` (`ho_gift_machine`: `"off"`) | `"auto"`, `"notify"`, `"off"` | Per-collector execution mode for all 11 collectors. |
| `reminders.<id>` | `bool` | `true` | `true` / `false` | Per-reminder toggle for each of the 6 read-only reminders. |

### Diagnostics

Look for `[AutoCollector]` entries in `<WOT_DIR>/game.log` (set `"debug_log": true` temporarily for `[AutoCollector] [DEBUG]` lines).

### Author & License

* Author: **nosmall** ([GitHub](https://github.com/nosmall))
* License: [MIT](../../LICENSE)
