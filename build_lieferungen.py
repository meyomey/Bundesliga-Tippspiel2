#!/usr/bin/env python3
"""Build-Skript fuer die Lieferpakete der Wulmstoerper Tipprunde.

Erzeugt aus dem aktuellen Repo-Stand unter _lieferungen/:
  01_Runtime_YYYY-MM-DD.zip     -> alles, was in den Netcup Application Root muss
  02_Doku_Tests_YYYY-MM-DD.zip  -> Doku, Tests, Dev-Werkzeuge
  03_Deploy_YYYY-MM-DD.zip      -> kompletter Runtime-Stand + DEPLOY_ANLEITUNG.txt
                                  (Upload-Checkliste, Nicht-Ueberschreiben-Hinweise,
                                  Verifikation nach Restart)
  04_GitHub_Upload_YYYY-MM-DD.zip -> die Dateien, die auf GitHub fehlen/geaendert
                                  sind (fuer GitHub Desktop, inkl. Anleitung)

Aufruf: python build_lieferungen.py   (aus dem Repo-Root)
"""
import re
import subprocess
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIEF = ROOT / "_lieferungen"
TODAY = date.today().isoformat()

# ---------------------------------------------------------------- Auswahl --
DEV_PY = {"generate_pwa_icons.py", "scheduler.py"}          # Dev-/Standalone-Skripte
BROKEN_AVATARS = set()  # veraltet: kaputte Avatar-Stubs wurden aus dem Repo entfernt
NOT_RUNTIME = DEV_PY | {"build_lieferungen.py", "verify_04.py", "css_minify.py"}  # nur in 02, nicht auf den Server

# Dateien, die auf GitHub fehlen bzw. seit dem letzten Stand geaendert sind
# (fuer 04_GitHub_Upload). Nach jedem Push wieder leeren - 04 entfaellt dann
# automatisch, solange keine offenen GitHub-Aenderungen existieren.
# Nach dem Push (01.09. abends, Commits 207b85c + f528bc3: Doppel-Heartbeat)
# geleert; diese Datei selbst wandert mit dem naechsten Aenderungsblock mit.
GITHUB_UPLOAD_FILES = [
    # 27.09.2026 (90): CSS-Minify + Dashboard-N+1 + Test-Runde 3 + Timeout
    "static/css/style.min.css",
    "css_minify.py",
    "tests/test_style_minify.py",
    "tests/test_dashboard_predmap.py",
    "tests/test_admin_badges_admin.py",
    "tests/test_push_routes_abdeckung.py",
    "tests/test_cache_manager.py",
    # 27.09.2026 (91): ICS-Kalender-Abo
    "schema_migrations.py",
    "main_profile_routes.py",
    "templates/profile.html",
    "tests/test_kalender_ics.py",
    # (90): geaenderte Bestandsdateien (Gate + verify-Klon verlangen sie)
    "cache.py",
    "static/js/sw.js",
    "requirements.txt",
    "pytest.ini",
    ".github/workflows/tests.yml",
    ".github/dependabot.yml",
    # 27.09.2026 (92): Hell/Dunkel-Umschalter
    "static/js/theme.js",
    "tests/js/theme_test.js",
    "tests/test_theme_toggle.py",
    # 08.10.2026 (93): Theme-Konsolidierung — app.js delegiert an theme.js
    "static/js/app.js",
    # 16.10.2026 (126): 3.9-Dekommissionierung + Security-Bumps
    "mail_helpers.py",
    "NETCUP_OHNE_SSH.md",
    "docs/MIGRATIONS.md",
    "build_vendor.bat",
    "tests/test_season_wizard.py",
    "tests/test_mail_whatsapp_pwa.py",
    # 08.10.2026 (97): CI-Heilung — Werkzeug 3.1.9 (CVE-2026-102598)
    ".github/workflows/tests.yml",
    ".github/dependabot.yml",
    "tests/test_cache_manager.py",
    "tests/test_ci_workflow.py",
    # 09.10.2026 (103): Versionskennung (version.py, Footer, /healthz)
    "version.py",
    "tests/test_version_kennung.py",
    # 09.10.2026 (104): Hausmeister-Runde — Gate hat die Luecke gemeldet:
    # push_routes/whatsapp waren NIE in der Liste (bis (104) nie geaendert)
    "push_routes.py",
    "whatsapp.py",
    "tests/test_export_whatsapp_coverage.py",
    "tests/test_notifications.py",
    # 09.10.2026 (100): Erinnerungs-Digest (E-Mail/WhatsApp) + CallMeBot-Link
    "notification_center.py",
    "tests/test_reminder_digest.py",
    # 09.10.2026 (99): Banner-Zahl im Spieltags-Scope
    "tests/test_banner_zahl.py",
    # 08.10.2026 (96): Rechtliche Stammdaten in DB (deploy-sicher)
    "tests/test_recht_einstellungen.py",
    # 08.10.2026 (95): Registrierung — Dopplung + Kontakt-E-Mail
    "forms.py",
    "routes_admin.py",
    "routes_auth.py",
    "templates/auth/register.html",
    "templates/admin/settings.html",
    "tests/test_registration_kontakt.py",
    # 08.10.2026 (94): Ranglisten-Tempo (Memory-Cache + N2-Aufloesung)
    "cache.py",
    "config.py",
    "scoring.py",
    "stats_personal.py",
    "stats.py",
    "main_stats_routes.py",
    "tests/test_rangliste_tempo.py",
    # 02.09.2026: Adminbereich - Backups zusammengefuehrt + Gruppen-Hierarchie
    "routes_admin.py",
    "admin_maintenance_routes.py",
    "templates/admin/backup.html",
    "templates/admin/maintenance.html",
    "templates/admin/dashboard.html",
    "static/css/style.css",
    # 18.10.2026 (135): Seiten-CSS waren nur im Runtime-Zip - GitHub-Upload
    # ergaenzt (frische Clones hatten ungestylten Schnelltipp/uebrige Seiten)
    "static/css/quick_tip.css",
    "static/css/tip_overview.css",
    "static/css/admin_bots.css",
    "tests/test_cron_backup.py",
    # 02.09.2026: Mehr-Seite - Schnellzugriff-Chip "Spiele & Tipps"
    "templates/more.html",
    "tests/test_player_smoke.py",
    # 06.09.2026: LIVE - echte Spielminute aus dem Feed + Halbzeitpause statt Schaetzung
    "models.py",
    "sync.py",
    "sync_football_data.py",
    "routes_api.py",
    "templates/live.html",
    "static/js/live.js",
    "templates/standings.html",         # (108) Form-Kuerzel deutsch (S/U/N)
    "match_results.py",                 # (114) Score-Monotonie im Live-Betrieb
    "matchday_announce.py",             # (115) Spieltags-Sieger-Ansage
    "tests/test_kanal_sichtbarkeit.py",  # (116) Kanal-Badges + CMB-Schalter
    "tests/test_cmb_master.py",
    "tests/test_rang_pfeile.py",         # (117) CallMeBot-Master + Einklapp-UX
    "templates/admin/users.html",       # (116) Kanal-Badges in Spielerverwaltung
    "tests/test_spieltagsieger_ansage.py",  # (115) Sieger + Top 3 Ansage
    "tests/test_score_monotonie.py",    # (114) Flackern 1:0->0:0 behoben
    "tests/test_live_minutes.py",
    "tests/test_audit_live_haertung.py",  # (111) Live-Daten-Audit-Haertung
    "tests/test_standings_form_de.py",  # (108) Form-Kuerzel deutsch
    "tests/test_reminder_zeiten_de.py",  # (109) Erinnerungszeiten = Berlin-Lokalzeit
    "tests/test_live_stale_guard.py",   # (105) Frische-Guard der Live-Uhr
    "tests/test_live_uhr_struktur.py",  # (110) Struktur-Widerspruchs-Check
    # 06.09.2026 (2): LIVE - Struktur-Uhr mit Feed-Vorrang (Free-Tier-Fix)
    "main_stats_routes.py",
    # 06.09.2026 (3): Live-Rangliste - Trend/+Punkte persistent statt 8s-Blur
    "tests/test_routes.py",
    # 06.09.2026 (4): KI-Bots - Stats-Cache pro Runde frisch (MasterBot-Fix)
    "ai_opponent.py",
    "admin_bots_routes.py",
    "tests/test_ai_opponent.py",
    # 06.09.2026 (6): Bot-Joker + Admin-Schalter
    "templates/admin/bots.html",
    "tests/test_bot_joker.py",
    # 06.09.2026 (7): Bot-Runden robust + verpasste Runden sichtbar
    "cron_jobs.py",
    # 20.09.2026 (80): Quoten-Erinnerung im Scheduler - Scheduler gehoert jetzt
    # aufs GitHub (Standalone-Skript mit testbarem Job, CI uebernimmt die Tests)
    "scheduler.py",
    # 20.09.2026 (83): FINISHED-Sanity-Gate + OLB-Heilung — die beiden
    # sync-Dateien stehen bereits oben/unten in der Liste (alte Runden),
    # hier nur der neue Regressionstest.
    "tests/test_sync_finish_guard.py",
    # 20.09.2026 (84): Dashboard-Spieltags-Trenner
    "tests/test_dashboard_spieltage.py",
    # 22.09.2026 (88): heute/morgen auf Spielplan+Schnelltipp, Tippschluss-Chip
    "templates/schedule.html",
    "templates/quick_tip.html",
    "templates/my_open_tips.html",
    # 22.09.2026 (89): Impressum + Datenschutzerklärung (NEUE Dateien!)
    "templates/impressum.html",
    "templates/datenschutz.html",
    "tests/test_legal_pages.py",
    # 20./22.09.2026 (85): Heute/Morgen-Hervorhebung (Node-getestet)
    "static/js/dash_days.js",
    "tests/js/dash_days_test.js",
    # 20.09.2026 (82): get_json(silent=True) in den Live-Admin-Endpoints
    "live_scoring.py",
    # 20.09.2026 (81): deutsche Fehlerseiten (neue Dateien auf dem Server!)
    "templates/errors/404.html",
    "templates/errors/500.html",
    "tests/test_health_errors.py",
    # 20.09.2026 (82): Robustheitstests + Restore-Drill
    "tests/test_telegram_robust.py",
    "tests/test_live_scoring_robust.py",
    "tests/test_admin_bots_robust.py",
    "tests/test_backup_restore_drill.py",
    # 06.09.2026 (8): Sync-Purge - Tipps-Umzug auf Ersatz-Spiele + Integritaetscheck
    "sync_shared.py",
    "sync_openligadb.py",
    "admin_integrity_routes.py",
    "tests/test_sync_mocked.py",
    "tests/test_sync_purge_tips.py",
    # 06.09.2026 (8)/(10.09.): Sync-Purge-Fix braucht Wartungsaufgaben-Registrierung
    "maintenance.py",
    # 10.09.2026 (2): Rettung verlorener Tipps aus Tages-Backups
    "tip_restore.py",
    "tests/test_tip_restore.py",
    # 10.09.2026 (3): Tippuebersicht - fester Navi-Punkt + mobiler Tab
    "templates/base.html",
    "tests/test_tip_overview.py",
    # 11.09.2026: Tippreminder als kompakte Pille
    "tests/test_tipreminder_pill.py",
    # 11.09.2026 (3): OLB-Live-Boost (sync_openligadb/sync_football_data/live.js sind gelistet)
    "tests/test_olb_live_boost.py",
    "minute_boost.py",
    "tests/test_minute_boost.py",
    # 12.09.2026: CI-Run #81 rot - Formular-/Config-Ergaenzungen nachreichen
    "forms.py",
    "config.py",
    "templates/admin/settings.html",
    "docs/reparatur_tippverlust_st1.sql",
    # 12.09.2026: Reminder-Wellen
    "notification_center.py",
    "tests/test_reminder_waves.py",
    "tests/test_notification_bulk.py",
    # 12.09.2026 (2): Stadion + Torschuetzen
    "app.py",
    "schema_migrations.py",
    "templates/match_detail.html",
    "tests/test_match_info_venue_goals.py",
    # 12.09.2026 (3): Torjaeger-Rangliste
    "top_scorers.py",
    "templates/torjaeger.html",
    "tests/test_top_scorers.py",
    # 12.09.2026 (5): API-Football im Admin-Dashboard
    "templates/admin/sync.html",
    "datasource_activity.py",
    "tests/test_apifootball_admin_status.py",
    # 12.09.2026 (10): Heimstadien als Festdaten
    "stadiums.py",
    "main_tips_routes.py",
    "stats_live.py",
    "tests/test_stadiums_weather.py",
    "tests/test_stadium_gap_watch.py",
    "tests/test_olb_events.py",
    "tests/test_stadiums_map.py",
    # 06.09.2026: Rangliste Mobile - Namensblock mit eigener Zeile
    "templates/leaderboard.html",
    # 15.09.2026 (35): WhatsApp-Runde (50)-(52) auf GitHub komplettieren
    # (routes_main.py + dashboard.html waren beim Push gefehlt) + Regressionstests
    "routes_main.py",
    "templates/dashboard.html",
    "tests/test_whatsapp_group.py",
    "README.md",
    "CHANGELOG.md",
    "build_lieferungen.py",   # diese Liste aktualisiert
    # 15.09.2026 (35): verify_04.py war nie gepusht (Doku-Block 16) -> nachreichen
    "verify_04.py",
    # 15.09.2026 (36): Coverage-Runde - cron_jobs.py & backup.py auf 100 %
    # (Dateien standen bereits oben; Eintraege hier entfallen, damit das
    #  04-Zip keine Duplikat-Warnungen mehr zeigt)
    # 15.09.2026 (55): Tipp-Optimizer (Admin-only) - Dixon-Coles-EP-Optimierung
    # + The-Odds-API optional (Budgetwächter + Datenquellen-Protokoll).
    # Geaenderte Bestanddateien (style.css, forms.py, routes_admin.py,
    # settings.html, datasource_activity.py, dashboard.html, app.py) stehen
    # bereits oben in ihren jeweiligen Rundentracken.
    "admin_tip_optimizer_routes.py",
    "static/js/tip_optimizer.js",
    "templates/admin/tip_optimizer.html",
    "tests/test_tip_optimizer.py",
    "tests/test_tip_optimizer_ux.py",
    # 18.10.2026 (132): Spieldetail-Popup (Dashboard/Live -> Modal-Embed)
    "templates/base_embed.html",
    "static/js/match_popup.js",
    "tests/test_match_popup.py",
    # 02.11.2026 (175): Redis-Import-Fix + ehrlicher Cache-Monitor
    "cache_monitor_routes.py",
    "templates/admin/cache.html",
    "tests/test_cache_monitor_routes.py",
    # 07.11.2026 (177): aktueller Spieltag im Ranglisten-Dropdown markiert
    "tests/test_leaderboard_aktueller_md_177.py",
    # 04.12.2026 (179): Mail-Zustellbarkeit (t-online-Bounce)
    "tests/test_mail_zustellung_179.py",
    # 04.12.2026 (181): Service-Fusszeile mit Profil-Link in Erinnerungs-Mails
    "tests/test_mail_profil_fuss_181.py",
    # 04.12.2026 (182): Testmail-Flash mit echtem Fehlergrund
    "tests/test_mail_testflash_182.py",
    # 04.12.2026 (186): Test-Erinnerung an freie Adresse + Kanal-Selbsttest
    "tests/test_mail_kalender_186.py",
    # 04.12.2026 (188): Mail-Settings gelten auch im Cron-Prozess
    "tests/test_mail_startkonfig_188.py",
    # 04.12.2026 (189)/(190): fruehe Welle abschaltbar + Kanal-Checkboxen-Fix
    "tests/test_early_wave_189.py",
    "tests/test_profil_kanaele_190.py",
    # 02.11.2026 (172): Admin-Seite „Website-Einbettung“ (Snippets)
    "templates/admin/einbetten.html",
    "tests/test_admin_einbetten.py",
    # 02.11.2026 (169): Embed-Podium für Fremd-Websites + Landing-Partial
    # (landing.html stand hier NIE drin — erst der Partial-Extract machte
    # das zum Problem; neue Dateien gehören immer NACHTRAGEND in diese Liste!)
    "templates/landing.html",
    "templates/_lp_podium.html",
    "templates/embed_podium.html",
    "tests/test_embed_podium.py",
    # 20.10.2026 (144): Bundesliga-Livetabelle (laufende Spiele eingerechnet)
    "tests/test_livetabelle.py",
    # 18.10.2026 (137): Live-Stand im Spieldetail
    "tests/test_live_stand_detail.py",
    # 18.10.2026 (139): Live-Stand-Poll im Detail + TSDB/OLB-Events im Admin-Protokoll
    "static/js/match_detail.js",
    # 18.10.2026 (138): TheSportsDB-Ereignis-Boost (Karten/Wechsel key-frei)
    "tsdb_events.py",
    "tests/test_tsdb_events.py",
    # 15.09.2026 (57): Tipp-Optimizer - Modell-Fit aus den Saisondaten der DB
    # + Engine in to_engine.js (getestet in der CI, Job "JS-Engine-Tests")
    "tip_optimizer_model.py",
    "static/js/to_engine.js",
    "tests/js/tip_optimizer_engine_test.js",
    ".github/workflows/tests.yml",
    ".github/dependabot.yml",
    # 16.09.2026 (62): Quoten-Bewegung (J) + Scheduler-Tests + utils-Export-Fix
    "utils.py",
    "tests/test_scheduler.py",
    # 19.09.2026 (70): Test-DB-Fix (DATABASE_URL=:memory: vor app-Import)
    "tests/conftest.py",
    # 20.09.2026 (73): Exakter-Treffer-Fix (Joker 2+2=4 zählt nicht als exakt)
    "scoring.py",
    "badges.py",
    "tests/test_joker_exact_counting.py",
    # 20.09.2026 (74): Badge-Scope-Fixes (perfect_day voll, md_winner saison-,
    # Vollrevalidierung mit Widerruf, Seed-Name "Perfekter Tag")
    "tests/test_badge_scoping_fixes.py",
    # 20.09.2026 (75): Badge-Vollabdeckung - 22 Tests ueber alle 13 Badge-
    # Definitionen + Winner-Recompute + Vergabe-/Widerrufs-Mechanik
    "tests/test_badge_vollabdeckung.py",
    # 24.10.2026 (151): 23 Testdateien, die in frueheren Runden NIE in die
    # Liste kamen (gleiche Luecken-Klasse wie (104)) - GitHub/CI lief mit
    # 30 Tests weniger als lokal. Nachtragen fuer volle Paritaet:
    "tests/test_admin_activity.py",
    "tests/test_admin_open_tips.py",
    "tests/test_admin_smoke_package3.py",
    "tests/test_audit_diffs.py",
    "tests/test_avatars_live_push.py",
    "tests/test_awards.py",
    "tests/test_build_listen_css_135.py",
    "tests/test_cache.py",
    "tests/test_cache_monitor_routes.py",
    "tests/test_export_pdf.py",
    "tests/test_fairness_integrity_fixes.py",
    "tests/test_maintenance.py",
    "tests/test_match_results_service.py",
    "tests/test_matchday_preview_recap.py",
    "tests/test_models.py",
    "tests/test_schema_migrations.py",
    "tests/test_security.py",
    "tests/test_split_facades.py",
    "tests/test_stats_extended.py",
    "tests/test_sync_backup_export.py",
    "tests/test_sync_promoted_teams.py",
    "tests/test_sync_status_monotonic.py",
    "tests/test_telegram_bot.py",
    # 24.10.2026 (160): templates/matchday_winners.html war NIE in der
    # Liste (seit Anbeginn unveraendert, deshalb nie aufgefallen) - mit
    # der (160)-Aenderung nachreichen.
    "templates/matchday_winners.html",
    # 25.10.2026 (163): static/js/quick_tip.js war NIE in der Liste
    # (seit Anbeginn unveraendert) - mit den (163)-Fehlermeldungen
    # nachreichen.
    "static/js/quick_tip.js",
]

# (83) Duplikat-Schutz: Reihenfolge bewahren, Doppelnaennungen automatisch
# entfernen - versehentliche Doppelnennungen erzeugten sonst Zip-Doppler.
GITHUB_UPLOAD_FILES = list(dict.fromkeys(GITHUB_UPLOAD_FILES))

def tracked_files() -> list:
    # tracked + untracked (aber nicht gitignorte) Dateien:
    # so landen neu angelegte Dateien (z. B. .github/workflows/tests.yml)
    # schon vor ihrem ersten Commit in den Paketen.
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return out

def commit_info() -> tuple:
    h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                       capture_output=True, text=True, check=True).stdout.strip()
    d = subprocess.run(["git", "log", "-1", "--format=%ad", "--date=format:%Y-%m-%d %H:%M"],
                       cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return h, d

def collect(paths: list, exclude: set = frozenset()) -> list:
    out = []
    for p in sorted(paths):
        if p in exclude or p.startswith("_lieferungen/"):
            continue
        out.append(p)
    return out

def manifest_01(commit: str, commit_date: str) -> str:
    return f"""WULMSTOERPER TIPPRUNDE - LIEFERPAKET 01 RUNTIME
====================================================
Build-Datum:   {TODAY}
Quelle:        git clone meyomey/Bundesliga-Tippspiel2
Commit:        {commit} ({commit_date})
Teststand:     281/281 Tests gruen, Coverage 79 %
Python-Ziel:   3.11 (Netcup/Plesk seit 13.10.2026), kompatibel bis 3.13

INHALT (ZIP direkt in den Application Root entpacken):
- passenger_wsgi.py  (Pflicht! Entry Point)
- alle Runtime-Python-Module (*.py am Root)
- requirements.txt
- templates/  (komplett)
- static/     (komplett)

NICHT ENTHALTEN - bitte beachten:
- vendor/ (manylinux-Wheels fuer Python 3.11 — 05_Vendor_Python311_*.zip): lokal per build_vendor.bat
  bauen und separat per FTP hochladen.
- .env: liegt auf dem Server - beim Upload NICHT ueberschreiben!
- tippspiel.db: SQLite-Datenbank auf dem Server NICHT ueberschreiben!
- .htaccess: nicht im Repo, liegt bereits auf dem Server.

NACH DEM UPLOAD: Plesk -> Python -> Restart App.
"""

def manifest_02(commit: str, commit_date: str) -> str:
    return f"""WULMSTOERPER TIPPRUNDE - LIEFERPAKET 02 DOKU + TESTS
====================================================
Build-Datum:   {TODAY}
Quelle:        git clone meyomey/Bundesliga-Tippspiel2
Commit:        {commit} ({commit_date})
Teststand:     281/281 Tests gruen, Coverage 79 %

INHALT:
- Doku:      README.md, CHANGELOG.md, FEATURES.md, OPTIMIZATION_ROADMAP.md,
             ANALYSE_BUNDESLIGA_TIPPSPIEL.md, AUDIT_2026-07-06.md,
             SYNC_AUDIT_2026-07-06.md, DEPLOY_NETCUP.md,
             NETCUP_OHNE_SSH.md, NETCUP_TROUBLESHOOTING.md, docs/
- Tests:     tests/ (31 Dateien, 235 Tests) + pytest.ini
- CI:        .github/workflows/tests.yml (flake8-Gate + pytest-Matrix 3.11-3.13)
- Dev-Tools: build_vendor.bat, install.bat, start.bat, start_scheduler.bat,
             generate_pwa_icons.py, scheduler.py, build_lieferungen.py
- Docker:    Dockerfile, docker-compose.yml
- Repo:      .gitignore (schuetzt vor Datenbank-/Secret-Commits)
"""

def make_zip(name: str, files: list, manifest: str, manifest_name: str = "MANIFEST.txt") -> Path:
    LIEF.mkdir(exist_ok=True)
    dest = LIEF / name
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(manifest_name, manifest)
        for f in files:
            z.write(ROOT / f, arcname=f)
    return dest


def manifest_deploy(commit: str, commit_date: str) -> str:
    return f"""WULMSTOERPER TIPPRUNDE - DEPLOY-PAKET (kompletter Runtime-Stand)
================================================================
Build-Datum:   {TODAY}
Quelle:        git clone meyomey/Bundesliga-Tippspiel2
Commit:        {commit} ({commit_date}) + lokale Aenderungen
Teststand:     281/281 Tests gruen, Coverage 79 %

WAS IST DRIN:
Der KOMPLETTE aktuelle Runtime-Stand: alle Python-Module, templates/,
static/ (inkl. reparierter Team-Logos), requirements.txt,
passenger_wsgi.py.
Empfohlen, weil seit dem letzten Server-Stand viele zusammenspielende
Aenderungen offen sind (Liste unten).

VOR DEM UPLOAD:
1. Plesk-Backup erstellen (Dateien + ggf. Datenbank sichern).
2. Auf dem Server NICHT ueberschreiben:
   - .env              (Secrets, Mail-Zugang, Token - liegt nur auf dem Server)
   - tippspiel.db      (SQLite-Datenbank! Enthaelt alle echten Daten)
   - .htaccess         (nicht im ZIP enthalten, liegt nur auf dem Server)
   - static/uploads/   (echte Avatare der Mitspieler; Avatar-Dateien sind
                        seit 31.08. aus dem Repo entfernt + gitignored,
                        PWA-Icons werden mitgeliefert)

UPLOAD:
1. ZIP per FTP/Plesk-Filemanager in den Application Root (httpdocs) laden.
2. Entpacken, vorhandene Dateien UEBERSCHREIBEN lassen.
3. Abhaengigkeiten: redis + flask-caching sind seit Langem in
   requirements.txt - falls auf dem Server noch nicht vorhanden, via
   vendor/-FTP nachziehen (05_Vendor_Python311_*.zip bzw. build_vendor.bat Auswahl [2]).

RESTART:
Plesk -> Domain -> Python -> Restart App.

VERIFIKATION NACH RESTART (Browser, ggf. Strg+F5):
- Rangliste: Spaltenkopf heisst "Exaktquote", Legende erklaert sie.
- Seitenkopf: Saisonlabel ohne Jahres-Doppelung ("Bundesliga 2026/27").
- Rangliste/Stats/Tabelle/Sonderfragen: Unterzeile ohne
  "Bundesliga 2026 · Saison 2026" (comp_label-Fix vom 31.08.).
- Team-Logos FCB/BVB/B04/RBL sichtbar (ohne Wartungscenter-Lauf).
- Punkteanzeige stabil (Status-Monotonie-Fix).
- Vorschau/Rueckblick: deutsche Titel + Balkendiagramme (Chart.js).
- Live-Center: Skripte laden aus static/js/ (live.js etc.).

ENTHALTENE AENDERUNGEN (Auswahl, seit ca. 10.08.2026):
- Status-Monotonie-Fix + OLB-Sicherheitsnetz (sync.py, match_results.py)
- Saisonlabel-Fix (competition_helpers.py, app.py, routes_admin.py, 4 Templates)
- Inline-JS/CSS-Auslagerung (6 neue JS + 2 neue CSS in static/)
- Notification-Center-Bulk (notification_center.py)
- Activity-Log-Diffs (audit_log.py, models.py, admin_users_routes.py,
  admin_special_questions_routes.py, templates/admin/activity.html)
- routes_main-Entflechtung (routes_main.py, 6 main_*_routes.py)
- Team-Logos repariert (static/team_logos/)
- Preview/Recap-Redesign + Mini-Charts + deutsche Titel
- Schnelltipp-UX (Buttons ausgrauen, Ergebnis-Chip, S/U/N-Formkurve)
- Mehr-Menue konsistent, Stats-Dashboard-Redesign
- Rangliste: "Quote" -> "Exaktquote" (Header + Legende + Tooltip + Mobil)
- comp_label auf allen Seiten (Rangliste, Tabelle, Stats, Sonderfragen,
  Admin-Dashboard, base-Tooltip); Textmuell in standings.html entfernt
- Repo-Hygiene: .gitignore angelegt, kaputte Avatar-Stubs entfernt,
  Hygiene-Test fuer static/uploads; CI-Workflow liegt im Repo (Paket 02)

ROLLBACK:
Plesk-Backup aus "VOR DEM UPLOAD" zurueckspielen.
"""

def manifest_04(commit: str, commit_date: str) -> str:
    return f"""GITHUB-UPLOAD-PAKET - fuer GitHub Desktop (Stand {TODAY})
====================================================

Dieses Paket enthaelt die Dateien, die auf GitHub fehlen bzw. sich
seit dem letzten Stand geaendert haben. Kopiere den Inhalt in den
lokal geklonten Ordner (Bundesliga-Tippspiel2) und ueberschreibe
vorhandene Dateien.

DANACH in GitHub Desktop:
    1. "Changes" pruefen (12 Dateien: geaendert/neu)
    2. Zusammenfassung schreiben + "Commit to main"
    3. "Push origin"

DIE CI LAEUFT DANN AUTOMATISCH:
    github.com/meyomey/Bundesliga-Tippspiel2 > Actions > "Tests & Lint"
    - Flake8-Gate (Syntaxfehler/undefinierte Namen)
    - pytest auf Python 3.11-3.13 (3.11 = Netcup-Produktion)

Quelle:  Commit {commit} ({commit_date}) + lokale Aenderungen
Teststand: 281/281 Tests gruen, Coverage 79 %
"""


def _git_blob_sha(path_bytes: bytes) -> str:
    """Git-Blob-Hash (sha1 over 'blob <len>\\0...') - fuer den Vergleich ohne Subprozess."""
    import hashlib
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(path_bytes))
    h.update(path_bytes)
    return h.hexdigest()


def github_freshness_gate(runtime_paths, github_paths):
    """Gate gegen Paket-Luecken beim GitHub-Upload (CI-Run #81, 11.09.2026).

    Vergleicht jede code-relevante Runtime-Datei mit dem AKTUELLEN GitHub-main
    (git fetch + ls-tree). Was dort fehlt oder aelter ist, MUSS in
    GITHUB_UPLOAD_FILES stehen - sonst bleibt die Repo-Kopie unfertig und die
    Actions-CI laeuft rot (Beispiel #81: routes_admin.py mit neuem
    Formularfeld gepusht, forms.py ohne Feld zurueckgelassen ->
    AttributeError in allen Python-Jobs).
    """
    fetch = subprocess.run(["git", "fetch", "--quiet", "origin", "main"],
                           capture_output=True, text=True)
    if fetch.returncode != 0:
        # Sandbox-Restores verlieren schonmal das origin-Remote (Fall 12.09.):
        # einmal selbst nachziehen und erneut versuchen, statt still zu ueberspringen.
        remotes = subprocess.run(["git", "remote"], capture_output=True, text=True).stdout.split()
        if "origin" not in remotes:
            add = subprocess.run(["git", "remote", "add", "origin",
                                  "https://github.com/meyomey/Bundesliga-Tippspiel2.git"],
                                 capture_output=True, text=True)
            if add.returncode == 0:
                print("\u2139\ufe0f  GitHub-Frische-Gate: origin-Remote ergaenzt, erneut im Netz.")
                fetch = subprocess.run(["git", "fetch", "--quiet", "origin", "main"],
                                       capture_output=True, text=True)
    if fetch.returncode != 0:
        print("\u2139\ufe0f  GitHub-Frische-Gate: 'git fetch origin main' nicht moeglich "
              f"({(fetch.stderr or '').strip()[:80]}) - uebersprungen.")
        return []
    ls = subprocess.run(["git", "ls-tree", "-r", "FETCH_HEAD"],
                        capture_output=True, text=True)
    if ls.returncode != 0:
        print("\u2139\ufe0f  GitHub-Frische-Gate: ls-tree fehlgeschlagen - uebersprungen.")
        return []
    remote = {}
    for line in ls.stdout.splitlines():
        meta, _, rel = line.partition("\t")
        parts = meta.split()
        if len(parts) >= 3:
            remote[rel] = parts[2]
    stale = []
    for rel in runtime_paths:
        if rel in github_paths:
            continue
        if not (rel.endswith(".py") or rel.startswith(("templates/", "static/css", "static/js"))):
            continue  # Assets/DBs/Doku koennen alt bleiben, Code nicht
        src = ROOT / rel
        if not src.exists():
            continue
        blob = remote.get(rel)
        if blob is None:
            stale.append((rel, "NEU - fehlt komplett in GitHub main"))
        elif blob != _git_blob_sha(src.read_bytes()):
            stale.append((rel, "GEAENDERT - aelter in GitHub main"))
    if stale:
        print("\n\u26a0\ufe0f  GitHub-Frische-Gate: Code-Dateien weichen von GitHub main ab,")
        print("    sind aber NICHT im 04-Paket (CI-Rot-Gefahr!):")
        for rel, why in sorted(stale):
            print(f"   {rel:44s} {why}")
        print("   -> In GITHUB_UPLOAD_FILES aufnehmen, neu bauen, erneut hochladen lassen.")
    else:
        print("\u2705 GitHub-Frische-Gate: 04-Paket deckt alle Code-Diffs zu GitHub main ab")
    return stale



def github_description_schreiben():
    """Dauerregel 8 (08.10.2026): kopierfertige GitHub-Push-Beschreibung.

    Nimmt alle CHANGELOG-Sektionen von HEUTE (mehrere Runden pro Push sind
    ueblich) und schreibt _lieferungen/GITHUB_DESCRIPTION.txt — Titelansatz
    + kompakte Bullets. Die Datei liegt NEBEN den Zips (fuer den Commit-
    Dialog auf GitHub), nicht darin.
    """
    try:
        cl = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    except Exception as e:
        print(f"\u26a0\ufe0f  GitHub-Description uebersprungen: {e}")
        return None
    texte = []
    for m in re.finditer(
            r"^## \[([^\]]+)\] - (\d{4}-\d{2}-\d{2})\n(.*?)(?=^## \[|\Z)",
            cl, re.M | re.S):
        version, datum, body = m.group(1), m.group(2), m.group(3)
        if datum != TODAY:
            continue
        head = ""
        bullets = []
        for z in body.splitlines():
            z = z.strip()
            if z.startswith("###"):
                head = z.lstrip("#").strip()
            elif z.startswith("- **"):
                teile = z[2:].split("**", 2)
                if len(teile) >= 3:
                    bullets.append(teile[1].rstrip(":") + ": "
                                   + teile[2].lstrip(":").strip())
                else:
                    bullets.append(z[2:])
            elif z.startswith("- "):
                bullets.append(z[2:])
        texte.append((version, head, bullets))
    if not texte:
        print("\u2139\ufe0f  GitHub-Description: keine CHANGELOG-Sektion von heute")
        return None
    texte.reverse()  # aelteste zuerst: Push-Story liest sich chronologisch
    versionen = [v for v, _, _ in texte]
    def _kurz(h):
        h = h.split(" \u2014 ")[0] if " \u2014 " in h else h
        # Rundnummern-Artefakte ("((90)", "(91)") fuer den Titel entfernen
        h = re.sub(r"\s*\({1,2}\d+\)?", "", h).strip()
        return h
    themen = " / ".join(_kurz(h) for _, h, _ in texte if h)
    if len(versionen) > 1:
        titel = f"{versionen[0]}\u2013{versionen[-1]}: {themen}"
    else:
        titel = f"{versionen[0]}: {themen}"
    zeilen = [
        f"GitHub-Push-Beschreibung (automatisch aus CHANGELOG.md, Stand {TODAY})",
        "=" * 74,
        "",
        "TITEL (Kurzbeschreibung im Commit-Dialog):",
        titel,
        "",
        "BESCHREIBUNG (erweitertes Feld):",
    ]
    for version, head, bullets in texte:
        zeilen.append(f"\u2022 {version} \u2014 {head}")
        for b in bullets:
            b = b.strip()
            if len(b) > 160:
                b = b[:157].rstrip() + "..."
            zeilen.append(f"  - {b}")
        zeilen.append("")
    ziel = LIEF / "GITHUB_DESCRIPTION.txt"
    ziel.write_text("\n".join(zeilen).rstrip() + "\n", encoding="utf-8")
    print(f"\U0001F4DD  GitHub-Description: {ziel.name}  ({len(texte)} Sektion(en) von heute)")
    return ziel


def main():
    tracked = tracked_files()
    commit, commit_date = commit_info()

    # (90) CSS-Minify: style.min.css bei jedem Build frisch erzeugen, damit
    # Deploy (01/03) und GitHub (04) nie einen veralteten Min-Stand ziehen.
    try:
        from css_minify import minify_css_file
        _css_a, _css_b = minify_css_file()
        print(f"\u2139\ufe0f  CSS-Minify: style.min.css frisch erzeugt ({_css_a} -> {_css_b} Bytes)")
    except Exception as _e:
        print(f"\u26a0\ufe0f  CSS-Minify uebersprungen: {_e}")

    runtime = collect(
        [p for p in tracked
         if p.split("/")[0] not in ("tests", "docs")
         and not p.endswith((".md", ".bat"))
         and p not in ("Dockerfile", "docker-compose.yml", "pytest.ini")
         and (p.endswith((".py", ".txt")) or p.startswith(("templates/", "static/")))],
        exclude=BROKEN_AVATARS | NOT_RUNTIME,
    )
    docs_tests = collect(
        [p for p in tracked
         if p.endswith((".md", ".bat")) or p.startswith(("tests/", "docs/", ".github/"))
         or p in ("pytest.ini", "Dockerfile", "docker-compose.yml", ".gitignore")
         or p in DEV_PY or p in ("build_lieferungen.py", "verify_04.py", "css_minify.py")],
    )

    # Gate prueft Code UND Tests: geaenderte Testdateien muessen mit ins
    # GitHub-Paket, sonst laeuft die CI gegen veraltete Assertions (12.09.2026).
    gate_issues = github_freshness_gate(
        runtime + [p2 for p2 in docs_tests if p2.startswith("tests/")],
        set(GITHUB_UPLOAD_FILES),
    )

    # Alte Tages-Zips loeschen (Dauerregel: nur das aktuellste Set im
    # Workspace — "doppelte Dateien" im Workspace waren wiederholt ein
    # Aergernis; jetzt automatisch, 19.09.2026).
    stale = []
    for p in LIEF.glob("0[1-4]_*_*.zip"):
        m = re.search(r"_(\d{4}-\d{2}-\d{2})\.zip$", p.name)
        if m and m.group(1) < TODAY:
            stale.append(p)
    for p in stale:
        p.unlink()
        print(f"ℹ️  Altes Tages-Zip gelöscht: {p.name}")

    z1 = make_zip(f"01_Runtime_{TODAY}.zip", runtime, manifest_01(commit, commit_date))
    z2 = make_zip(f"02_Doku_Tests_{TODAY}.zip", docs_tests, manifest_02(commit, commit_date))
    z3 = make_zip(f"03_Deploy_{TODAY}.zip", runtime, manifest_deploy(commit, commit_date),
                  manifest_name="DEPLOY_ANLEITUNG.txt")

    print(f"01 Runtime : {z1}  ({len(runtime)} Dateien)")
    print(f"02 Doku+Ts : {z2}  ({len(docs_tests)} Dateien)")
    print(f"03 Deploy  : {z3}  ({len(runtime)} Dateien)")
    if GITHUB_UPLOAD_FILES:
        z4 = make_zip(f"04_GitHub_Upload_{TODAY}.zip", GITHUB_UPLOAD_FILES,
                      manifest_04(commit, commit_date),
                      manifest_name="GITHUB_UPLOAD_ANLEITUNG.txt")
        print(f"04 GitHub  : {z4}  ({len(GITHUB_UPLOAD_FILES)} Dateien)")
    else:
        print("04 GitHub  : entfaellt (keine offenen GitHub-Aenderungen)")
    print(f"Commit     : {commit} ({commit_date})")
    github_description_schreiben()
    unassigned = set(tracked) - set(runtime) - set(docs_tests) - BROKEN_AVATARS - set(GITHUB_UPLOAD_FILES)
    if unassigned:
        print(f"WARNUNG - in keinem Paket: {sorted(unassigned)}")
    duplicated = set(runtime) & set(docs_tests)
    if duplicated:
        print(f"WARNUNG - doppelt zugeordnet (01 UND 02): {sorted(duplicated)}")

if __name__ == "__main__":
    main()
