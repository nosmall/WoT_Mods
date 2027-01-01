# Pravidla projektu — WoT_Mods (Monorepo)

* **Profil autorství:** `public` (`nosmall`, `https://github.com/nosmall`, licence `MIT`).
* **Monorepo struktura:** Každý `.wotmod` mod žije izolovaně v `mods/<mod_name>/` (`mod_meta.json`, `README.md`, `src/`, volitelné `res/`, `tests/`). Doporučené externí nástroje mimo `.wotmod` (např. `wot_antispy`, `wot_mods_manager`) žijí izolovaně v `extras/<nazev>/`. Sdílený build modů běží přes `tools/build.py` (`--mod`, `--all`, `--new`).
* **Žádné kolize sdíleného kódu mezi `.wotmod`:** Nebalit sdílené helpery pod stejnou globální Python cestu do více `.wotmod` archivů (jinak by se vzájemně přepisovaly různými verzemi) — buď je vendorovat pod vlastní balíček modu, nebo vyčlenit jako samostatný knihovní `.wotmod`.
* **Ochrana ostré instalace hry:** Nikdy neupravovat `<WOT_DIR>/res/`, `win64/`, `paths.xml`, `version.xml`, `*.pkg` ani cizí `.wotmod` balíčky. Nasazení provádět pouze zkopírováním vlastního `.wotmod` do `<WOT_DIR>/mods/<verze>/` při zavřené hře.
* **Externí konfigurace:** Lokální cestu ke hře držet výhradně v `config.local.json` (ignorovaný v Gitu); verzovat pouze `config.example.json`.
* **Žádné veřejné pushování bez pokynu:** Veřejný remote `origin` (`nosmall/WoT_Mods`) je připojený, ale `git push` ani spuštění GitHub Release nikdy neprováděj bez výslovného souhlasu uživatele.
* **Verzování (Single Source of Truth & SemVer):**
  * Jediný zdroj pravdy pro `version` (`X.Y.Z`) a `verified_wot_version` (`A.B.C.D`) je `mods/<mod_name>/mod_meta.json`. **Nikdy** nepiš aktuální čísla verzí natvrdo do nadpisů README ani do docstringů zdrojového kódu.
  * Kdy co povýšit: `patch` (bugfix / oprava po WoT patchi), `minor` (nová funkce / nastavení), `major` (breaking změna), pouze `verified_wot_version` (nový WoT patch bez úpravy kódu modu).
  * Změny verzí prováděj přes `python tools/bump_version.py <mod|manager> patch|minor|major` nebo `python tools/check_compat.py --all --update-verified` (automaticky synchronizují tabulku v kořenovém `README.md`). Verze GUI Manageru (`Nosmall WoT Mods Manager`, release `Nosmall_WoT_Mods_Manager.zip`) žije v `extras/wot_mods_manager/manager_meta.json`, release pipeline generuje i `manifest.json` a `menu_dependencies.zip`.
* **Synchronizace nastavení modů s GUI Managerem (povinné pravidlo):**
  * Při každém přidání, přejmenování, změně výchozí hodnoty/limitu nebo odebrání klíče v `DEFAULT_CONFIG` jakéhokoli modu **musíš současně aktualizovat `mods/<mod_name>/config_schema.json`** (zdroj pravdy pro editor nastavení v `Nosmall WoT Mods Manager`, automaticky vkládaný do `manifest.json`).
  * Shodu automaticky hlídá `python tools/bump_version.py --check-release` i `python -m unittest discover -s tools/tests -v` (fail-closed guard přes AST bez spouštění Python 2.7 kódu).
* **Kontrola stavu a úspora AI tokenů (`tools/check_status.py`):**
  * Před ruční analýzou po WoT patchi, při ověřování aktuálnosti modů nebo před releasem vždy nejprve spusť `python tools/check_status.py` (případně `--fast` bez Dockeru nebo `--ai-brief` pro minimální kontext do AI promptu; exit kódy: `0` = aktuální, `10` = vydat release, `20` = vyžaduje úpravu).
  * Samotný `check_status.py` i `check_compat.py` objevují mody pod `mods/` automaticky (`discover_mods()`), takže při přidání nového modu není nutné skript přepisovat — **povinně** ale musí každý nový i upravený mod udržovat:
    1. `mods/<mod_name>/compat_checks.json` (všechny WoT `.pyc` moduly, třídy, metody a symboly, na kterých mod závisí — aktualizovat při každém přidání nového WoT importu/hooku v `src/`),
    2. `mods/<mod_name>/config_schema.json` (1:1 s `DEFAULT_CONFIG`),
    3. `mods/<mod_name>/mod_meta.json` (`summary_cs`, `summary_en`, `version`, `verified_wot_version`) a řádek v tabulce v kořenovém `README.md` (CZ i EN).
  * Pouze při přidání **nového externího nástroje v `extras/`** (mimo `wot_mods_manager` a `wot_antispy`) doplň sledování jeho zdrojové složky do `tools/release_deps.json` / `tools/check_status.py`.
* **GitHub Releases (úsporné CI):**
  * Běžné commity na `main` nespouštějí Docker CI ani release.
  * Nový jednotný Pack Release (`Latest`) se spouští commitem na `main` s prefixem `release:` (např. `release: Auto Collector v0.4.1` → automatický tag `wot-<ver>-rN`, nebo explicitně `release: vX.Y.Z ...`), případně ručně v `Actions → Build & Publish Release Pack`.
  * Před každým `release:` commitem spusť `python tools/bump_version.py --check-release` (stejná pojistka běží i v `.github/workflows/release.yml` a zablokuje release při zapomenutém bumpu `version` po změně v `src/`/`res/` nebo při rozsynchronizovaném `README.md`).
  * Úplný postup pro vydání viz projektový skill `.agents/skills/wot-release/SKILL.md`.
* **Python 2.7 a `.wotmod` pravidla:** Veškerý kód v `mods/*/src/` a `mods/*/tests/` musí být validní Python 2.7 (žádné f-stringy, type hints, `async/await`), kompilovaný přes Docker `python:2.7.18-slim` (`03 f3 0d 0a`). Balíček `.wotmod` musí používat výhradně `ZIP_STORED` (komprese `0`).
* **Modularita:** Oddělovat čistou logiku (*Pure Core* v `core.py`) od I/O a WoT API adapteru (`controller.py`, `hooks.py`). Cíl 200–450 řádků, tvrdý strop 750 řádků na soubor.
* **Fair Play Policy:** Pouze garážové UX funkce bez jakéhokoli zásahu do bitvy nebo nespravedlivé výhody.
