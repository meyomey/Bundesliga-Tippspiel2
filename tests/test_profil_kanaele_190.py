# -*- coding: utf-8 -*-
"""(190) Kanal-Checkboxen im Profil waren NICHT abwaehlbar.

Fund am 04.12.2026 beim Bau von (189): WTForms setzt ein BooleanField mit
default=True auch dann auf True, wenn das Haekchen im POST FEHLT. Wer im
Profil "E-Mail" abhakte und speicherte, bekam weiter Mails — die Route las
``form.notify_email.data`` statt das Formular. Jetzt entscheidet das
Vorhandensein des Feldes im POST.
"""


def _login(client, user):
    client.post("/auth/login", data={"email": user.email,
                                     "password": "testpass123"},
                follow_redirects=True)
    client.get("/profil")


def _post(client, user, **extra):
    daten = {"notification_form": "1", "username": user.username,
             "full_name": "", "phone": "", "whatsapp_phone": "",
             "whatsapp_apikey": "", "favorite_team_id": "",
             "default_tip_view": "normal", "notify_hours_before": "1"}
    daten.update(extra)
    return client.post("/profil", data=daten, follow_redirects=True)


def test_email_kanal_ist_abwaehlbar_190(app, db, user):
    client = app.test_client()
    _login(client, user)
    r = _post(client, user, notify_enabled="y")  # notify_email fehlt = abgewaehlt
    assert r.status_code == 200
    from models import User
    db.session.expire_all()
    frisch = User.query.get(user.id)
    assert frisch.notify_email is False, "E-Mail blieb trotz Abwahl aktiv"
    assert frisch.notify_enabled is True


def test_kanal_bleibt_an_wenn_angehakt_190(app, db, user):
    client = app.test_client()
    _login(client, user)
    _post(client, user, notify_enabled="y", notify_email="y", notify_telegram="y")
    from models import User
    db.session.expire_all()
    frisch = User.query.get(user.id)
    assert frisch.notify_email is True
    assert frisch.notify_telegram is True
    assert frisch.notify_push is False, "nicht angehakter Kanal muss aus sein"


def test_alle_kanaele_abwaehlbar_190(app, db, user):
    client = app.test_client()
    _login(client, user)
    _post(client, user)  # kein einziges Haekchen
    from models import User
    db.session.expire_all()
    frisch = User.query.get(user.id)
    assert frisch.notify_enabled is False
    assert frisch.notify_email is False
    assert frisch.notify_push is False
    assert frisch.notify_telegram is False
    assert frisch.notify_whatsapp is False


def test_vorlaufstunden_werden_gespeichert_190(app, db, user):
    """Nebenfund: 'Erinnerung Stunden vor Anpfiff' muss ankommen."""
    client = app.test_client()
    _login(client, user)
    _post(client, user, notify_enabled="y", notify_hours_before="3")
    from models import User
    db.session.expire_all()
    assert User.query.get(user.id).notify_hours_before == 3
