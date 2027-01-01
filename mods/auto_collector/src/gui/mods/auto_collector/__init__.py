# -*- coding: utf-8 -*-
"""Shared constants and default configuration (Single Source of Truth)."""

from __future__ import unicode_literals

MOD_ID = str('nosmall.auto_collector')
try:
    from ._build_meta import MOD_VERSION
except ImportError:
    MOD_VERSION = str('dev')

LOG_PREFIX = str('[AutoCollector]')
CONFIG_PATH = str('mods/configs/nosmall/auto_collector/config.json')
LEGACY_CONFIG_PATH = u'mods/configs/nosmall/auto_collector/config.json'
CONFIG_SUBPATH = (u'mods', u'nosmall', u'auto_collector', u'config.json')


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

ACTION_PREFIX = str('ac:')
ACTION_COLLECT_ALL = str('ac:collect:all')
ACTION_COLLECT_PREFIX = str('ac:collect:')
ACTION_DISMISS = str('ac:dismiss')

NOTIFICATION_ENTITY_ID = 91042001

VALID_MODES = ('auto', 'notify', 'off')
VALID_LANGUAGES = ('auto', 'cs', 'en')

DEFAULT_COLLECTOR_MODES = {
    'clan_supply': 'auto',
    'pet_synergy': 'auto',
    'pet_event': 'auto',
    'crew_post_progression': 'auto',
    'ho_resources': 'auto',
    'ho_piggy_bank': 'auto',
    'ho_sacks': 'auto',
    'ho_friends': 'auto',
    'ho_gift_machine': 'off',
    'advent_calendar': 'auto',
    'grinch_progression': 'auto',
}

DEFAULT_REMINDERS = {
    'battle_pass_choice': True,
    'seniority_awards': True,
    'ho_gift_machine': True,
    'personal_missions': True,
    'depot_offers': True,
    'pet_bonus_unset': True,
}

COLLECTOR_GROUPS = (
    ('permanent', ('clan_supply', 'pet_synergy', 'pet_event', 'crew_post_progression')),
    ('holiday_ops', ('ho_resources', 'ho_piggy_bank', 'ho_sacks', 'ho_friends', 'ho_gift_machine')),
    ('seasonal', ('advent_calendar', 'grinch_progression')),
)

DEFAULT_CONFIG = {
    '_comments': {
        '_info': (
            'Konfigurace modu Auto Collector (při použití volitelného ModsSettingsAPI '
            'lze měnit živě ve hře, jinak po ruční úpravě restartuj hru). '
            'Soubor žije v %APPDATA%\\Wargaming.net\\WorldOfTanks\\mods\\nosmall\\auto_collector\\config.json '
            'mimo složku mods/ hry a přežije smazání/reinstalaci modů i patche '
            '(při prvním spuštění se automaticky přenese ze staré cesty mods/configs/nosmall/auto_collector/config.json).'
        ),
        'enabled': 'Hlavní vypínač celého modu (true = zapnuto, false = vypnuto).',
        'language': 'Jazyk zpráv: "auto" (dle klienta WoT: cs -> CZ, jinak EN), "cs", nebo "en".',
        'initial_delay_sec': 'Zpoždění před kontrolou odměn po načtení garáže (0.5 až 30.0 s).',
        'step_delay_sec': 'Pauza mezi jednotlivými serverovými požadavky (0.5 až 15.0 s).',
        'friend_step_delay_sec': 'Pauza po sběru u přítele před návratem/dalším přítelem (0.5 až 15.0 s).',
        'error_cooldown_sec': 'Minimální pauza po chybě stejného sběrače proti spamu (30 až 3600 s).',
        'notify_on_startup': 'Zobrazit 1 decentní stavovou kartu po přihlášení (sloučenou s prvním sběrem) (true/false).',
        'startup_show_inactive': 'Zobrazovat ve startovací kartě i neaktivní / mimo-sezónní sběrače (true/false).',
        'notify_on_auto_collect': 'Poslat jednu souhrnnou zprávu po automatickém sběru po bitvě (true/false).',
        'notify_interactive': 'Zobrazovat interaktivní kartu s tlačítky pro režim "notify" (true/false).',
        'notify_reminders': 'Hlavní vypínač čistě informativních připomínek na odměny s ručním výběrem (true/false).',
        'ho_sacks_only_level1': (
            'Pokud true, sběrač ho_sacks otevírá jen základní pytle úrovně 1 (hoSackLevel1). '
            'Úrovně 1–5 jsou pytle od psa za denní mise podle jeho vylepšení (mod nikdy nic nekupuje '
            'ani neotevírá Velké magické krabičky). Běžně nech false.'
        ),
        'debug_log': 'Podrobné diagnostické logování do game.log (true/false; běžně nech false).',
        'collectors': {
            '_info': (
                'Režimy: "auto" = sebrat automaticky v garáži, '
                '"notify" = notifikace s tlačítky v Notifikačním centru, '
                '"off" = zcela vypnuto.'
            ),
            'clan_supply': 'Klan — vyzvednutí hotových odměn z Mise turnusu (bez nákupu etap).',
            'pet_synergy': 'Pes/Mazlíček — pouze denní první klik synergie (žádná změna bonusu).',
            'pet_event': (
                'Pes/Mazlíček — vyzvednutí aktivní bezplatné události/dárku psa '
                '(kredity/zálohy + body synergie, bez volby hráče).'
            ),
            'crew_post_progression': (
                'Post-progrese posádky — vyzvednutí bezplatného univerzálního výcvikového manuálu '
                'po naplnění přebytečných XP posádky.'
            ),
            'ho_resources': 'Holiday Ops — denní sběr surovin ze saní/rolby.',
            'ho_piggy_bank': 'Holiday Ops — výběr hotových odměn z Měšce (Piggy Bank).',
            'ho_sacks': (
                'Holiday Ops — otevření již vlastněných bezplatných pytlů (SackLootBox hoSack). '
                'NIKDY nekupuje pytle ani neotevírá Velké magické krabičky.'
            ),
            'ho_friends': (
                'Holiday Ops — sběr zdrojů u nejlepších přátel (dočasně přepne hangár '
                'a po sběru se vrátí do tvého hangáru).'
            ),
            'ho_gift_machine': (
                'Holiday Ops — automatické protočení již vlastněných žetonů v dárkovém '
                'automatu. Výchozí "off", aby neutrácel žetony těm, kdo si je šetří; '
                'NIKDY žetony nekupuje.'
            ),
            'advent_calendar': 'Adventní kalendář — POUZE bezplatná dnešní/včerejší okénka (ne placená).',
            'grinch_progression': (
                'Zimní nájezd (Grinch Progression) — vyzvednutí odemčených bezplatných kroků postupu.'
            ),
        },
        'reminders': {
            '_info': (
                'Pouze informativní připomínky (read-only). '
                'NIKDY neklikají, neutrácejí měny ani nevybírají odměny za hráče.'
            ),
            'battle_pass_choice': 'Upozorní na nevybrané odměny s volbou v Battle Passu.',
            'seniority_awards': 'Upozorní na nevyzvednutou Zaslouženou odměnu, výběr tanku nebo nevyužité žetony.',
            'ho_gift_machine': (
                'Upozorní na nevyužité žetony do dárkového automatu Holiday Ops '
                '(automaticky se potlačí, pokud collectors.ho_gift_machine není "off").'
            ),
            'personal_missions': 'Upozorní na dokončené Osobní mise čekající na ruční vyzvednutí / výběr členky posádky.',
            'depot_offers': 'Upozorní na nevyzvednuté nabídky / zásilky s výběrem odměny ve Skladu.',
            'pet_bonus_unset': 'Upozorní, pokud máš odemčeného psa s dostupným bonusem, ale žádný denní bonus není vybraný.',
        },
    },
    'enabled': True,
    'language': 'auto',
    'initial_delay_sec': 2.5,
    'step_delay_sec': 1.0,
    'friend_step_delay_sec': 1.5,
    'error_cooldown_sec': 300.0,
    'notify_on_startup': True,
    'startup_show_inactive': True,
    'notify_on_auto_collect': True,
    'notify_interactive': True,
    'notify_reminders': True,
    'ho_sacks_only_level1': False,
    'debug_log': False,
    'collectors': dict(DEFAULT_COLLECTOR_MODES),
    'reminders': dict(DEFAULT_REMINDERS),
}

MIN_INITIAL_DELAY_SEC = 0.5
MAX_INITIAL_DELAY_SEC = 30.0
MIN_STEP_DELAY_SEC = 0.5
MAX_STEP_DELAY_SEC = 15.0
MIN_ERROR_COOLDOWN_SEC = 30.0
MAX_ERROR_COOLDOWN_SEC = 3600.0
NORMAL_TASK_TIMEOUT_SEC = 15.0
FRIENDS_TASK_TIMEOUT_SEC = 60.0
MAX_DYNAMIC_COLLECT_TIMEOUT_SEC = 600.0
COIN_UPDATE_DEBOUNCE_SEC = 2.0
SETTINGS_RESCAN_DELAY_SEC = 0.3
MAX_BUTTON_WIDTH = 220
