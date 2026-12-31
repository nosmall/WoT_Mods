# Vývoj modů pro World of Tanks — technický souhrn

> Tento dokument vznikl na základě **čistě read-only** inspekce lokální instalace hry (žádný soubor ve složce hry nebyl upraven ani smazán).

## 1. Zjištěný stav lokální instalace a prostředí

V dokumentaci dále používáme `<WOT_DIR>` pro lokální složku instalace hry (konfiguruje se v ne-verzovaném `config.local.json`).

| Položka | Zjištěná hodnota | Zdroj |
| --- | --- | --- |
| Verze klienta | `v.2.4.2.2 #1018` (branch `v2.4.2`, client `2683203`, overrides `2683553`) | `version.xml` |
| Region / realm | `EU` | `version.xml` |
| Typ klienta | `hd` (HD textury a modely) | `app_type.xml` |
| Jazyk klienta | `cs` (revize `2682432`, 312 `.mo` souborů v `res/text/lc_messages/`) | `loc_version.xml`, `res/text/` |
| Vestavěný Python | **Python 2.7 (64-bit)** (`win64/python27.dll`, ~5,59 MB) | `win64/`, magic bytes `.pyc` |
| Bytecode hlavička | `03 f3 0d 0a` (`62211` LE uint16 = CPython 2.7) | `res/packages/scripts.pkg` i `.wotmod` |
| Logovací soubor | `game.log` v kořeni hry (starší `python.log` zde neexistuje) | kořen `<WOT_DIR>` |
| UI vrstvy | **Gameface / Coherent (`cohtml.WindowsDesktop.dll`, `RenoirCore`, `v8.dll`)**, **Scaleform/Flash** (`res/gui/flash/`), **CEF/Chromium** (`libcef.dll`, `res/cef/`) | `win64/`, `res/`, `game.log` |
| Core skripty | `res/packages/scripts.pkg` (~164,7 MB, 12 952 položek) | `res/packages/` |
| Replaye | `<WOT_DIR>/replays/*.wotreplay` (včetně aktuální verze `2.4.2.2`) | `replays/` |

### Poznámky ke struktuře instalace a nástrojům

* Aktivní `.wotmod` balíčky se načítají rekurzivně z `<WOT_DIR>/mods/<verze>/` (včetně podsložek). Všechny musí být zabalené bez komprese (`ZIP_STORED`, metoda `0`).
* Po každém patchi hry zůstávají složky předchozích verzí v `mods/<stara_verze>/` a `res_mods/<stara_verze>/`; podle `paths.xml` se načítá vždy jen aktuální verze klienta.
* **Duplicity balíčků:** Pokud stejný `.wotmod` leží jak v kořeni `mods/<verze>/`, tak v podsložce, může být načten dvakrát — stav ověřuj v `game.log` pod `[PY_DEBUG] Mod package`.
* **Fair Play:** U veškerých cizích i vlastních modů hlídej soulad s Wargaming Fair Play Policy (viz kapitola 7).
* **Běžná sdílená komunitní API (volitelné závislosti):**
  * ModsList API (`me.poliroid.modslistapi`, `eksmods.modsListApiGF`)
  * Settings API (`izeberg.modssettingsapi`, `polarfox.vxSettingsApi`, `eksmods.settingsApiGF`)
  * Gameface / WULF pomocný framework (`net.openwg.gameface`)

### Požadované nástroje pro build v tomto repozitáři

| Nástroj | Účel |
| --- | --- |
| `git` | Verzování zdrojového kódu |
| **Docker Desktop / Docker Engine** | Kompilace `.py` → `.pyc` a unit testy v izolovaném `python:2.7.18-slim` kontejneru (`03 f3 0d 0a`) |
| `python` 3.x (hostitel) | Spouštění `tools/build.py`, `tools/check_compat.py` a `tools/scaffold.py` |
| `node` / `npm` *(volitelné)* | Pouze pro mody s vlastním Gameface (HTML/CSS/JS/TS) frontendem |

---

## 2. Jak World of Tanks načítá mody (`paths.xml`)

Soubor `<WOT_DIR>/paths.xml` definuje prioritu virtuálního souborového systému (od nejvyšší):

1. **`./res_mods/2.4.2.2/`** — volné soubory, nejvyšší priorita, přepisují vše ostatní (`cacheSubdirs="true"`).
2. **`./mods/2.4.2.2/`** — rekurzivní načítání všech `*.wotmod` balíčků (připojuje se jejich vnitřní složka `res/`).
3. **`./res/packages/*.pkg`** — originální herní archivy (`scripts.pkg`, `gui-part1..4.pkg`, `audioww-part1..3.pkg`, `misc.pkg`, mapy atd.).

### Pořadí načítání `.wotmod`

* Výchozí řazení probíhá podle `<id>` v `meta.xml` (pokud chybí, podle názvu souboru) — abecedně.
* Vlastní pořadí lze vynutit souborem `mods/<verze>/load_order.xml`.
* Po každém patchi hry (např. změna `2.4.2.2` → `2.4.3.0`) se složka `mods/<verze>/` a `res_mods/<verze>/` musí posunout na novou verzi (u vlastního `.wotmod` obvykle stačí přesunout a otestovat kompatibilitu hooků).

---

## 3. Anatomie a pravidla `.wotmod` balíčku

Soubor `.wotmod` je standardní **ZIP archiv přejmenovaný na `.wotmod`**, ale platí tvrdá pravidla:

1. **Komprese MUSÍ být `ZIP_STORED` (level `0`, bez komprese)!** Komprimované položky (`Deflate`) klient nenačte správně.
2. **Pojmenování souboru:** `<autor>.<nazev_modu>_<verze>.wotmod` (např. `net.example.mymod_0.1.0.wotmod`), stejné `<id>` v `meta.xml`.
3. **Všechny Python skripty musí být zkompilované Pythonem 2.7 do `.pyc`** (`magic` hlavička `03 f3 0d 0a`). Zdrojové `.py` soubory produkční klient ignoruje.
4. **Konfigurace a uživatelská data** ukládat mimo `.wotmod`, ideálně do `mods/configs/<autor>/<mod>/config.json` (aby aktualizace `.wotmod` nepřepsala nastavení uživatele).

### Doporučená vnitřní struktura

```text
net.example.mymod_0.1.0.wotmod   (ZIP_STORED)
├── meta.xml
└── res/
    ├── scripts/
    │   └── client/
    │       └── gui/
    │           └── mods/
    │               ├── mod_example.pyc           # Tenký vstupní bod (loader hledá mod_*.pyc)
    │               └── example_mod/              # Vlastní balíček s logikou
    │                   ├── __init__.pyc
    │                   ├── config.pyc
    │                   └── hooks.pyc
    ├── gui/
    │   └── gameface/                             # Volitelné: HTML/CSS/JS pro Gameface UI
    │       └── mods/...
    └── text/
        └── lc_messages/                          # Volitelné: překlady (.mo)
```

### Příklad `meta.xml`

```xml
<root>
    <id>net.example.mymod</id>
    <version>0.1.0</version>
    <name>Example Mod</name>
    <description>Kratky popis funkcionality modu.</description>
</root>
```

### Vstupní bod (`mod_*.pyc`) a životní cyklus

Vestavěný mod loader (`scripts/client/gui/mods/__init__.pyc`) po startu klienta prohledá `gui/mods/`, naimportuje všechny `mod_*.pyc` a následně zavolá jejich volitelné funkce:

* `init()` — volá se jednou při startu klienta (registrace hooků, listenerů, načtení konfigurace).
* `fini()` — volá se při ukončení klienta (odregistrování listenerů, uložení stavu/konfigurace).

---

## 4. UI vrstvy ve WoT 2.4.2.2

WoT v aktuální verzi kombinuje **dvě UI technologie** (+ CEF pro externí webové stránky jako obchod):

1. **Gameface / WULF** (`frameworks.wulf` + Coherent `cohtml` + `v8`) — **doporučený moderní směr** pro nová okna, panely v garáži i novější části HUDu.
   * Architektura: Python `View` + `ViewModel` (`scripts/client/frameworks/wulf/view/` a `windows_system/`) + frontend HTML/CSS/JS.
   * Při tvorbě vlastního Gameface modu se v komunitě používá sdílený balíček `net.openwg.gameface` (už je v této instalaci přítomen) pro registraci zdrojů do `UiResourceManager` (`res_map.json`) a typové definice `wot-gameface-types` (TypeScript/JS).
   * Přesné signatury tříd `frameworks.wulf` je vždy nutné ověřit proti dekompilovanému `scripts.pkg` aktuální verze hry (API se mezi verzemi WoT mění).
2. **Scaleform (Flash / ActionScript 3)** (`scripts/client/gui/Scaleform/`, `res/gui/flash/*.swf`) — legacy vrstva, ale v `game.log` je potvrzeno, že stále běží pro řadu bitevních prvků (např. `battleCrosshairsApp.swf`, `battleDamageIndicatorApp.swf`, `battleDirectionIndicatorApp.swf`, `battlePredictionIndicatorApp.swf`, `battleVehicleMarkersApp.swf`).
3. **Minimalistické mody bez vlastního GUI:**
   * Pokud stačí logika/automatizace v garáži nebo notifikace v notifikačním centru, není nutné psát ani SWF, ani Gameface frontend — stačí čistý Python 2.7 a případně registrace voleb přes některé existující Settings API (`izeberg.modssettingsapi`, `eksmods.settingsApiGF` apod.).

---

## 5. Jak číst logy a ladit

* Hlavní log je **`<WOT_DIR>/game.log`** (v době inspekce ~19,8 MB, přes 135 tis. řádků).
* Formát řádků:
  `[YYYY-MM-DD HH:MM:SS.mmm] [LEVEL] [Thread] [DOMAIN] zpráva`
* Užitečné filtry v PowerShellu při ladění (read-only):
  * Načtení `.wotmod` balíčků: `Select-String -Path '<WOT_DIR>\game.log' -Pattern '\[PY_DEBUG\] Mod package'`
  * Chyby a tracebacky vlastního modu: `Select-String -Path '<WOT_DIR>\game.log' -Pattern '\[MyMod\]|Traceback|\[ERROR\].*\[SCRIPT\]'`
* Pozor: V `mods/2.4.2.2/` je aktivní `aslain.modmenu`, které aktivuje filtr spamu v logu (`Python.log spamfilter active`). Vlastní logovací prefix (např. `[MyMod]`) doporučujeme vždy držet jednotný.

---

## 6. Ochrana ostré instalace hry (klíčová pravidla)

Aby nedošlo k poškození ostré instalace ani k potřebě přeinstalace:

1. **NIKDY nemodifikovat** `<WOT_DIR>/res/`, `<WOT_DIR>/win64/`, `<WOT_DIR>/paths.xml`, `<WOT_DIR>/version.xml` ani `*.pkg`.
2. **Nezasahovat do cizích `.wotmod` ani `mods/configs/`** nainstalovaných Aslainem.
3. **Veškerý vývoj a build probíhá výhradně zde ve workspace** (`WoT_Mods`). Do hry se kopíruje **jen jeden** vlastní soubor `.wotmod` do `mods/<verze>/` (při úplném testování čistého stavu lze raději dočasně přesunout ostatní mody mimo `mods/` nebo mít druhou testovací složku — až po záloze).
4. **Rollback = smazání jednoho souboru `.wotmod`** (případně vlastní složky v `mods/configs/<autor>/`).
5. **Offline testování přes replaye:** Spuštění `"<WOT_DIR>\win64\WorldOfTanks.exe" "<WOT_DIR>\replays\<soubor>.wotreplay"` (při zavřené hře) otestuje bitevní logiku a UI bez připojení na živý server a bez rizika ovlivnění účtu nebo statistik.
6. **Bezpečný režim (Safe Mode):** Přes Wargaming Game Center (šipka u tlačítka *Hrát* → *Spustit hru v bezpečném režimu*) spustí čistou vanillu bez modů — užitečné pro ověření, zda problém způsobil mod nebo hra.
7. **Záloha před prvním nasazením:** Doporučujeme jednou zazálohovat `<WOT_DIR>/mods/` a `<WOT_DIR>/res_mods/` (alespoň seznam souborů / `aslain_installed.xml` + `mods/configs/`) mimo složku hry, než začneme cokoli nasazovat.
8. **Konfigurace cesty ke hře:** V budoucích build/deploy skriptech nikdy nehardcodovat cestu ke hře do kódu — držet ji v lokální konfiguraci (`.env` / `config.local.json`, ignorované v Gitu) a verzovat pouze `config.example.json`.

---

## 7. Wargaming Fair Play Policy (ochrana účtu)

Jakýkoli vlastní mod, který má být provozován na ostrém účtu, nesmí porušovat Fair Play Policy. Zakázané jsou zejména:

* Zobrazování pozic nepřátel mimo standardní herní pravidla, ničené objekty v reálném čase na minimapě, „duchové“ naposledy spatřených vozidel v 3D světě, směry hlavní nepřátel na minimapě, šipky na nejbližší nepřátele mimo vanillu.
* Změna průhlednosti objektů/vegetace/stěn pro snadnější viditelnost.
* Rozšířený aimbot (automatické míření na weakspoty, předsazování), laserové linky z hlavní nepřátel, automatizace střelby / makra.
* **Indikátory a časovače nabíjení nepřátel** v reálném čase.
* Zásahy do oficiálních mechanik klienta pro získání výhody (např. obcházení omezení *Armor Flashlight*).
* Automatické používání ne-prémiového vybavení/spotřebního doplňku před koncem bitvy.

Povolené jsou obecně kosmetické úpravy, statistiky/přehledy z legálních klientských dat, komfortní funkce v garáži (pokud neporušují pravidla WG), zvuky, vlastní ikony, konfigurátory a informační panely pracující jen s daty dostupnými ve vanilla klientovi.

---

## 8. Užitečné zdroje pro studium API a referenční implementace

* Dekompilované klientské skripty WoT (pro zjištění reálných názvů modulů, tříd a hooků — bez upravování lokálního `scripts.pkg`):
  * `StranikS-Scan/WorldOfTanks-Decompiled` (GitHub)
  * `izeberg/wot-src` / `wotstat/wot-src` (GitHub)
  * `boboben1/world_of_tanks_decompiled` (GitHub)
* OpenWG & Gameface:
  * `openwg/wot.gameface` (GitLab / `net.openwg.gameface`)
  * `wotstat/wot-gameface-types` (GitHub — TypeScript definice pro Gameface)
* Mod Hub & Fair Play Policy:
  * Oficiální **World of Tanks Mod Hub** (wgmods.net) — reference povolených modů
  * Oficiální pravidla **Fair Play Policy** na portálu World of Tanks EU

> Poznámka: Kód a signatury z komunitních repozitářů vždy ověřovat proti verzi `2.4.2.2`, protože WG mezi patchy přejmenovává nebo refaktoruje moduly v `gui/` a `frameworks/wulf/`.

---

## 9. Monorepo struktura workspace `WoT_Mods`

```text
WoT_Mods/
├── AGENTS.md                 # Pravidla celého repozitáře
├── Dockerfile                # Společný python:2.7.18-slim builder
├── docs/                     # Tato dokumentace a poznámky k návrhu
├── tools/
│   ├── build.py              # Build/test/deploy (--mod, --all, --new)
│   └── scaffold.py           # Generátor šablony nového modu
├── mods/
│   └── <mod_name>/
│       ├── mod_meta.json     # Metadata balíčku (.wotmod)
│       ├── README.md         # Dokumentace a config tabulka modu
│       ├── src/              # Zdrojové kódy Python 2.7
│       ├── res/              # Volitelné assety (ikony, překlady, Gameface UI)
│       └── tests/            # Jednotkové testy (Python 2.7)
├── build/                    # Dočasné .pyc soubory (ignorováno v Gitu)
├── dist/                     # Výsledné .wotmod balíčky (ignorováno v Gitu)
├── config.example.json       # Šablona lokální konfigurace (cesta ke hře, verze)
└── .gitignore                # Blokuje dist/, build/, *.pyc, config.local.json, .env, logy
```
