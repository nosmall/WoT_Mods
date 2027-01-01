# Postup po aktualizaci World of Tanks (Patch / Micro-patch Runbook)

Praktický návod, jak po novém patchi hry bezpečně ověřit kompatibilitu modů, **v jakém pořadí** hledat problémy a jak je opravit (bez zásahu do systémových souborů hry).

---

## 1. Rychlý postup krok za krokem

1. **Spusť souhrnnou read-only kontrolu** (zjistí verzi hry z `<WOT_DIR>/version.xml`, API kompatibilitu, stav releasu, upstream menu i případné chyby v `game.log` bez spotřeby AI tokenů; při potřebě rychlého přehledu bez Dockeru přidej `--fast`, pro stručný výstup do AI promptu `--ai-brief`):
   ```powershell
   python tools/check_status.py
   ```
   *(Exit kódy: `0` = aktuální, `10` = vydat release, `20` = vyžaduje úpravu kódu/metadat. Podle výsledku případně aktualizuj `"wot_version"` ve svém lokálním `config.local.json`.)*
2. **Nebo spusť samostatně read-only kontrolu API** (nic v instalaci nemění):
   ```powershell
   python tools/check_compat.py --all
   ```
3. **Vyhodnoť výsledek** podle priorit `P0` → `P3` níže.
4. **Sestav a nasaď mod** (jen při zavřené hře):
   ```powershell
   python tools/build.py --mod <mod_name> --deploy
   ```
5. **Proveď rychlý smoke-test ve hře** (viz kapitola 4) a zkontroluj `<WOT_DIR>/game.log`.
6. **Potvrď novou verzi hry** v `mod_meta.json` i v hlavním `README.md`:
   ```powershell
   python tools/check_compat.py --all --update-verified
   ```
   *(Pokud byla potřeba úprava kódu modu, nejdřív zvedni jeho verzi přes `python tools/bump_version.py <mod_name> patch|minor|major` a znovu přestav.)*
7. **Ověř a vydej GitHub Release (až po souhlasu):**
   ```powershell
   python tools/bump_version.py --check-release
   ```
   Poté commit na `main` začínající `release:` (např. `release: WoT <verze>`) a push (nebo ruční `Actions → Build & Publish Release Pack`).

---

## 2. Co ověřovat a opravovat jako PRVNÍ (priority P0 → P3)

| Priorita | Příznak v `check_compat.py` | Dopad | Co dělat jako první |
| --- | --- | --- | --- |
| **P0 — Kritické** | `unexpected pyc magic` | Klient přešel na jinou verzi Pythonu (dosud `03f30d0a` = Python `2.7`). Žádný `.wotmod` s `.pyc` z Py2.7 se nenačte. | Ověřit novou verzi Pythonu v `win64/` a `scripts.pkg`; je nutná úprava `Dockerfile`, `tools/build.py` a syntaxe zdrojáků. |
| **P1 — Kritické (`[FAIL]`)** | `severity: "critical"` (`gui/mods/__init__.pyc`, `PlatoonController`, `HangarSpace`, `PlayerEvents`, `InputHandler`, `Keys`, `adisp`, `REQUEST_TYPE`) | Mod se nemusí načíst vůbec, nebo přestane fungovat základní funkce (např. Varianty B + C u `platoon_quick_ready`). | Zkontrolovat přesně ten uvedený `.pyc` modul v novém `scripts.pkg`, najít přejmenovanou třídu/metodu/parametr a opravit `controller.py` + `compat_checks.json`. |
| **P2 — Funkční (`[WARN]`)** | `severity: "feature"` (`PrebattlePresenter`, `PrebattleModel`, `UnitEntity.isVehiclesReadyToBattle`) | Nejčastější zlom při úpravách garáže (Gameface). Doplňková funkce (např. Varianta A) se přes `try/except` bezpečně odpojí, jádro modu běží dál. | Dočasně lze funkci vypnout v `config.json` (`smart_battle_button.enabled: false`). Poté zkontrolovat nové názvy private atributů (`_PrebattlePresenter__*`) a signatury metod `_onAction` / `__setStates`. |
| **P3 — Běhové chování** | `check_compat.py` hlásí vše `[OK]`, ale ve hře něco nefunguje | Změnila se logika/sémantika za běhu, návratový typ nebo UI vrstva (HTML/CSS/JS v Gameface), případně konflikt s jiným modem. | Dočasně nastavit `"debug_log": true` v `mods/configs/<autor>/<mod>/config.json`, restartovat hru, zopakovat akci a projít `<WOT_DIR>/game.log`. |

---

## 3. Rychlá diagnostika podle příznaku (`platoon_quick_ready`)

| Příznak ve hře | První kontrola v `game.log` / nastavení | Nejpravděpodobnější příčina |
| --- | --- | --- |
| Mod se vůbec nenačetl | `Select-String -Path '<WOT_DIR>\game.log' -Pattern 'nosmall\.platoon_quick_ready\|PlatoonQuickReady'` | `.wotmod` leží ve staré složce `mods/<stara_verze>/`, nebo je zabalený s kompresí místo `ZIP_STORED`, nebo chyba při importu v `mod_*.pyc`. |
| V logu je traceback při startu | Řádky `Failed to initialize` / `Failed to install hooks` | Přejmenovaný modul nebo metoda (`P1`/`P2`). |
| Okno čety se po bitvě neotevře (Varianta B) | Zapnout `debug_log: true`, hledat `Battle ended`, `Scheduling platoon auto-open`, `Skipped auto-open` | Zpožděná synchronizace čety (zvýšit `delay_seconds` / `max_retries`), změna `onSpaceCreate` / `onAvatarBecomeNonPlayer`, nebo `evaluateVisibility`. |
| Zkratka nereaguje (Varianta C) | Hledat `Key event for target key=` nebo `Hotkey matched but ignored` | Globální kolize v OS/overlayi (např. `ALT+R` v NVIDIA/AMD Overlayi), pravý `AltGr` (`CTRL+ALT`) místo levého `Alt`, nebo aktivní `5.0 s` serverový cooldown (`cd=True`). |
| Horní tlačítko `BITVA!` zůstane šedivé (Varianta A) | Hledat `Smart Battle button override active` / `Smart Battle button skipped` | Jiná hodnota `restriction` než `UNIT_RESTRICTION.NOT_READY_IN_SLOTS`, nevalidní tank (`veh_ready=False`), nebo změna `PrebattlePresenter` / `PrebattleModel`. |

---

## 4. Minimální smoke-test po patchi (cca 3–5 minut)

1. Spustit hru a ověřit v `game.log` řádek `[PlatoonQuickReady] Initialized v...` bez tracebacku.
2. **Varianta C:** Vytvořit četu (klidně pro 1 hráče), zavřít okno čety a stisknout nastavenou zkratku → musí přepnout `Nepřipraven ↔ Připraven`.
3. **Varianta B:** Po návratu z bitvy v četě (ve stavu `Nepřipraven`) se musí okno čety samo otevřít.
4. **Varianta A (pokud je zapnutá):** V četě s nepřipraveným spoluhráčem ověřit, že šedivé `BITVA!` se změní na aktivní `Připraven!`, a po připravení (nebo pro velitele připraveného k odjezdu) zůstává nativní červené `BITVA!`.
5. Po otestování vrátit `"debug_log": false` a zkontrolovat, že `game.log` neobsahuje chyby pod `[PlatoonQuickReady]`.
6. Pokud by cokoliv dělalo problémy, otestovat hru v **Safe Mode** (WGC) — případně provést rollback smazáním vlastního `.wotmod`.

---

## 5. Kdy měnit `version` vs. `verified_wot_version`

V `mods/<mod_name>/mod_meta.json`:

* **Žádná změna kódu** (mod na novém patchi prošel kontrolou i smoke-testem): změnit pouze **`verified_wot_version`** (automaticky přes `python tools/check_compat.py --all --update-verified`, případně `python tools/bump_version.py --wot-version <verze>`).
* **Oprava chyby nebo přizpůsobení novému API:** zvednout **`version`** přes `python tools/bump_version.py <mod_name> patch` (pro novou funkci `minor`, pro breaking změnu `major`), doplnit/aktualizovat `compat_checks.json` a `tests/`, přestavět, otestovat a následně spustit `--update-verified`.
* **Automatická pojistka:** `python tools/bump_version.py --check-release` (spouští se i v GitHub Actions při releasu) zablokuje vydání, pokud se od posledního release tagu změnil kód v `src/` nebo `res/`, ale zůstala původní `version`, nebo pokud není synchronizovaný kořenový `README.md`.

---

## 6. Jak bezpečně prozkoumat změněný `.pyc` v novém `scripts.pkg`

* **Nikdy** neupravuj `<WOT_DIR>/res/packages/scripts.pkg`.
* Vyextrahuj jen konkrétní `.pyc` soubor do dočasné složky mimo `src/` a analyzuj ho read-only v izolovaném Docker kontejneru (`python:2.7.18-slim`, `--network none`, `:ro` mount) pomocí `marshal` / `dis` (nebo porovnej proti komunitnímu repozitáři dekompilovaných skriptů `wot-src` pro příslušnou verzi hry).
* Po opravě nezapomeň aktualizovat očekávané signatury v `mods/<mod_name>/compat_checks.json`, aby další patch chytil případnou další změnu.
