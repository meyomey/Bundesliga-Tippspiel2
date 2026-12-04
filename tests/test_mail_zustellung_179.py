# -*- coding: utf-8 -*-
"""(179) Zustellbarkeit der Erinnerungs-Mails: eigene Message-ID/List-Id
mit Absender-Domain + Mindestabstand zwischen zwei Mails. Anlass: t-online
(Deutsche Telekom) weist Erinnerungs-Mails als Spam ab (550 grey defer,
Bounce 04.12.2026) — die Mails laufen ueber smtp.gmail.com (Google-IP im
Bounce) und brauchen Alignment + ruhiges Sendeverhalten."""

import time as _time

import pytest

from extensions import mail


@pytest.fixture(autouse=True)
def _pause_state_sauber():
    from mail_helpers import _send_state
    _send_state["last"] = 0.0
    yield
    _send_state["last"] = 0.0


@pytest.fixture()
def mail_capture(app, monkeypatch):
    """Faengt die Message vor dem Versand ab (mail.send wird nicht ausgefuehrt)."""
    gefangen = []

    def fake_send(m, *a, **kw):
        gefangen.append(m)
        return None

    monkeypatch.setattr(mail, "send", fake_send)
    return gefangen


def test_message_id_und_list_id_mit_absender_domain_179(app, mail_capture):
    """(179) Message-ID traegt die Absender-Domain (Alignment), List-Id
    kennzeichnet die Tipprunde als legitimen Verteiler, X-Mailer ist gesetzt."""
    from mail_helpers import send_email
    monkey = pytest.MonkeyPatch()
    monkey.setitem(app.config, "MAIL_DEFAULT_SENDER", "noreply@wulmstorf.net")
    assert send_email("Test", ["empfaenger@example.com"], "Hallo") is True
    assert mail_capture, "Mail sollte gesendet werden"
    msg = mail_capture[0]
    # (184) flask_mail schreibt seine eigene Message-ID immer — wir ersetzen
    # sie ueber msg.msgId, statt eine zweite in extra_headers zu setzen.
    mid = getattr(msg, "msgId", "")
    assert "@wulmstorf.net" in mid
    assert "wulmstorf.net" in msg.extra_headers.get("List-Id", "")
    assert msg.extra_headers.get("X-Mailer")


def test_mindestabstand_zwischen_zwei_mails_179(app, mail_capture, monkeypatch):
    """(179) Bei gesetztem MAIL_SEND_PAUSE (und nicht TESTING) haelt der
    Versand den konfigurierten Abstand ein (Zweiter Aufruf wartet)."""
    import mail_helpers
    sleeps = []
    monkeypatch.setattr(mail_helpers.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setitem(app.config, "MAIL_SEND_PAUSE", 0.5)
    monkeypatch.setitem(app.config, "TESTING", False)
    from mail_helpers import send_email
    assert send_email("Eins", ["e@example.com"], "1") is True
    assert sleeps == []  # erster Versand: keine Pause noetig
    _time.sleep(0.02)    # kleine reale Luecke
    assert send_email("Zwei", ["e@example.com"], "2") is True
    assert sleeps and 0.4 <= sleeps[-1] <= 0.5


def test_pausen_im_testmodus_inaktiv_179(app, mail_capture, monkeypatch):
    """(179) Im Testmodus (TESTING=True, Suite-Default) wird nie gewartet —
    die Suite bleibt schnell."""
    import mail_helpers
    sleeps = []
    monkeypatch.setattr(mail_helpers.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setitem(app.config, "MAIL_SEND_PAUSE", 0.5)
    from mail_helpers import send_email
    for _ in range(3):
        assert send_email("x", ["e@example.com"], "x") is True
    assert sleeps == []


def test_header_ascii_rein_183(app):
    """(183) ALLE Zusatz-Header muessen ASCII sein — smtplib encodiert die
    Botschaft als ascii, ein Umlaut (X-Mailer 'Wulmst\u00f6rper', Position 16!)
    liess seit (179)-Deploy JEDE Mail crashen ('ascii' codec ... \\xf6).
    NFKD-Transliteration + Blanket-Guard verhindern das."""
    import unicodedata
    from mail_helpers import _ascii_safe
    assert _ascii_safe("Wulmst\u00f6rper") == "Wulmstorper"
    assert _ascii_safe(" plain ") == " plain "

    from mail_helpers import send_email
    gefangen = []
    from extensions import mail as _mail
    orig = _mail.send
    _mail.send = lambda m, *a, **kw: gefangen.append(m)
    try:
        assert send_email("x", ["e@example.de"], "x") is True
    finally:
        _mail.send = orig
    assert gefangen
    msg = gefangen[0]
    for k, v in (msg.extra_headers or {}).items():
        if k == "Message-ID":
            continue
        assert isinstance(v, str) and v.isascii(), f"{k} nicht ASCII: {v!r}"
    # Der GANZE serialisierte Botschafts-String muss ASCII-encodierbar sein
    # (genau das schlug beim Nutzer fehl):
    msg.as_string().encode("ascii")


def test_genau_eine_message_id_184(app, mail_capture, monkeypatch):
    """(184) Gmail-Bounce '550 5.7.1 multiple Message-ID headers' (04.12.2026):
    flask_mail setzt msgId selbst und schreibt ihn immer — unsere (179)-ID
    landete als ZWEITE dazu. Erwartung jetzt: genau EINE Message-ID mit
    Absender-Domain, und der ganze Botschafts-String bleibt ASCII-fest."""
    monkeypatch.setitem(app.config, "MAIL_DEFAULT_SENDER",
                        "tipprunde@wulmstorf.net")
    from mail_helpers import send_email
    assert send_email("Test", ["empfaenger@example.com"], "Hallo") is True
    msg = mail_capture[0]
    raw = msg.as_string()
    assert raw.lower().count("\nmessage-id:") == 1, raw[:400]
    assert msg.msgId.endswith("@wulmstorf.net>")
    assert "Message-ID" not in (msg.extra_headers or {}), \
        "extra_headers darf KEINE zweite Message-ID mehr setzen"
    raw.encode("ascii")
