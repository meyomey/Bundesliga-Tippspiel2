# -*- coding: utf-8 -*-
"""(188) SMTP-Einstellungen muessen auch in NEUEN Prozessen gelten.

Anlass (04.12.2026): Reminder-Mail kam mit Absender meyer.heiko@gmail.com an,
obwohl im Adminbereich wulmstorf.net gespeichert war. Ursache: die Settings
werden erst durch apply_mail_settings() in die Flask-Config gehoben — das lief
nur in den Admin-Routen. Cron/Scheduler starten einen frischen Prozess und
verschickten mit den config.py-Defaults (smtp.gmail.com).
"""


def test_apply_mail_settings_beim_start_vorhanden_188():
    """create_app() muss die gespeicherten Mail-Settings anwenden."""
    quelle = open("app.py", encoding="utf-8").read()
    assert "apply_mail_settings()" in quelle, \
        "app.py muss apply_mail_settings() beim Start aufrufen"


def test_gespeicherte_settings_gehen_in_die_config_188(app, db):
    """apply_mail_settings() hebt DB-Werte in die laufende Config."""
    from scoring import set_setting
    from mail_helpers import apply_mail_settings
    from cache import cache as _cache
    _cache.clear()

    set_setting("mail_server", "mx2e66.netcup.net")
    set_setting("mail_port", 465)
    set_setting("mail_use_ssl", True)
    set_setting("mail_use_tls", False)
    set_setting("mail_default_sender", "tipprunde@wulmstorf.net")
    db.session.commit()

    apply_mail_settings()
    assert app.config["MAIL_SERVER"] == "mx2e66.netcup.net"
    assert int(app.config["MAIL_PORT"]) == 465
    assert app.config["MAIL_USE_SSL"] is True
    assert app.config["MAIL_USE_TLS"] is False
    assert app.config["MAIL_DEFAULT_SENDER"] == "tipprunde@wulmstorf.net"


def test_send_email_setzt_absender_explizit_188(app, monkeypatch):
    """Der Absender kommt aus der Config — nicht aus einem Bibliotheks-Default."""
    from cache import cache as _cache
    _cache.clear()
    monkeypatch.setitem(app.config, "MAIL_DEFAULT_SENDER",
                        "tipprunde@wulmstorf.net")
    from mail_helpers import send_email
    from extensions import mail
    g = []
    monkeypatch.setattr(mail, "send", lambda m, *a, **k: g.append(m))
    assert send_email("Test", ["e@example.de"], "Hallo") is True
    assert g[0].sender == "tipprunde@wulmstorf.net"


def test_kein_gmail_rueckfall_bei_leerer_config_188(app, monkeypatch):
    """Sicherheitsnetz: ohne konfigurierten Absender darf keine Gmail-Adresse
    als Absender erscheinen (Vorfall 04.12.2026)."""
    from cache import cache as _cache
    _cache.clear()
    from mail_helpers import send_email
    from extensions import mail
    g = []
    monkeypatch.setattr(mail, "send", lambda m, *a, **k: g.append(m))
    send_email("Test", ["e@example.de"], "Hallo")
    assert "gmail" not in (g[0].sender or "").lower()
