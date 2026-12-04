# -*- coding: utf-8 -*-
"""(182) Testmail-Fehlschlag zeigt den ECHTEN Grund im Flash (statt nur
'konnte nicht gesendet werden') — Nutzer-Deploy-Feedback 04.12.2026
(vermutete Ursachen: altes Passwort blieb gespeichert weil Feld leer,
oder SSL+STARTTLS zusammen)."""


def _admin_anmelden(client, db, admin_user):
    db.session.commit()
    client.post("/auth/login", data={"email": admin_user.email,
                                     "password": "admin123"},
                follow_redirects=True)


def test_flash_enthaelt_echten_smtp_fehler_182(client, db, admin_user, monkeypatch):
    _admin_anmelden(client, db, admin_user)

    def kaputt(*a, **kw):
        raise Exception("535 Authentication failed")

    import extensions
    monkeypatch.setattr(extensions.mail, "send", kaputt)
    r = client.post("/admin/settings/test-mail",
                    data={"mail_test_recipient": "x@example.de",
                          "mail_server": "mx2e66.netcup.net",
                          "mail_port": "465"},
                    follow_redirects=True)
    body = r.get_data(as_text=True)
    assert "Testmail fehlgeschlagen" in body
    assert "535 Authentication failed" in body


def test_letzter_fehler_wird_bei_erfolg_geloescht_182(app, monkeypatch):
    import mail_helpers
    mail_helpers._send_state["fehler"] = "alt"
    monkeypatch.setattr(mail_helpers.mail, "send", lambda *a, **kw: None)
    monkeypatch.setitem(app.config, "MAIL_DEFAULT_SENDER",
                        "noreply@wulmstorf.net")
    from mail_helpers import send_email, letzter_mail_fehler
    assert send_email("x", ["e@example.de"], "x") is True
    assert letzter_mail_fehler() == ""


def test_settings_hinweis_182():
    t = open("templates/admin/settings.html", encoding="utf-8").read()
    assert "Nur EIN Häkchen" in t and "465" in t
    assert "leer = altes Passwort bleibt" in t
