# Přehled telemetrie a sledování — World of Tanks & Wargaming Game Center

Tento dokument shrnuje, jaká data o vás a vašem PC sbírá hra **World of Tanks (EU)** a launcher **Wargaming.net Game Center (WGC)**, jaké procesy běží na pozadí a jaké domény/IP adresy lze bezpečně zablokovat (přes `WoT_AntiSpy`, Windows Firewall nebo **AdGuard Home / AdGuard DNS**), aniž by došlo k omezení hraní.

> **Bezpečnostní poznámka:** Dokument neobsahuje žádná osobní ani unikátní identifikační data konkrétního počítače nebo účtu (ID účtu, HW otisky, lokální cesty uživatele ani privátní IP adresy). Všechny zjištěné kategorie vycházejí z reálné analýzy souborů, logů, cache a síťových spojení EU klienta.

---

## 1. Co všechno o nás Wargaming sbírá a jak nás sleduje

### A) Wargaming Game Center (`wgc.exe`) — `StatsEventSender`
Největší objem sledování mimo samotný herní protokol provádí **launcher WGC**, který je ve výchozím nastavení nastaven tak, aby zůstával běžet na pozadí (`exit_on_close=false`, `background_installation=true`), každé 2 hodiny posílal telemetrii prostředí a každých 5 minut kontroloval push notifikace.

Zjištěné kategorie dat odesílané do `wgusst-wgceu.wargaming.net` (a `wgusstipv6-wgceu.wargaming.net`) — celkem **36+ typů událostí**:

* **`wgc_pc_info_v1` (podrobný otisk PC):**
  * **CPU:** model, rodina, výrobce, takt, počet fyzických a logických jader.
  * **GPU:** všechny grafické karty (integrovaná i dedikovaná), verze ovladačů, velikost VRAM, obnovovací frekvence, bitová hloubka.
  * **RAM a deska:** celková velikost, frekvence pamětí, výrobce základní desky/pracovní stanice.
  * **Monitory:** rozlišení a DPI všech displejů.
  * **Zvuk:** PCI ID zvukových zařízení, konfigurace kanálů, aktuální hlasitost systému Windows.
  * **Diskové oddíly:** písmena všech oddílů, celková kapacita, volné místo (GB), rozlišení SSD/HDD.
  * **Antivirus:** dotaz přes WMI `AntiVirusProduct`.
  * **Prohlížeč:** název a přesná verze výchozího prohlížeče + verze IE.
  * **Kompletní seznam nainstalovaných fontů ve Windows:** stovky položek (velmi unikátní otisk stroje).
  * **OS a zabezpečení:** přesný build Windows, jazyk, časové pásmo, stav UAC (`is_uac_enabled`), zda je uživatel lokální administrátor (`is_user_local_admin`), detekce notebooku/emulátoru.
* **Průběžná behaviorální telemetrie:**
  * `wgc_user_environment_v1` (každé 2 hodiny — seznam nainstalovaných WG her a trvalé identifikátory).
  * `wgc_start_v1`, `wgc_exit_v1` (přesná délka běhu relace v sekundách).
  * `game_launch_v1` (vč. aktivního napájecího plánu Windows).
  * `wgc_preferences_info_v2` (nastavení WGC, disk instalace, velikost a pozice okna).
  * `wgc_ui_screen_open_v1`, `wgc_ui_screen_close_v1`, `wgc_ui_item_selected_v1` (sledování kliknutí a otevřených obrazovek v launcheru).
  * `wgc_notification_interaction_v1` (reakce na reklamní kampaně a `campaign_id`).
  * `download_process_data_v2`, `game_part_*`, `wgc_part_*`, `wgc_update_*`, `game_get_token_v1`, `wgc_login_v1`, `wgc_error_occurred_v2`.

### B) Trvalé identifikátory PC a propojení s účtem
* Složka `%PROGRAMDATA%\Wargaming.net\GameCenter\data\` obsahuje dlouhodobé identifikátory:
  * `pc_id.dat` (otisk počítače)
  * `wgc_id.dat` (`installation_id`)
  * `wgc_tracking_id.dat` (`tracking_id`)
  * `wgc_vending_id.dat`
* Registr `HKCU\Software\Wargaming.net\Error Monitor\hardware_id` ukládá UUID sdílené oběma instancemi `WargamingErrorMonitor.exe`.
* Každá událost z WGC propojuje tato ID přímo s herním identifikátorem účtu (`spa_id`).

### C) Crash & telemetry monitor (`WargamingErrorMonitor.exe` / CAT)
* Spouští se **2×** (jedna instance pro WGC, druhá pro WoT).
* Instance u WoT se spouští s parametrem **`--enable_self_crash_personal_data`**.
* Registruje Windows Error Reporting (WER) handler, sleduje stav napájení, zapisuje lokální logy/reporty do `win64\Logs`, `win64\Reports` a `GameCenter\cat\Reports`, a periodicky se pokouší odesílat událost `monitor_online` na `cat.wargaming.net`.

### D) Vestavěné prohlížeče (CEF) — trackery třetích stran + DoH
* Oba vestavěné Chromium prohlížeče (`cef_browser_process.exe` / `cef_subprocess.exe` ve hře a `wgc_renderer_host.exe` ve WGC) načítají reklamní a analytické skripty třetích stran (Google Analytics 4, Microsoft Clarity, DoubleClick, TikTok, Meta/Facebook, Bing Ads, Taboola, OneTrust geolokace).
* `wgc_renderer_host.exe` navíc běží s `--no-sandbox` a s vypnutou funkcí `WebRtcHideLocalIpsWithMdns` (odhalování lokální IP přes WebRTC).
* **Obejití souboru `hosts` přes DoH:** Oba CEF prohlížeče ukládají v `Network Persistent State` spojení na **DNS-over-HTTPS (DoH)** resolvery (`dns.google`, `chrome.cloudflare-dns.com`, `doh.opendns.com`), přes které může Chromium lokální záznamy v `hosts` obejít.

### E) Samotný herní klient (`WorldOfTanks.exe`)
* **UI Logging (`collectUiStats: True` → `scripts/client/uilogging/*`):** přes `wgcg-eu.wargaming.net` získává session token (`UI_LOGGING_SESSION`) a sbírá metriky používání UI, výkonu v bitvě a garáži i **seznam načtených modů včetně MD5 hashů** (`uilogging/mods_statistic/logger.pyc`).
* **Herní statistiky (`helpers/statistics.pyc`):** přímo herním kanálem odesílá HW skóre (CPU/GPU/RAM/VRAM), grafická nastavení a časy načítání.
* **User-mode Win32/WMI API:** binárka obsahuje běžná API pro čtení HW a procesů (např. `CreateToolhelp32Snapshot`, `Process32First`, `NtQuerySystemInformation`, `GetSystemFirmwareTable`, `GetAdaptersAddresses`, WMI) a při startu se dotazuje WGC IPC příkazem `GetHardwareId`.
* **Žádný kernel anti-cheat:** na PC není instalován žádný kernelový ovladač třetích stran (žádný EAC/Vanguard), žádná Windows služba ani naplánovaná úloha od Wargamingu.

### F) Externí komunikace nainstalovaných modů (mimo Wargaming)
* Některé populární mody (např. PMOD, statistiky v garáži) se připojují na `static.modxvm.com` (očekávané hodnoty WN8).
* Další mody obsahují aktualizační/odkazovací URL (`aslain.com`, `github.com`, `gitlab.com`, `wgmods.net`).

---

## 2. Procesy běžící na pozadí při hraní

| Proces | Počet | Umístění | Role |
|---|---:|---|---|
| `WorldOfTanks.exe` | 1 | `<WotDir>\win64\` | Herní klient (BigWorld + Python). |
| `WargamingErrorMonitor.exe` | 1 | `<WotDir>\win64\` | CAT crash/telemetry monitor hry (`--enable_self_crash_personal_data`). |
| `cef_browser_process.exe` | 1 | `<WotDir>\win64\` | Vestavěný Chromium 109 (Obchod, Klany, Eventy). |
| `cef_subprocess.exe` | 1+ | `<WotDir>\win64\` | Síťový/renderer proces herního CEF (DoH + GA4/Clarity). |
| `wgc.exe` | 1 | `<WgcDir>\` | Launcher WGC (běží na pozadí, telemetrie, P2P port 6881). |
| `WargamingErrorMonitor.exe` | 1 | `<WgcDir>\` | Druhá instance CAT monitoru pro WGC. |
| `wgc_renderer_host.exe` | 5 | `<WgcDir>\dlls\` | Vestavěný Chromium 92 pro UI WGC (reklamní pixely). |

**Windows Firewall (výchozí stav po instalaci hry):**
Instalátor vytváří **8 příchozích (`Inbound Allow`)** pravidel (TCP/UDP na všech portech) — 4× pro `wgc.exe` (kvůli P2P/BitTorrent) a 4× pro `WorldOfTanks.exe`. Pro běžné hraní nejsou příchozí pravidla potřeba.

---

## 3. Kompletní přehled domén a IP adres

### Tabulka A — Čistá telemetrie Wargaming (blokováno v `hosts` i vhodné do AdGuard DNS)

| Doména | Účel | Bezpečné blokovat? |
|---|---|---|
| `cat.wargaming.net` | Crash & error monitor (`WargamingErrorMonitor.exe`, `monitor_online`) | Ano |
| `wgusst-wgceu.wargaming.net` | Hlavní telemetrický sběr WGC (`StatsEventSender`, vč. `wgc_pc_info_v1`) | Ano |
| `wgusstipv6-wgceu.wargaming.net` | IPv6 varianta sběru telemetrie WGC | Ano |
| `cm-eu.wargaming.net` | Campaign / cookie matching | Ano |
| `collect.wargaming.net` | Obecný sběr telemetrie | Ano |
| `cspreport.wargaming.net` | CSP violation reporting | Ano |

### Tabulka B — Trackery třetích stran prokázané v CEF (WoT + WGC)

> Nástroj `WoT_AntiSpy` tyto domény **nepřidává do lokálního `hosts`**, aby neovlivnil běžné fungování jiných aplikací na PC. Ideální místo pro jejich blokování je **AdGuard Home / AdGuard DNS**.

| Poskytovatel | Domény | Kde se vyskytly |
|---|---|---|
| Google Tag Manager & GA4 | `www.googletagmanager.com`, `www.google-analytics.com`, `region1.google-analytics.com`, `region1.analytics.google.com` | WoT CEF + WGC CEF |
| Microsoft Clarity | `scripts.clarity.ms`, `c.clarity.ms`, `www.clarity.ms` | WoT CEF + WGC CEF |
| Google Ads / DoubleClick | `ad.doubleclick.net`, `googleads.g.doubleclick.net`, `static.doubleclick.net`, `stats.g.doubleclick.net`, `adservice.google.com`, `pagead2.googlesyndication.com` | WoT CEF + WGC CEF |
| TikTok Analytics | `analytics.tiktok.com`, `analytics-ipv6.tiktokw.us` | WGC CEF |
| Meta / Facebook Pixel | `connect.facebook.net` *(příp. `www.facebook.com`, pokud FB nepoužíváte)* | WGC CEF |
| Microsoft Bing UET | `bat.bing.com`, `bat.bing.net`, `c.bing.com` | WGC CEF |
| Taboola | `cdn.taboola.com`, `pips.taboola.com`, `trc-events.taboola.com` | WGC CEF |
| Yahoo Japan | `s.yimg.jp` | WGC CEF |
| OneTrust geolokace | `geolocation.onetrust.com` | WGC CEF |

### Tabulka C — Volitelné promo / bannery WGC

Blokováním zmizí reklamní dlaždice a promo obrázky uvnitř WGC; aktualizace hry zůstanou funkční.

| Doména | Účel |
|---|---|
| `wguscs-wgceu.wargaming.net` | Obsah showcase/reklam ve WGC |
| `wguscs-woteu.wargaming.net` | Promo obsah karty WoT ve WGC |
| `chubapi.wgprod.net` | Content Hub API pro promo karty ve WGC |
| `content-wg.gcdn.co` | Promo obrázky a notifikace |
| `marketing-assets.gcdn.co` | Marketingová grafika |
| `wows-marketing-assets.wgcdn.co` | Marketingová grafika (WoWS promo ve WGC) |
| `infodeswidgets.wgcdn.co` | Promo widgety |
| `catoolwebdav-net-cdn.gcdn.co` | Statické ikony/SVG pro Content Hub |

### Tabulka D — DNS-over-HTTPS (DoH) domény a IP adresy

Použito ve Windows Firewallu **výhradně pro procesy WoT/WGC CEF**, aby Chromium nemohlo obcházet `hosts` a váš DNS server.

| Typ | Hodnoty |
|---|---|
| Domény | `dns.google`, `chrome.cloudflare-dns.com`, `doh.opendns.com` |
| IPv4 | `8.8.8.8`, `8.8.4.4`, `1.1.1.1`, `1.0.0.1`, `208.67.222.222`, `208.67.220.220`, `162.159.61.3`, `172.64.41.3` (chrome.cloudflare-dns.com), `146.112.41.2` (doh.opendns.com) |
| IPv6 | `2001:4860:4860::8888`, `2001:4860:4860::8844`, `2606:4700:4700::1111`, `2606:4700:4700::1001`, `2a06:98c1:52::3`, `2803:f800:53::3`, `2620:119:fc::2` |
| Porty | TCP a UDP `443`, `853` |

> **Ověřeno v praxi:** při systémovém DNS `1.1.1.1` se vestavěný Chromium nepřipojuje na `1.1.1.1:443`, ale na `chrome.cloudflare-dns.com` (`162.159.61.3`, `172.64.41.3`). Proto jsou v seznamu i tyto adresy. Pokud nastavíte systémové DNS na AdGuard DNS, Chromium případně použije DoH od AdGuardu se stejným filtrováním.

> **Proč neblokovat CDN IP adresy (Cloudflare, Google, GCore)?** Tyto IP rozsahy sdílejí tisíce legitimních webů a samotný herní obchod. Proto třetí strany a promo obsah blokujte **vždy podle domény** v AdGuard DNS, nikoli podle IP adresy CDN.

### Tabulka E — Esenciální domény (NEBLOKOVAT!)

| Doména / služba | Důvod |
|---|---|
| `login.p1.worldoftanks.eu` – `login.p5.worldoftanks.eu` | Přihlášení a herní servery |
| `woteu*.login.wargaming.net` | CNAME pro přihlášení na herní clustery |
| `woteu*.xmpp.wargaming.net` (TCP `5222`) | Chat, přátelé, čety |
| `wgcg-eu.wargaming.net` | Klany, mise, whitelist a webové API klienta |
| `wargaming.net` | Autentizace a správa účtu |
| `wgcps.wargaming.net` | Základní konfigurační a auth API pro WGC |
| `wgus-woteu.wargaming.net` | Aktualizace a patch řetězec WoT |
| `wguswgc-wgcct.wargaming.net`, `wguswgc-eu.wargaming.net` | Aktualizace samotného WGC |
| `dl-wot-gc.wargaming.net`, `wds.wargaming.net` | Stahování patchů a manifestů |
| `wot-shop-eu.wgcdn.co`, `ingameshop.worldoftanks.eu` | Herní obchod |
| `wgsh-woteu.wargaming.net`, `wgsh-woteu-static.wgcdn.co` | Herní overlay / obchodní webové UI |
| `webbrg.worldoftanks.eu`, `webbrg-eu.wgcdn.co` | Eventy / promo videa uvnitř hry |
| `static.modxvm.com` | Aktualizace WN8 dat pro nainstalované mody |

---

## 4. Připravený blocklist pro AdGuard Home / AdGuard DNS

Zkopírujte požadované sekce do **Filtry → Vlastní pravidla filtrování** (Custom filtering rules):

```adblock
! === 1. Wargaming - cista telemetrie (bezpecne pro hrani i patche) ===
||cat.wargaming.net^
||wgusst-wgceu.wargaming.net^
||wgusstipv6-wgceu.wargaming.net^
||cm-eu.wargaming.net^
||collect.wargaming.net^
||cspreport.wargaming.net^

! === 2. Trackery tretich stran prokazane v CEF (WoT + WGC) ===
||www.googletagmanager.com^
||www.google-analytics.com^
||region1.google-analytics.com^
||region1.analytics.google.com^
||scripts.clarity.ms^
||c.clarity.ms^
||www.clarity.ms^
||ad.doubleclick.net^
||googleads.g.doubleclick.net^
||static.doubleclick.net^
||stats.g.doubleclick.net^
||adservice.google.com^
||pagead2.googlesyndication.com^
||analytics.tiktok.com^
||analytics-ipv6.tiktokw.us^
||connect.facebook.net^
||bat.bing.com^
||bat.bing.net^
||c.bing.com^
||cdn.taboola.com^
||pips.taboola.com^
||trc-events.taboola.com^
||s.yimg.jp^
||geolocation.onetrust.com^

! === 3. Volitelne - promo a bannery ve WGC (odkomentujte, pokud chcete) ===
! ||wguscs-wgceu.wargaming.net^
! ||wguscs-woteu.wargaming.net^
! ||chubapi.wgprod.net^
! ||content-wg.gcdn.co^
! ||marketing-assets.gcdn.co^
! ||wows-marketing-assets.wgcdn.co^
! ||infodeswidgets.wgcdn.co^
! ||catoolwebdav-net-cdn.gcdn.co^
```

---

## 5. Doporučení pro účet a běžné hraní

1. **Hrajte přímo přes `WorldOfTanks.exe` bez běžícího WGC:** okamžitě odstraní 7 procesů na pozadí (`wgc.exe`, 5× `wgc_renderer_host.exe`, druhou instanci `WargamingErrorMonitor.exe`), kompletní `wgc_pc_info_v1` telemetrii i všechny TikTok/Meta/Taboola/Bing pixely. WGC otevírejte jen pro aktualizaci hry.
2. **Nastavení soukromí přímo na účtu Wargaming:** po přihlášení na portál `wargaming.net` → *Správa účtu → Správa odběrů* vypněte marketingové/partnerské komunikace a v patičce webu upravte preference cookies (OneTrust).
3. **Co nelze bezpečně blokovat:** telemetrii jdoucí přímo šifrovaným herním protokolem (`WorldOfTanks.exe` → herní servery) a integrity/Fair Play kontroly. Neupravujte soubory hry (`WorldOfTanks.exe`, `scripts.pkg`, `monitor_client_impl.dll`), aby nedošlo k porušení EULA.
