# Bezpečný workflow pro vývoj a testování na ostré instalaci WoT

Krátký kontrolní seznam, který minimalizuje riziko poškození instalace `<WOT_DIR>` (cestu držíme v lokálním `config.local.json`).

## A. Jednorázová příprava (před prvním nasazením)

- [ ] Ověřit aktuální verzi hry v `<WOT_DIR>\version.xml` (porovnat s `verified_wot_version` v `mods/*/mod_meta.json`).
- [ ] Vytvořit záložní kopii složek `mods\`, `res_mods\` (nebo alespoň `mods\configs\` a seznamu nainstalovaných `.wotmod` + `aslain_installed.xml`) mimo `<WOT_DIR>`.
- [ ] Mít připravené 1–2 aktuální `.wotreplay` soubory z `<WOT_DIR>\replays\` (stejná verze jako klient) pro offline testování bitevních modů.
- [ ] Připravit **Python 2.7** výhradně pro kompilaci `.py` → `.pyc` (nepřepisovat výchozí `python` v `PATH`, volat jej cíleně z build skriptu).
- [ ] Vytvořit lokální ne-verzovanou konfiguraci (např. `config.local.json`) s cestou ke hře a verzí klienta (v Gitu udržovat jen `config.example.json`).

## B. Build fáze (pouze ve workspace `WoT_Mods`)

- [ ] Zkontrolovat Python 2.7 syntaxi (žádné f-stringy, type hints, `async/await`, Python 3-only importy).
- [ ] Zkompilovat zdrojové `.py` pomocí **Python 2.7** do `.pyc` a ověřit magic bytes `03 f3 0d 0a`.
- [ ] Zkontrolovat `meta.xml` (`<id>`, `<version>`, `<name>`, `<description>`).
- [ ] Zabalit do `dist/<id>_<version>.wotmod` metodou **`ZIP_STORED` (level 0, bez komprese)**.
- [ ] Ověřit obsah balíčku (správná cesta `res/scripts/client/gui/mods/mod_*.pyc`, žádný zdrojový bordel, žádné hardcoded citlivé údaje).

## C. Nasazení do hry (minimální zásah)

- [ ] Ujistit se, že hra **není spuštěná**.
- [ ] **Nikdy** neměnit soubory v `res\`, `win64\`, `paths.xml`, `version.xml` ani `*.pkg`.
- [ ] **Nikdy** nepřepisovat ani nemazat cizí `.wotmod` soubory.
- [ ] Zkopírovat **pouze** svůj jeden soubor do `<WOT_DIR>\mods\<verze>\<id>_<version>.wotmod` (nejdřív smazat svou předchozí verzi, ať nevzniknou duplicity).

## D. Testování a diagnostika

- [ ] **Bitevní mod:** otestovat nejprve offline spuštěním replaye (při zavřené hře):
      `"<WOT_DIR>\win64\WorldOfTanks.exe" "<WOT_DIR>\replays\<soubor>.wotreplay"`
- [ ] **Garážový mod:** spustit hru standardně přes WGC.
- [ ] Zkontrolovat `<WOT_DIR>\game.log`:
  - je náš balíček vypsaný u `[PY_DEBUG] Mod package ... loaded`?
  - objevily se chyby / tracebacky pod naším logovacím prefixem nebo `[SCRIPT]`?
- [ ] V případě podezření na konflikt s ostatními mody spustit hru přes WGC v **bezpečném režimu (Safe Mode)** a porovnat chování.

## E. Okamžitý rollback

- [ ] Zavřít hru.
- [ ] Smazat svůj `<id>_<version>.wotmod` z `<WOT_DIR>\mods\<verze>\` (a případně svou složku z `<WOT_DIR>\mods\configs\<autor>\`).
- [ ] Ostatní soubory instalace zůstávají 100% nedotčené.

## F. Po aktualizaci hry (nový micro-patch / major verze)

- [ ] Znovu přečíst `version.xml` a `paths.xml`.
- [ ] Spustit read-only kontrolu API kompatibility: `python tools/check_compat.py --all` (ověří magic bytes, moduly, třídy, metody i signatury v `scripts.pkg`).
- [ ] Při chybě nebo hlubší diagnostice postupovat podle [03_PATCH_UPDATE_RUNBOOK.md](03_PATCH_UPDATE_RUNBOOK.md) (priority `P0` → `P3`).
- [ ] Po rychlém testu ve hře zapsat novou ověřenou verzi přes `python tools/check_compat.py --all --update-verified` (zaktualizuje `mod_meta.json` i tabulku v hlavním `README.md`).
- [ ] Pokud některá kontrola selže, opravit mod ve workspace, překompilovat a znova otestovat.
