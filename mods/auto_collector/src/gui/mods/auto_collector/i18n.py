# -*- coding: utf-8 -*-
"""Minimal zero-dependency CZ/EN localization for Auto Collector."""

from __future__ import unicode_literals

SUPPORTED_LANGUAGES = ('cs', 'en')
VALID_LANGUAGE_SETTINGS = ('auto', 'cs', 'en')
DEFAULT_LANGUAGE = 'en'

STRINGS = {
    'cs': {
        'label.advent_calendar': u'Adventní kalendář',
        'label.ho_resources': u'Zdroje',
        'label.ho_piggy_bank': u'Měšec',
        'label.clan_supply': u'Klan (Turnus)',
        'label.pet_synergy': u'Pes (synergie)',
        'label.pet_event': u'Pes (událost)',
        'label.ho_friends': u'Přátelé',
        'label.ho_gift_machine': u'Dárkový automat',
        'label.crew_post_progression': u'Posádka (manuál)',
        'label.grinch_progression': u'Zimní nájezd',
        'label.ho_sacks': u'Pytle zdarma',

        'group.permanent': u'Stálé',
        'group.holiday_ops': u'Holiday Ops',
        'group.seasonal': u'Sezónní akce',

        'tree.clan_supply': u'Klan (Turnus)',
        'tree.pet_synergy': u'Pes (synergie)',
        'tree.pet_event': u'Pes (událost)',
        'tree.crew_post_progression': u'Posádka (manuál)',
        'tree.ho_resources': u'Zdroje',
        'tree.ho_piggy_bank': u'Měšec',
        'tree.ho_sacks': u'Pytle zdarma',
        'tree.ho_friends': u'Přátelé',
        'tree.ho_gift_machine': u'Dárkový automat',
        'tree.advent_calendar': u'Adventní kalendář',
        'tree.grinch_progression': u'Zimní nájezd',

        'header.startup': u'Auto Collector v{version}',
        'header.auto': u'Auto Collector — automatický sběr',
        'header.manual': u'Auto Collector',
        'header.interactive': u'Auto Collector — dostupné odměny',
        'header.reminders': u'Auto Collector — ruční výběr',

        'status.auto': u'automat',
        'status.notify': u'na klik',
        'status.inactive': u'neaktivní',
        'status.disabled': u'vypnuto',

        'reminders.intro': u'Ruční výběr',
        'reminder.battle_pass_choice': u'Battle Pass — odměny ({count})',
        'reminder.seniority_unclaimed': u'Zasloužená odměna — balíček',
        'reminder.seniority_vehicles': u'Zasloužená odměna — výběr tanku',
        'reminder.seniority_coins': u'Zasloužená odměna — žetony ({count})',
        'reminder.ho_gift_machine': u'Dárkový automat — žetony ({count})',
        'reminder.personal_missions': u'Osobní mise — odměny ({count})',
        'reminder.depot_offers': u'Sklad — nabídky ({count})',
        'reminder.pet_bonus_unset': u'Pes — vyber denní bonus',

        'ui.mod_title': u'nosmall — Auto Collector',
        'ui.section_collectors': u'Sběrače odměn (od stálých po sezónní)',
        'ui.section_col_left': u'Sběrače — Stálé a sezónní',
        'ui.section_col_right': u'Sběrače — Holiday Ops',
        'ui.section_notifications': u'Oznámení a akce',
        'ui.section_reminders': u'Připomínky k ručnímu výběru (read-only)',
        'ui.mode_auto': u'Automat',
        'ui.mode_notify': u'Na klik',
        'ui.mode_off': u'Vypnuto',
        'ui.btn_scan_now': u'Zkontrolovat teď',
        'ui.opt_notify_on_startup': u'Startovací karta po přihlášení',
        'ui.opt_startup_show_inactive': u'Zobrazovat neaktivní akce',
        'ui.opt_notify_on_auto_collect': u'Souhrn po automatickém sběru',
        'ui.opt_notify_interactive': u'Interaktivní karta (režim Na klik)',
        'ui.opt_ho_sacks_only_level1': u'Pytle: pouze základní (úroveň 1)',
        'ui.opt_notify_reminders': u'Zapnout připomínky ručního výběru',
        'ui.opt_debug_log': u'Podrobné logování (debug)',
        'ui.rem_battle_pass_choice': u'Battle Pass — nevybrané odměny',
        'ui.rem_seniority_awards': u'Zasloužená odměna',
        'ui.rem_ho_gift_machine': u'Holiday Ops — dárkový automat',
        'ui.rem_personal_missions': u'Osobní mise (ruční vyzvednutí)',
        'ui.rem_depot_offers': u'Sklad — nabídky a zásilky',
        'ui.rem_pet_bonus_unset': u'Pes — nevybraný denní bonus',

        'ui.tip.mode_help': u'Automat = sebere samo v garáži. Na klik = zobrazí kartu s tlačítkem. Vypnuto = ignoruje.',
        'ui.tip.clan_supply': u'Vyzvedne hotové odměny z Mise turnusu v klanu. Nikdy nekupuje etapy.',
        'ui.tip.pet_synergy': u'Pouze denní první klik synergie psa. Nikdy nemění vybraný bonus.',
        'ui.tip.pet_event': u'Vyzvedne bezplatnou událost/dárek psa po bitvách (kredity/zálohy + body synergie, bez volby hráče).',
        'ui.tip.crew_post_progression': u'Vyzvedne 1 bezplatný univerzální manuál po naplnění XP posádky.',
        'ui.tip.ho_resources': u'Denní sběr surovin ze saní/rolby v Holiday Ops.',
        'ui.tip.ho_piggy_bank': u'Výběr hotových odměn z Měšce (Piggy Bank) v Holiday Ops.',
        'ui.tip.ho_sacks': u'Otevírá JEN již vlastněné bezplatné pytle (hoSack). Nikdy nekupuje pytle ani neotevírá Velké magické krabičky.',
        'ui.tip.ho_friends': u'Navštíví hangáry nejlepších přátel, sebere zdroje a vždy se vrátí do tvého hangáru.',
        'ui.tip.ho_gift_machine': u'Výchozí Vypnuto, ať se neutrácí žetony těm, kdo si je šetří. Po zapnutí protočí JEN již vlastněné žetony ihned po zisku v garáži (nikdy nekupuje).',
        'ui.tip.advent_calendar': u'Otevírá pouze bezplatná dnešní/včerejší okénka v aktivní fázi (nikdy placená).',
        'ui.tip.grinch_progression': u'Vyzvedne odemčené bezplatné kroky postupu v Zimním nájezdu.',
        'ui.tip.ho_sacks_only_level1': u'Úrovně 1–5 jsou pytle od psa za denní mise podle jeho vylepšení (mod nikdy nic nekupuje ani neotevírá Velké magické krabičky). Běžně nech vypnuté.',
        'ui.tip.notify_on_startup': u'Po přihlášení zobrazí přehledový strom sběračů sloučený s prvním sběrem.',
        'ui.tip.startup_show_inactive': u'Zobrazí ve startovací kartě i mimo-sezónní či neaktivní položky.',
        'ui.tip.notify_on_auto_collect': u'Po bitvě pošle jednu souhrnnou zprávu, jen pokud se něco sebralo nebo selhalo.',
        'ui.tip.notify_interactive': u'Zobrazí kartu s tlačítky pro sběrače v režimu Na klik.',
        'ui.tip.notify_reminders': u'Hlavní vypínač read-only připomínek. Nikdy neklikají ani neutrácejí za hráče.',
        'ui.tip.rem_battle_pass_choice': u'Pouze upozorní na nevybrané odměny s volbou v Battle Passu.',
        'ui.tip.rem_seniority_awards': u'Pouze upozorní na nevyzvednutou Zaslouženou odměnu, výběr tanku nebo žetony.',
        'ui.tip.rem_ho_gift_machine': u'Pouze upozorní na nevyužité žetony do automatu. Při aktivním sběrači Dárkový automat se sama potlačí.',
        'ui.tip.rem_personal_missions': u'Pouze upozorní na dokončené Osobní mise čekající na ruční vyzvednutí / výběr členky posádky.',
        'ui.tip.rem_depot_offers': u'Pouze upozorní na nevyzvednuté nabídky a zásilky s výběrem odměny ve Skladu.',
        'ui.tip.rem_pet_bonus_unset': u'Pouze upozorní, pokud máš psa s dostupným bonusem, ale žádný denní bonus není aktivní.',
        'ui.tip.debug_log': u'Zapne podrobné logování do game.log pro diagnostiku.',

        'summary.collected': u'Sebráno',
        'summary.failed': u'Nepodařilo se',
        'summary.default_error': u'chyba požadavku',
        'manual.nothing_found': u'Vše vybráno — žádné nové odměny.',

        'btn.collect_inline': u'[Sebrat]',
        'btn.collect': u'Sebrat',
        'btn.collect_count': u'Sebrat ({count})',
        'btn.collect_all': u'Sebrat vše ({count})',
        'btn.collecting': u'Sbírám…',
        'btn.close': u'Zavřít',
        'interactive.busy_note': u'Probíhá sběr odměn, čekej…',

        'err.empty_response': u'prázdná odpověď',
        'err.unknown': u'chyba',
        'err.timeout': u'časový limit',
        'err.web_unavailable': u'WebController není dostupný',
        'err.clan_server': u'chyba klanového serveru (kód {code})',
        'err.resources': u'nepodařilo se sebrat zdroje',
        'err.piggy': u'nepodařilo se vybrat Měšec',
        'err.pet': u'nepodařilo se sebrat synergii',
        'err.pet_event': u'nepodařilo se sebrat událost',
        'err.crew': u'nepodařilo se vyzvednout manuál',
        'err.friends_enter': u'nelze vstoupit ({spa_id})',
        'err.friends_collect': u'selhal sběr ({spa_id})',
        'err.friends_exc': u'chyba ({spa_id}): {err}',
        'err.day_fmt': u'den {day}: {msg}',
        'err.grinch_step': u'kapitola {chapter}/{step}: {msg}',
        'err.sack_open': u'nepodařilo se otevřít pytel: {msg}',
        'err.coin_apply': u'nelze použít žeton ({msg})',

        'detail.advent_free': u'okénka: {days} (zdarma)',
        'detail.ready': u'připraveno k výběru',
        'detail.pet_ready': u'první klik k dispozici',
        'detail.friends_return': u'návrat do hangáru',
        'detail.crew_manual': u'manuál',

        'ok.advent_single': u'Adventní kalendář — den {days}',
        'ok.advent_multi': u'Adventní kalendář — dny {days}',
        'ok.advent_all': u'Adventní kalendář — dny {days}',
        'ok.advent_partial': u'Advent — {days} ok, {err_text}',
        'ok.ho_resources': u'Zdroje — sebráno',
        'ok.ho_piggy_bank': u'Měšec — vybráno ({count})',
        'ok.clan_supply': u'Klan (Turnus) — vybráno ({count})',
        'ok.pet_synergy': u'Pes (synergie) — sebráno',
        'ok.pet_event': u'Pes (událost) — sebráno',
        'ok.ho_friends_all': u'Přátelé — sebráno ({count})',
        'ok.ho_friends_partial': u'Přátelé — {ok} ok, {err_text}',
        'ok.ho_gift_machine_all': u'Dárkový automat — točeno ({count})',
        'ok.ho_gift_machine_partial': u'Automat — {ok} ok, {err_text}',
        'ok.crew_one': u'Posádka — 1 manuál',
        'ok.crew_more': u'Posádka — 1 manuál (zb. {remaining})',
        'ok.grinch_all': u'Zimní nájezd — vybráno ({count})',
        'ok.grinch_partial': u'Zimní nájezd — {ok} ok, {err_text}',
        'ok.ho_sacks_all': u'Pytle zdarma — otevřeno ({count})',
        'ok.ho_sacks_partial': u'Pytle — {ok} ok, {err_text}',
    },
    'en': {
        'label.advent_calendar': u'Advent Calendar',
        'label.ho_resources': u'Resources',
        'label.ho_piggy_bank': u'Piggy Bank',
        'label.clan_supply': u'Clan (Tour)',
        'label.pet_synergy': u'Pet (synergy)',
        'label.pet_event': u'Pet (event)',
        'label.ho_friends': u'Friends',
        'label.ho_gift_machine': u'Gift Machine',
        'label.crew_post_progression': u'Crew (manual)',
        'label.grinch_progression': u'Winter Raid',
        'label.ho_sacks': u'Free sacks',

        'group.permanent': u'Permanent',
        'group.holiday_ops': u'Holiday Ops',
        'group.seasonal': u'Seasonal events',

        'tree.clan_supply': u'Clan (Tour)',
        'tree.pet_synergy': u'Pet (synergy)',
        'tree.pet_event': u'Pet (event)',
        'tree.crew_post_progression': u'Crew (manual)',
        'tree.ho_resources': u'Resources',
        'tree.ho_piggy_bank': u'Piggy Bank',
        'tree.ho_sacks': u'Free sacks',
        'tree.ho_friends': u'Friends',
        'tree.ho_gift_machine': u'Gift Machine',
        'tree.advent_calendar': u'Advent Calendar',
        'tree.grinch_progression': u'Winter Raid',

        'header.startup': u'Auto Collector v{version}',
        'header.auto': u'Auto Collector — auto-collect',
        'header.manual': u'Auto Collector',
        'header.interactive': u'Auto Collector — available rewards',
        'header.reminders': u'Auto Collector — manual claim',

        'status.auto': u'auto',
        'status.notify': u'on click',
        'status.inactive': u'inactive',
        'status.disabled': u'off',

        'reminders.intro': u'Manual claim',
        'reminder.battle_pass_choice': u'Battle Pass — choices ({count})',
        'reminder.seniority_unclaimed': u'Well-Deserved — ready',
        'reminder.seniority_vehicles': u'Well-Deserved — pick tank',
        'reminder.seniority_coins': u'Well-Deserved — tokens ({count})',
        'reminder.ho_gift_machine': u'Gift Machine — tokens ({count})',
        'reminder.personal_missions': u'Personal Missions — claim ({count})',
        'reminder.depot_offers': u'Depot — offers ({count})',
        'reminder.pet_bonus_unset': u'Pet — pick daily bonus',

        'ui.mod_title': u'nosmall — Auto Collector',
        'ui.section_collectors': u'Reward collectors (permanent to seasonal)',
        'ui.section_col_left': u'Collectors — Permanent & seasonal',
        'ui.section_col_right': u'Collectors — Holiday Ops',
        'ui.section_notifications': u'Notifications & actions',
        'ui.section_reminders': u'Manual choice reminders (read-only)',
        'ui.mode_auto': u'Auto',
        'ui.mode_notify': u'On click',
        'ui.mode_off': u'Off',
        'ui.btn_scan_now': u'Check now',
        'ui.opt_notify_on_startup': u'Startup card on login',
        'ui.opt_startup_show_inactive': u'Show inactive events',
        'ui.opt_notify_on_auto_collect': u'Summary after auto-collect',
        'ui.opt_notify_interactive': u'Interactive card (On click mode)',
        'ui.opt_ho_sacks_only_level1': u'Sacks: basic level 1 only',
        'ui.opt_notify_reminders': u'Enable manual-choice reminders',
        'ui.opt_debug_log': u'Verbose debug logging',
        'ui.rem_battle_pass_choice': u'Battle Pass — unclaimed choices',
        'ui.rem_seniority_awards': u'Well-Deserved Reward',
        'ui.rem_ho_gift_machine': u'Holiday Ops — Gift Machine',
        'ui.rem_personal_missions': u'Personal Missions (manual claim)',
        'ui.rem_depot_offers': u'Depot — offers & deliveries',
        'ui.rem_pet_bonus_unset': u'Pet — no active daily bonus',

        'ui.tip.mode_help': u'Auto = claims automatically in garage. On click = shows card with button. Off = disabled.',
        'ui.tip.clan_supply': u'Claims ready Clan Tour of Duty rewards. Never purchases stages.',
        'ui.tip.pet_synergy': u'Claims only daily first-click pet synergy. Never changes active bonus.',
        'ui.tip.pet_event': u'Claims free post-battle pet events/gifts (credits/reserves + synergy points, no player choice).',
        'ui.tip.crew_post_progression': u'Claims 1 free universal training manual when excess crew XP fills up.',
        'ui.tip.ho_resources': u'Daily snowcat/sleigh resource collection in Holiday Ops.',
        'ui.tip.ho_piggy_bank': u'Claims completed Piggy Bank rewards in Holiday Ops.',
        'ui.tip.ho_sacks': u'Opens ONLY already-owned free sacks (hoSack). Never buys sacks or opens Large Magic Boxes.',
        'ui.tip.ho_friends': u'Visits best friends hangars, collects resources, and always returns to your hangar.',
        'ui.tip.ho_gift_machine': u'Off by default to protect saved tokens. When enabled, spins ONLY already-owned tokens immediately on earn/garage load (never buys tokens).',
        'ui.tip.advent_calendar': u'Opens only free today/yesterday doors during active phase (never paid doors).',
        'ui.tip.grinch_progression': u'Claims unlocked free progression steps in Winter Raid.',
        'ui.tip.ho_sacks_only_level1': u'Levels 1–5 are daily Holiday Ops dog sacks based on dog upgrades (the mod never buys sacks or opens Large Magic Boxes). Normally leave unchecked.',
        'ui.tip.notify_on_startup': u'Shows grouped collector status tree on login merged with initial claims.',
        'ui.tip.startup_show_inactive': u'Include off-season or inactive collectors in the startup card.',
        'ui.tip.notify_on_auto_collect': u'Sends one post-battle summary only when something was claimed or failed.',
        'ui.tip.notify_interactive': u'Shows interactive Notification Center card for On click collectors.',
        'ui.tip.notify_reminders': u'Master switch for read-only reminders. Never clicks or spends on your behalf.',
        'ui.tip.rem_battle_pass_choice': u'Only reminds about unclaimed Battle Pass choice rewards.',
        'ui.tip.rem_seniority_awards': u'Only reminds about unclaimed Well-Deserved Reward, vehicle pick, or tokens.',
        'ui.tip.rem_ho_gift_machine': u'Only reminds about unspent Gift Machine tokens. Automatically suppressed when the Gift Machine collector is enabled.',
        'ui.tip.rem_personal_missions': u'Only reminds about completed Personal Missions awaiting manual claim / crew pick.',
        'ui.tip.rem_depot_offers': u'Only reminds about unclaimed Depot offers awaiting manual gift selection.',
        'ui.tip.rem_pet_bonus_unset': u'Only reminds when you own a pet with available bonuses but none is active.',
        'ui.tip.debug_log': u'Enables verbose logging in game.log for troubleshooting.',

        'summary.collected': u'Collected',
        'summary.failed': u'Failed',
        'summary.default_error': u'request failed',
        'manual.nothing_found': u'All caught up — no new rewards.',

        'btn.collect_inline': u'[Collect]',
        'btn.collect': u'Collect',
        'btn.collect_count': u'Collect ({count})',
        'btn.collect_all': u'Collect all ({count})',
        'btn.collecting': u'Collecting…',
        'btn.close': u'Close',
        'interactive.busy_note': u'Collecting rewards, please wait…',

        'err.empty_response': u'empty response',
        'err.unknown': u'error',
        'err.timeout': u'timed out',
        'err.web_unavailable': u'WebController unavailable',
        'err.clan_server': u'clan server error (code {code})',
        'err.resources': u'failed to collect resources',
        'err.piggy': u'failed to claim Piggy Bank',
        'err.pet': u'failed to claim pet synergy',
        'err.pet_event': u'failed to claim pet event',
        'err.crew': u'failed to claim training manual',
        'err.friends_enter': u'cannot enter ({spa_id})',
        'err.friends_collect': u'collect failed ({spa_id})',
        'err.friends_exc': u'error ({spa_id}): {err}',
        'err.day_fmt': u'day {day}: {msg}',
        'err.grinch_step': u'chapter {chapter}/{step}: {msg}',
        'err.sack_open': u'failed to open sack: {msg}',
        'err.coin_apply': u'coin failed ({msg})',

        'detail.advent_free': u'doors: {days} (free)',
        'detail.ready': u'ready to claim',
        'detail.pet_ready': u'first click available',
        'detail.friends_return': u'returns to hangar',
        'detail.crew_manual': u'manual',

        'ok.advent_single': u'Advent Calendar — day {days}',
        'ok.advent_multi': u'Advent Calendar — days {days}',
        'ok.advent_all': u'Advent Calendar — days {days}',
        'ok.advent_partial': u'Advent — {days} ok, {err_text}',
        'ok.ho_resources': u'Resources — collected',
        'ok.ho_piggy_bank': u'Piggy Bank — claimed ({count})',
        'ok.clan_supply': u'Clan (Tour) — claimed ({count})',
        'ok.pet_synergy': u'Pet (synergy) — collected',
        'ok.pet_event': u'Pet (event) — collected',
        'ok.ho_friends_all': u'Friends — collected ({count})',
        'ok.ho_friends_partial': u'Friends — {ok} ok, {err_text}',
        'ok.ho_gift_machine_all': u'Gift Machine — spun ({count})',
        'ok.ho_gift_machine_partial': u'Gift Machine — {ok} ok, {err_text}',
        'ok.crew_one': u'Crew — 1 manual',
        'ok.crew_more': u'Crew — 1 manual ({remaining} left)',
        'ok.grinch_all': u'Winter Raid — claimed ({count})',
        'ok.grinch_partial': u'Winter Raid — {ok} ok, {err_text}',
        'ok.ho_sacks_all': u'Free sacks — opened ({count})',
        'ok.ho_sacks_partial': u'Free sacks — {ok} ok, {err_text}',
    },
}


def resolve_language(config_lang, client_lang_fn=None):
    """Resolve effective language ('cs' or 'en') from config and WoT client locale."""
    if isinstance(config_lang, basestring):
        normalized = str(config_lang).strip().lower()
        if normalized in SUPPORTED_LANGUAGES:
            return normalized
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


def format_error_count(lang, count):
    """Format compact localized error count (Czech pluralization: chyba/chyby/chyb)."""
    try:
        n = max(0, int(count))
    except (TypeError, ValueError):
        n = 0
    lang_key = str(lang).strip().lower() if isinstance(lang, basestring) else DEFAULT_LANGUAGE
    if lang_key == 'cs':
        if n == 1:
            return u'1 chyba'
        if 2 <= n <= 4:
            return u'%d chyby' % n
        return u'%d chyb' % n
    return u'%d err' % n


def tr(lang, key, **kwargs):
    """Look up localized unicode string with fallback to English."""
    lang_key = str(lang).strip().lower() if isinstance(lang, basestring) else DEFAULT_LANGUAGE
    table = STRINGS.get(lang_key, STRINGS[DEFAULT_LANGUAGE])
    template = table.get(key)
    if template is None:
        template = STRINGS[DEFAULT_LANGUAGE].get(key, unicode(key))
    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template
    return template
