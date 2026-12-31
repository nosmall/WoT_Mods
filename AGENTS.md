# Pravidla projektu — WoT_Mods (Monorepo)

* **Profil autorství:** `public` (`nosmall`, `https://github.com/nosmall`, licence `MIT`).
* **Monorepo struktura:** Každý `.wotmod` mod žije izolovaně v `mods/<mod_name>/` (`mod_meta.json`, `README.md`, `src/`, volitelné `res/`, `tests/`). Doporučené externí nástroje mimo `.wotmod` (např. `wot_antispy`) žijí izolovaně v `extras/<nazev>/`. Sdílený build modů běží přes `tools/build.py` (`--mod`, `--all`, `--new`).
* **Žádné kolize sdíleného kódu mezi `.wotmod`:** Nebalit sdílené helpery pod stejnou globální Python cestu do více `.wotmod` archivů (jinak by se vzájemně přepisovaly různými verzemi) — buď je vendorovat pod vlastní balíček modu, nebo vyčlenit jako samostatný knihovní `.wotmod`.
* **Ochrana ostré instalace hry:** Nikdy neupravovat `<WOT_DIR>/res/`, `win64/`, `paths.xml`, `version.xml`, `*.pkg` ani cizí `.wotmod` balíčky. Nasazení provádět pouze zkopírováním vlastního `.wotmod` do `<WOT_DIR>/mods/<verze>/` při zavřené hře.
* **Externí konfigurace:** Lokální cestu ke hře držet výhradně v `config.local.json` (ignorovaný v Gitu); verzovat pouze `config.example.json`.
* **Žádné veřejné pushování bez pokynu:** Repozitář je udržován lokálně, dokud uživatel výslovně neschválí push.
* **Python 2.7 a `.wotmod` pravidla:** Veškerý kód v `mods/*/src/` a `mods/*/tests/` musí být validní Python 2.7 (žádné f-stringy, type hints, `async/await`), kompilovaný přes Docker `python:2.7.18-slim` (`03 f3 0d 0a`). Balíček `.wotmod` musí používat výhradně `ZIP_STORED` (komprese `0`).
* **Modularita:** Oddělovat čistou logiku (*Pure Core* v `core.py`) od I/O a WoT API adapteru (`controller.py`, `hooks.py`). Cíl 200–450 řádků, tvrdý strop 750 řádků na soubor.
* **Fair Play Policy:** Pouze garážové UX funkce bez jakéhokoli zásahu do bitvy nebo nespravedlivé výhody.
