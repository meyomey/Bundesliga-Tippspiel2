# -*- coding: utf-8 -*-
"""(186) Zwei Deploy-Hilfen nach dem Gmail-App-Passwort-Widerruf:
① Test-Erinnerung an eine FREIE Adresse (z. B. t-online) senden,
② Kanal-Selbsttest im Adminbereich, der gefaehrliche Kombinationen
   (Gmail-Server, beide Haeckchen) sichtbar macht."""


def _mk_admin_user(db, admin_user):
    db.session.commit()
    return admin_user


def test_test_erinnerung_an_fremde_adresse_186(app, db, admin_user, competition,
                                                teams, monkeypatch):
    from cache import cache as _cache
    from scoring import set_setting
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, r, b)) or True)
    set_setting("public_base_url", "https://tipp.example")
    set_setting("reminders_enabled", True)
    db.session.commit()

    from notification_center import send_test_missing_tip_notification
    res = send_test_missing_tip_notification(admin_user,
                                             channels=("email",),
                                             empfaenger="test@t-online.de")
    assert res["email"] is True
    assert mails and mails[0][1] == ["test@t-online.de"]
    assert "Benachrichtigungen anpassen" in mails[0][2]


def test_ohne_zieladresse_geht_es_an_den_admin_186(app, db, admin_user, monkeypatch):
    from cache import cache as _cache
    _cache.clear()
    mails = []
    monkeypatch.setattr("mail_helpers.send_email",
                        lambda s, r, b, html=None: mails.append((s, r, b)) or True)
    from notification_center import send_test_missing_tip_notification
    send_test_missing_tip_notification(admin_user, channels=("email",))
    assert mails and mails[0][1] == [admin_user.email]


def test_selbsttest_warnt_vor_gmail_und_doppelhaekchen_186(app, db, admin_user,
                                                           monkeypatch):
    """Die Warnungen haengen am IST-Zustand der Settings."""
    from scoring import set_setting
    from cache import cache as _cache
    _cache.clear()
    db.session.commit()
    client = app.test_client()
    client.post("/auth/login", data={"email": admin_user.email,
                                     "password": "admin123"},
                follow_redirects=True)

    set_setting("mail_server", "smtp.gmail.com")
    set_setting("mail_use_ssl", True)
    set_setting("mail_use_tls", True)
    set_setting("mail_default_sender", "privat@gmail.com")
    html = client.get("/admin/settings").get_data(as_text=True)
    assert "noch ein Gmail-Server hinterlegt" in html
    assert "Beide Häkchen gesetzt" in html
    assert "Absenderadresse ist noch eine Gmail-Adresse" in html

    set_setting("mail_server", "mx2e66.netcup.net")
    set_setting("mail_use_tls", False)
    set_setting("mail_default_sender", "tipprunde@wulmstorf.net")
    html = client.get("/admin/settings").get_data(as_text=True)
    assert "noch ein Gmail-Server hinterlegt" not in html
    assert "mx2e66.netcup.net" in html
    assert "tipprunde@wulmstorf.net" in html


def test_feld_fuer_testempfaenger_im_formular_186():
    t = open("templates/admin/settings.html", encoding="utf-8").read()
    assert 'name="test_reminder_recipient"' in t
    assert "Kanal-Selbsttest" in t


def test_mail_testen_knopf_aus_benutzerliste_187(app, db, admin_user, monkeypatch):
    """(187) Je Mitglied ein Knopf 'Mail testen': schickt AUSSCHLIESSLICH eine
    E-Mail an genau diese Adresse — kein Push/Telegram/WhatsApp an den Admin."""
    from cache import cache as _cache
    from scoring import set_setting
    _cache.clear()
    db.session.commit()
    set_setting("public_base_url", "https://tipp.example")

    aufrufe = {}

    def fake(user, channels=None, empfaenger=None):
        aufrufe["channels"] = channels
        aufrufe["empfaenger"] = empfaenger
        return {"email": True, "push": False, "telegram": False, "whatsapp": False}

    monkeypatch.setattr("notification_center.send_test_missing_tip_notification", fake)

    client = app.test_client()
    client.post("/auth/login", data={"email": admin_user.email,
                                     "password": "admin123"},
                follow_redirects=True)
    r = client.post("/admin/settings/test-reminder",
                    data={"test_reminder_recipient": "mitglied@t-online.de",
                          "nur_mail": "1"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert aufrufe["empfaenger"] == "mitglied@t-online.de"
    assert aufrufe["channels"] == ("email",)
    assert "Test-Erinnerung an mitglied@t-online.de gesendet" in r.get_data(as_text=True)


def test_benutzerliste_hat_testknopf_mit_csrf_187():
    t = open("templates/admin/users.html", encoding="utf-8").read()
    assert "✉ Mail testen" in t
    assert 'name="nur_mail" value="1"' in t
    # CSRF-Token muss im selben Formular stehen (sonst 400)
    abschnitt = t.split("✉ Mail testen")[0][-400:]
    assert "csrf_token()" in abschnitt
