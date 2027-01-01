# -*- coding: utf-8 -*-
"""Shared constants and default configuration (Single Source of Truth)."""

from __future__ import unicode_literals

MOD_ID = str('nosmall.platoon_quick_ready')
try:
    from ._build_meta import MOD_VERSION
except ImportError:
    MOD_VERSION = str('dev')
LOG_PREFIX = str('[PlatoonQuickReady]')
CONFIG_PATH = str('mods/configs/nosmall/platoon_quick_ready/config.json')
LEGACY_CONFIG_PATH = u'mods/configs/nosmall/platoon_quick_ready/config.json'
CONFIG_SUBPATH = (u'mods', u'nosmall', u'platoon_quick_ready', u'config.json')


def safe_log(message):
    """Print log lines as UTF-8 bytes so Python 2.7 never raises UnicodeEncodeError."""
    if isinstance(message, unicode):
        safe_msg = message.encode('utf-8', 'replace')
    elif isinstance(message, str):
        safe_msg = message
    else:
        try:
            safe_msg = str(message)
        except Exception:
            safe_msg = repr(message)
    print(str('%s %s') % (LOG_PREFIX, safe_msg))

DEFAULT_CONFIG = {
    '_comments': {
        '_info': (
            'Konfigurace modu Platoon Quick Ready (při použití volitelného ModsSettingsAPI '
            'lze měnit živě ve hře, jinak po ruční úpravě restartuj hru). '
            'Soubor žije v %APPDATA%\\Wargaming.net\\WorldOfTanks\\mods\\nosmall\\platoon_quick_ready\\config.json '
            'mimo složku mods/ hry a přežije smazání/reinstalaci modů i patche '
            '(při prvním spuštění se automaticky přenese ze staré cesty mods/configs/nosmall/platoon_quick_ready/config.json).'
        ),
        'enabled': 'Hlavní vypínač celého modu (true = zapnuto, false = vypnuto).',
        'debug_log': 'Podrobné diagnostické logování do game.log (true/false; běžně nech false).',
        'auto_open_window': {
            '_info': 'Varianta B: automatické otevírání okna čety v garáži.',
            'enabled': 'Zapnutí automatického otevírání okna čety (true/false).',
            'after_battle': 'Otevřít okno čety po návratu z bitvy do garáže (true/false).',
            'on_lobby_enter': 'Otevřít okno čety i při prvním vstupu do garáže po startu hry (true/false).',
            'only_when_not_ready': 'true = otevírat jen pokud ještě nejsi Připraven; false = vždy.',
            'only_when_commander': 'true = výchozí, otevírat jen když jsi velitel čety (člen má nativní horní tlačítko); false = i jako člen.',
            'delay_seconds': 'Zpoždění před prvním pokusem o otevření po načtení garáže (0.0 až 10.0 s).',
            'retry_delay_seconds': 'Interval mezi opakovanými pokusy při synchronizaci čety (0.1 až 5.0 s).',
            'max_retries': 'Maximální počet opakovaných pokusů (0 až 20).',
        },
        'hotkey': {
            '_info': 'Varianta C: klávesová zkratka v garáži pro stav Připraven/Nepřipraven.',
            'enabled': 'Zapnutí klávesové zkratky (true/false).',
            'combo': (
                'Kombinace kláves (např. "ALT+Q", "F8", "CTRL+SHIFT+R"; prázdné "" vypne). '
                'Pozn.: ALT+R může odchytávat NVIDIA/AMD Overlay; na CZ klávesnici používej '
                'levý Alt (pravý AltGr = CTRL+ALT mod nespustí).'
            ),
            'only_set_ready': (
                'false = výchozí přepínání Připraven <-> Nepřipraven; '
                'true = zkratka pouze nastaví Připraven (nechtěným stiskem stav nezruší).'
            ),
            'skip_ammo_check': 'false = zachovat kontrolu munice hry; true = přeskočit kontrolu munice.',
        },
        'smart_battle_button': {
            '_info': (
                'Varianta A: chytré horní tlačítko BITVA! v garáži. Když je tlačítko '
                'zašedlé kvůli nepřipravenosti v četě (a tvůj tank je validní), zobrazí se '
                'jako aktivní Připraven! a klik tě označí jako připraveného. Pokud může '
                'velitel rovnou do bitvy, zůstane nativní červené BITVA!.'
            ),
            'enabled': 'Zapnutí Varianty A (výchozí false; true = aktivovat).',
            'one_click_battle': 'true = pokud jsi velitel a všichni kolegové už jsou připraveni, 1 klik nastaví Připraven a po potvrzení serveru spustí bitvu (výchozí false).',
            'require_all_ready': 'true = pokud jsi velitel připraven, ale kolega ještě ne, tlačítko BITVA! zůstane zašedlé s tooltipem (výchozí false).',
            'skip_ammo_check': 'false = zachovat kontrolu munice hry; true = přeskočit kontrolu munice.',
        },
    },
    'enabled': True,
    'debug_log': False,
    'auto_open_window': {
        'enabled': True,
        'after_battle': True,
        'on_lobby_enter': False,
        'only_when_not_ready': True,
        'only_when_commander': True,
        'delay_seconds': 0.8,
        'retry_delay_seconds': 0.5,
        'max_retries': 6,
    },
    'hotkey': {
        'enabled': True,
        'combo': 'ALT+Q',
        'only_set_ready': False,
        'skip_ammo_check': False,
    },
    'smart_battle_button': {
        'enabled': False,
        'one_click_battle': False,
        'require_all_ready': False,
        'skip_ammo_check': False,
    },
}

MIN_DELAY_SECONDS = 0.0
MAX_DELAY_SECONDS = 10.0
MIN_RETRY_DELAY_SECONDS = 0.1
MAX_RETRY_DELAY_SECONDS = 5.0
MIN_MAX_RETRIES = 0
MAX_MAX_RETRIES = 20
