# -*- coding: utf-8 -*-
"""(181) Service-Fusszeile in Erinnerungs-Mails: Direktlink zur
Benachrichtigungs-Zentrale (/profil#benachrichtigungen) — Nutzer-Wunsch aus
der mail-tester-10/10-Diskussion (kein List-Unsubscribe, aber volle
Selbststeuerung fuer das Mitglied). Drei Mail-Stellen: Einzelerinnerung,
Digest, Test-Reminder."""


def _mk_user(db, name="fussuser"):
    from models import User
    u = User(username=name, email=f"{name}@example.com",
             notify_enabled=True, notify_email=True,
             notify_push=False, notify_telegram=False, notify_whatsapp=False,
             notify_hours_before=24)
    u.set_password("x")
    db.session.add(u)
    return u


def _mk_match(db, competition, teams, hours_ahead):
    from datetime import datetime, timedelta, timezone as tz
    from models import Match
    m = Match(competition_id=competition.id, matchday=7,
              home_team_id=teams[0].id, away_team_id=teams[1].id,
              kickoff=datetime.now(tz.utc) + timedelta(hours=hours_ahead),
              status="scheduled")
    db.session.add(m)
    db.session.flush()
    return m


def test_einzelerinnerung_mit_profil_fuss_181(app, db, competition, teams, monkeypatch):
    from models import User, Match
    from cache import cache as _cache
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, b)) or True)
    u = _mk_user(db)
    db.session.commit()
    m = _mk_match(db, competition, teams, 2)
    db.session.commit()

    from notification_center import send_user_notification
    res = send_user_notification(u, m, channels=("email",),
                                 email_base_url="https://tipp.example")
    assert res["email"] is True and mails
    body = mails[0][1]
    assert "Jetzt tippen:" in body
    assert "https://tipp.example/profil#benachrichtigungen" in body
    assert "Benachrichtigungen anpassen" in body


def test_digest_mit_profil_fuss_181(app, db, competition, teams, monkeypatch):
    from models import User
    from scoring import set_setting
    from cache import cache as _cache
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, b)) or True)
    set_setting("reminders_enabled", True)
    set_setting("reminders_second_wave_enabled", False)
    set_setting("public_base_url", "https://tipp.example")
    u = _mk_user(db, name="digestfuss")
    db.session.commit()
    matches = [_mk_match(db, competition, teams, h) for h in (2, 5, 9)]
    db.session.commit()

    from notification_center import send_digest_reminders
    send_digest_reminders(matches, ("email",))
    assert mails
    body = mails[0][1]
    assert "Jetzt tippen:" in body
    assert "https://tipp.example/profil#benachrichtigungen" in body


def test_testreminder_mit_profil_fuss_181(app, db, monkeypatch):
    from models import User
    from scoring import set_setting
    from cache import cache as _cache
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, b)) or True)
    set_setting("public_base_url", "https://tipp.example")
    u = _mk_user(db, name="testfuss")
    db.session.commit()

    from notification_center import send_test_missing_tip_notification
    send_test_missing_tip_notification(u, channels=("email",))
    assert mails
    assert "https://tipp.example/profil#benachrichtigungen" in mails[0][1]


def test_fuss_leer_ohne_base_181(app):
    """Ohne Base-URL (z. B. Cron ohne Konfiguration) bleibt die Zeile weg —
    kein kaputter relativer Link in der Mail."""
    from mail_helpers import benachrichtigungs_fuss
    assert benachrichtigungs_fuss("") == ""
    assert benachrichtigungs_fuss(None) == ""
    assert "profil#benachrichtigungen" in benachrichtigungs_fuss("https://x")


def test_profil_anker_und_auto_open_181():
    """Der Anker existiert im Profil-Template und ein Direktlink aus der Mail
    klappt die Benachrichtigungs-Sektion automatisch auf."""
    t = open("templates/profile.html", encoding="utf-8").read()
    assert 'id="benachrichtigungen"' in t
    assert 'location.hash === "#benachrichtigungen"' in t
    assert "_bn.open = true" in t
