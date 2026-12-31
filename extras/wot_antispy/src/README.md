# WoT_AntiSpy

Reverzibilní PowerShell nástroj (**Windows PowerShell 5.1+** i **PowerShell 7+**) pro zablokování nežádoucí telemetrie **World of Tanks (EU)** a **Wargaming.net Game Center (WGC)** bez omezení hraní, obchodu, klanů či misí.

Detailní analýzu toho, co všechno o vás Wargaming sbírá, včetně kompletního seznamu domén, IP adres a připraveného blocklistu pro **AdGuard Home / AdGuard DNS**, najdete v [WG_TELEMETRY_ANALYSIS.md](docs/WG_TELEMETRY_ANALYSIS.md).

---

## Co nástroj provádí (Úroveň 1 — nulový dopad na hraní)

1. **`hosts` (pouze čistá WG telemetrie):** bezpečně přidá vymezený blok (`# >>> WoT_AntiSpy START` .. `END`) pro domény z `config.psd1` (`cat.wargaming.net`, `wgusst-wgceu.wargaming.net`, `wgusstipv6-wgceu.wargaming.net`, `cm-eu.wargaming.net`, `collect.wargaming.net`, `cspreport.wargaming.net`) a odstraní případný duplicitní starý řádek `0.0.0.0 cat.wargaming.net`. Reklamní domény třetích stran globálně v `hosts` **neblokuje**, aby neovlivnil zbytek PC (pro ně použijte AdGuard blocklist z dokumentace).
2. **Windows Firewall (Outbound Block):**
   * Kompletně zablokuje odchozí provoz pro obě instance `WargamingErrorMonitor.exe` (WoT i WGC).
   * Zablokuje **DNS-over-HTTPS (DoH)** (TCP i UDP porty `443`, `853`) **výhradně pro procesy WoT/WGC CEF** (`cef_browser_process.exe`, `cef_subprocess.exe`, `wgc_renderer_host.exe`, `wgc.exe`), aby Chromium nemohlo obcházet `hosts`.
3. **Windows Firewall (Inbound P2P úklid):** zakáže nepotřebná příchozí `Inbound Allow` pravidla pro `wgc.exe` a `WorldOfTanks.exe` a jejich názvy uloží do zálohy pro čistý rollback.
4. **Hardening WGC:** odstraní záznam `Wargaming.net Game Center` z `HKCU\...\Run` (se zálohou) a v `preferences.xml` vypne běh na pozadí (`exit_on_close=true`, `background_installation=false`, `auto_update=false`, `upcoming_updates=false`, `autoplay_video_previews=false`, `show_survey_on_installation_cancel=false`).
5. **Volitelný NTFS zámek složek (`icacls`):** pro `win64\Reports`, `win64\Logs` a `GameCenter\cat\Reports` nastaví lokalizačně nezávislé odepření zápisu pro `Everyone` (`*S-1-1-0:(OI)(CI)(WD,AD)`), které na rozdíl od starého `attrib +r` skutečně funguje. Lze přeskočit volbou v menu nebo přepínačem `-SkipNtfs`.
6. **Úklid CEF DoH cache:** smaže soubory `Network Persistent State` ve WoT a WGC cache.

---

## Struktura složky

* [run_WoT_AntiSpy.cmd](run_WoT_AntiSpy.cmd) — jednoduchý spouštěč s automatickým vyžádáním oprávnění správce.
* [WoT_AntiSpy.ps1](WoT_AntiSpy.ps1) — hlavní skript (podporuje `-WhatIf`, zálohy, rotaci logů a čistý rollback).
* [WoT_AntiSpy.Core.psm1](WoT_AntiSpy.Core.psm1) — pomocný modul automaticky načítaný skriptem `WoT_AntiSpy.ps1`.
* [config.example.psd1](config.example.psd1) — šablona konfigurace. Při prvním spuštění se z ní vytvoří `config.psd1` (cesty k WoT/WGC upravte tam).
* [docs/WG_TELEMETRY_ANALYSIS.md](docs/WG_TELEMETRY_ANALYSIS.md) — přehled sledování, tabulky domén/IP a AdGuard DNS blocklist.
* `config.psd1`, `backups/`, `logs/` — vzniknou automaticky při použití (lokální stav tohoto PC: záloha `hosts`, `preferences.xml`, `state.json` pro rollback, logy).

> **Přenos na jiný PC / sdílení:** zkopírujte tuto složku, ale **bez** `config.psd1`, `backups/` a `logs/`. Na cílovém PC spusťte `run_WoT_AntiSpy.cmd`.

---

## Rychlý start

Dvojklikněte na **`run_WoT_AntiSpy.cmd`** (automaticky si vyžádá práva správce) a vyberte v menu:

* `[1]` Instalovat kompletní ochranu (Hosts + FW + WGC + NTFS)
* `[2]` Instalovat ochranu BEZ NTFS zámku složek
* `[3]` Odinstalovat / kompletní rollback do původního stavu
* `[4]` Zobrazit aktuální stav ochrany
* `[5]` Dry-Run náhled (`-WhatIf` — nic nezmění)
* `[6]` Spustit World of Tanks přímo bez WGC
* `[0]` Ukončit

### Použití z příkazové řádky (PowerShell)

```powershell
# Náhled změn bez zápisu do systému
.\WoT_AntiSpy.ps1 -Action Install -WhatIf

# Instalace (jako správce) - případně s ukončením běžícího WGC a bez NTFS zámku
.\WoT_AntiSpy.ps1 -Action Install -ForceStopWgc
.\WoT_AntiSpy.ps1 -Action Install -SkipNtfs -ForceStopWgc

# Kontrola stavu (nevyžaduje práva správce)
.\WoT_AntiSpy.ps1 -Action Status

# Kompletní odinstalace / rollback (jako správce)
.\WoT_AntiSpy.ps1 -Action Uninstall -ForceStopWgc

# Přímé spuštění hry bez WGC
.\WoT_AntiSpy.ps1 -Action LaunchGame
```


