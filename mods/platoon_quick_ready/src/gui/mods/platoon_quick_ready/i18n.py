# -*- coding: utf-8 -*-
"""Minimal zero-dependency CZ/EN localization for Platoon Quick Ready UI."""

from __future__ import unicode_literals

SUPPORTED_LANGUAGES = ('cs', 'en')
DEFAULT_LANGUAGE = 'en'

STRINGS = {
    'cs': {
        'ui.mod_title': u'nosmall — Platoon Quick Ready',
        'ui.sec_auto_open': u'Okno čety — automatické otevírání (Varianta B)',
        'ui.sec_hotkey': u'Klávesová zkratka v garáži (Varianta C)',
        'ui.sec_smart_btn': u'Chytré tlačítko BITVA! / Připraven! (Varianta A)',

        'ui.auto_enabled': u'Povolit automatické otevírání okna',
        'ui.auto_after_battle': u'Otevřít po návratu z bitvy',
        'ui.auto_lobby_enter': u'Otevřít i při prvním vstupu do garáže',
        'ui.auto_only_not_ready': u'Pouze když ještě nejsem Připraven',
        'ui.auto_only_commander': u'Pouze když jsem velitel čety',
        'ui.auto_delay_ms': u'Zpoždění otevření',
        'ui.auto_retry_ms': u'Interval opakovaných pokusů',
        'ui.auto_max_retries': u'Max. počet pokusů',

        'ui.hk_enabled': u'Povolit klávesovou zkratku',
        'ui.hk_combo': u'Kombinace kláves',
        'ui.hk_only_ready': u'Pouze nastavit Připraven (neodznačovat)',
        'ui.hk_skip_ammo': u'Přeskočit kontrolu munice (zkratka)',

        'ui.smart_enabled': u'Zapnout chytré horní tlačítko',
        'ui.smart_one_click': u'1-klik do bitvy (když jsou kolegové připraveni)',
        'ui.smart_require_all': u'Blokovat BITVA!, dokud nejsou všichni připraveni',
        'ui.smart_skip_ammo': u'Přeskočit kontrolu munice (tlačítko)',
        'ui.debug_log': u'Podrobné logování (debug)',

        'tip.auto_enabled': u'Automaticky otevře okno čety v garáži podle podmínek níže.',
        'tip.auto_after_battle': u'Otevře okno čety při návratu do garáže po skončení bitvy.',
        'tip.auto_lobby_enter': u'Otevře okno čety i hned po prvním přihlášení do hry.',
        'tip.auto_only_not_ready': u'Zapnuto = okno se otevře jen pokud nejsi Připraven. Vypnuto = vždy.',
        'tip.auto_only_commander': u'Zapnuto = otevírá pouze jako velitel čety.',
        'tip.auto_delay_ms': u'Čas po načtení garáže před prvním pokusem o otevření (0 až 10 000 ms).',
        'tip.auto_retry_ms': u'Pauza mezi pokusy při pomalejší synchronizaci čety (100 až 5 000 ms).',
        'tip.auto_max_retries': u'Kolikrát se má mod pokusit počkat na načtení stavu čety (0 až 20).',
        'tip.hk_enabled': u'Přepíná stav Připraven odkudkoli v garáži i při zavřeném okně čety.',
        'tip.hk_combo': (
            u'Např. "ALT+Q", "F8", "CTRL+SHIFT+R" (prázdné vypne).\n'
            u'Pozn.: ALT+R často odchytává NVIDIA/AMD Overlay; na CZ klávesnici používej '
            u'levý Alt (pravý AltGr = CTRL+ALT mod nespustí).'
        ),
        'tip.hk_only_ready': u'Zapnuto = zkratka jen nastaví Připraven, nechtěný druhý stisk stav nezruší.',
        'tip.hk_skip_ammo': u'Vypnuto = zachová nativní kontrolu munice hry.',
        'tip.smart_enabled': (
            u'Pokud je horní tlačítko zašedlé kvůli nepřipravenosti v četě a tank je validní, '
            u'změní se na aktivní Připraven!. Jakmile můžeš do bitvy, zůstane nativní BITVA!.'
        ),
        'tip.smart_one_click': (
            u'Jako velitel čety: pokud už jsou všichni ostatní členové připraveni, tlačítko zůstane '
            u'BITVA! a jediný klik tě označí jako připraveného a po potvrzení serveru spustí frontu.'
        ),
        'tip.smart_require_all': (
            u'Jako velitel čety: dokud nejsou všichni ostatní členové připraveni, tlačítko BITVA! '
            u'zůstane zašedlé s přehledem, na koho se čeká.'
        ),
        'tip.smart_skip_ammo': u'Vypnuto = zachová nativní kontrolu munice hry.',
        'tip.debug_log': u'Zapne podrobné logování do game.log pro diagnostiku.',
        'tip.btn_wait_header': u'Četa není připravena',
        'tip.btn_wait_body': u'Čeká se na připravenost: %s',
        'tip.btn_wait_body_generic': u'Ne všichni členové čety jsou připraveni do bitvy.',
        'tip.btn_cd_header': u'Připraven! (čekání)',
        'tip.btn_cd_body': u'Počkej chvíli na vypršení 5s prodlevy serveru.',
    },
    'en': {
        'ui.mod_title': u'nosmall — Platoon Quick Ready',
        'ui.sec_auto_open': u'Platoon window — auto-open (Variant B)',
        'ui.sec_hotkey': u'Garage hotkey (Variant C)',
        'ui.sec_smart_btn': u'Smart Battle! / Ready! button (Variant A)',

        'ui.auto_enabled': u'Enable automatic window opening',
        'ui.auto_after_battle': u'Open after returning from battle',
        'ui.auto_lobby_enter': u'Open on initial garage entry',
        'ui.auto_only_not_ready': u'Only when not ready yet',
        'ui.auto_only_commander': u'Only when platoon commander',
        'ui.auto_delay_ms': u'Open delay',
        'ui.auto_retry_ms': u'Retry interval',
        'ui.auto_max_retries': u'Max retries',

        'ui.hk_enabled': u'Enable garage hotkey',
        'ui.hk_combo': u'Key combination',
        'ui.hk_only_ready': u'Only set Ready (never unready)',
        'ui.hk_skip_ammo': u'Skip ammo check (hotkey)',

        'ui.smart_enabled': u'Enable smart header button',
        'ui.smart_one_click': u'1-click battle (when members are ready)',
        'ui.smart_require_all': u'Lock Battle! until all members ready',
        'ui.smart_skip_ammo': u'Skip ammo check (button)',
        'ui.debug_log': u'Verbose debug logging',

        'tip.auto_enabled': u'Automatically opens the platoon window in the garage based on rules below.',
        'tip.auto_after_battle': u'Opens the platoon window after returning to the garage from battle.',
        'tip.auto_lobby_enter': u'Also opens the platoon window on initial login to the garage.',
        'tip.auto_only_not_ready': u'On = open only while Not Ready. Off = always open.',
        'tip.auto_only_commander': u'On = open only when you are the platoon commander.',
        'tip.auto_delay_ms': u'Delay after garage load before the first attempt (0 to 10,000 ms).',
        'tip.auto_retry_ms': u'Delay between retries while platoon state syncs (100 to 5,000 ms).',
        'tip.auto_max_retries': u'Maximum retry attempts waiting for platoon state (0 to 20).',
        'tip.hk_enabled': u'Toggles Ready from anywhere in the garage, even with the platoon window closed.',
        'tip.hk_combo': (
            u'E.g. "ALT+Q", "F8", "CTRL+SHIFT+R" (empty disables).\n'
            u'Note: ALT+R may be captured by NVIDIA/AMD overlays; exact modifier matching '
            u'distinguishes left Alt from AltGr (CTRL+ALT).'
        ),
        'tip.hk_only_ready': u'On = hotkey only sets Ready and never toggles back to Not Ready.',
        'tip.hk_skip_ammo': u'Off = keeps the game native ammo check.',
        'tip.smart_enabled': (
            u'When the top Battle! button is disabled due to unready platoon members and your '
            u'vehicle is valid, turns it into active Ready!. Leaves native Battle! once ready to queue.'
        ),
        'tip.smart_one_click': (
            u'As commander: when all other platoon members are already ready, keeps Battle! active '
            u'and a single click readies you and enters the queue once confirmed.'
        ),
        'tip.smart_require_all': (
            u'As commander: keeps Battle! disabled with a tooltip showing who is not ready yet '
            u'until every platoon member is ready.'
        ),
        'tip.smart_skip_ammo': u'Off = keeps the game native ammo check.',
        'tip.debug_log': u'Enables verbose logging in game.log for troubleshooting.',
        'tip.btn_wait_header': u'Platoon not ready',
        'tip.btn_wait_body': u'Waiting for players to get ready: %s',
        'tip.btn_wait_body_generic': u'Not all platoon members are ready for battle.',
        'tip.btn_cd_header': u'Ready! (cooldown)',
        'tip.btn_cd_body': u'Please wait for the 5s server cooldown to expire.',
    },
}


def resolve_language(client_lang_fn=None):
    """Resolve effective language ('cs' or 'en') from WoT client locale."""
    code = None
    if client_lang_fn is not None:
        try:
            code = client_lang_fn()
        except Exception:
            code = None
    else:
        try:
            from helpers import getClientLanguage
            code = getClientLanguage()
        except Exception:
            code = None
    if isinstance(code, basestring) and str(code).strip().lower().startswith('cs'):
        return 'cs'
    return DEFAULT_LANGUAGE


def tr(lang, key):
    """Look up localized unicode string with fallback to English."""
    lang_key = str(lang).strip().lower() if isinstance(lang, basestring) else DEFAULT_LANGUAGE
    table = STRINGS.get(lang_key, STRINGS[DEFAULT_LANGUAGE])
    value = table.get(key)
    if value is None:
        value = STRINGS[DEFAULT_LANGUAGE].get(key, unicode(key))
    return value
