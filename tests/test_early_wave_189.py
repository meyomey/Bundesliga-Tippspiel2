# -*- coding: utf-8 -*-
"""(189) Die fruehe Zusatz-Erinnerung (zweite Welle) war unsichtbar.

Nutzerbeobachtung 04.12.2026: im Profil steht „1 Stunde vor Anpfiff", die
Mails kamen aber viel frueher. Ursache: die zweite Welle ist standardmaessig
AN (reminders_second_wave_enabled) und verschickt ~24 h vorher — ohne dass
das Profil davon etwas zeigte. Jetzt pro Mitglied abschaltbar.
"""
from datetime import datetime, timedelta, timezone

import pytest


def _user(db, **kw):
    from models import User
    u = User(username=kw.get("name", "earlyuser"),
             email=kw.get("email", "early@example.com"),
             notify_enabled=True, notify_email=True, notify_push=False,
             notify_telegram=False, notify_whatsapp=False,
             notify_hours_before=1)
    if "early" in kw:
        u.notify_early_wave = kw["early"]
    u.set_password("x")
    db.session.add(u)
    db.session.commit()
    return u


def _match(db, competition, teams, hours):
    from models import Match
    m = Match(competition_id=competition.id, matchday=31,
              home_team_id=teams[0].id, away_team_id=teams[1].id,
              kickoff=datetime.now(timezone.utc) + timedelta(hours=hours),
              status="scheduled")
    db.session.add(m)
    db.session.commit()
    return m


@pytest.fixture
def frueh(app, db, monkeypatch, competition, teams):
    from scoring import set_setting
    from cache import cache as _cache
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, b)) or True)
    set_setting("reminders_enabled", True)
    set_setting("reminders_force_lead_hours", False)
    set_setting("reminders_second_wave_enabled", True)
    set_setting("reminders_second_lead_hours", 24)
    set_setting("reminders_lead_hours", 1)
    set_setting("public_base_url", "https://tipp.example")
    monkeypatch.setitem(app.config, "COMPETITION", competition.code)
    return {"mails": mails}


def test_abgewaehlte_frueh_welle_bekommt_keine_mail_189(app, db, competition,
                                                        teams, frueh):
    """Mit notify_early_wave=False darf die zweite Welle nichts senden."""
    from notification_center import send_digest_reminders
    u = _user(db, name="ohnefrueh", email="ohnefrueh@example.com", early=False)
    m = _match(db, competition, teams, 20)
    send_digest_reminders([m], ("email",), wave=2)
    an_mich = [b for _s, b in frueh["mails"] if "Hallo ohnefrueh," in b]
    assert not an_mich, "zweite Welle trotz Abschaltung gesendet"
    assert u.notify_early_wave is False


def test_aktive_frueh_welle_sendet_189(app, db, competition, teams, frueh):
    from notification_center import send_digest_reminders
    _user(db, name="mitfrueh", email="mitfrueh@example.com", early=True)
    m = _match(db, competition, teams, 20)
    send_digest_reminders([m], ("email",), wave=2)
    assert frueh["mails"], "zweite Welle haette senden muessen"
    assert "Jetzt tippen" in frueh["mails"][0][1]


def test_hauptwelle_bleibt_unberuehrt_189(app, db, competition, teams, frueh):
    """Abschalten der fruehen Welle darf die normale Erinnerung nicht kippen."""
    from notification_center import send_digest_reminders
    _user(db, name="nurspaet", email="nurspaet@example.com", early=False)
    m = _match(db, competition, teams, 0.5)
    send_digest_reminders([m], ("email",), wave=1)
    assert frueh["mails"], "normale Erinnerung muss weiter kommen"


def test_profil_zeigt_den_schalter_189():
    t = open("templates/profile.html", encoding="utf-8").read()
    assert "notify_early_wave" in t
    f = open("forms.py", encoding="utf-8").read()
    assert "notify_early_wave = BooleanField(" in f


def test_migration_und_spalte_189():
    m = open("schema_migrations.py", encoding="utf-8").read()
    assert "notify_early_wave" in m and "_migration_user_notify_early_wave" in m
    from models import User
    assert "notify_early_wave" in User.__table__.columns


def test_formular_speichert_abwahl_189(app, db):
    from cache import cache as _cache
    _cache.clear()
    u = _user(db, name="speichertest", email="speicher@example.com", early=True)
    client = app.test_client()
    client.post("/auth/login", data={"email": u.email, "password": "x"},
                follow_redirects=True)
    client.get("/profil")  # Formular/Session vorbereiten
    r = client.post("/profil", data={
        "notification_form": "1",
        "username": u.username, "email": u.email,
        "notify_enabled": "y", "notify_email": "y",
        "notify_hours_before": "1",
        "favorite_team_id": "0", "default_tip_view": "normal",
    }, follow_redirects=True)
    assert r.status_code == 200
    from models import User
    db.session.expire_all()
    frisch = User.query.get(u.id)
    assert frisch.notify_early_wave is False
