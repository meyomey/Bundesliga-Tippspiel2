"""E-Mail, Token, Mail-Einstellungen."""
import time
import unicodedata
from email.utils import make_msgid

from flask import current_app
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer

from extensions import db, mail
from scoring import get_setting, set_setting

# (179) Prozessweiter Merker fuer den Mindestabstand zwischen Mails.
# (182) "fehler": Grund des letzten Fehlversuchs (fuer Testmail-Flash).
_send_state = {"last": 0.0, "fehler": ""}


def letzter_mail_fehler():
    """(182) Grund des letzten Fehlversuchs ("" bei Erfolg/kein Versuch)."""
    return _send_state.get("fehler", "")


def _absender_domain():
    """(179) Domain des Absenders (fuer Message-ID/List-Id-Alignment).

    akzeptiert "a@d", "Name <a@d>" und ("Name", "a@d"). Ohne @-Treffer
    None (dann keine Header — senden bleibt trotzdem erlaubt)."""
    sender = current_app.config.get("MAIL_DEFAULT_SENDER")
    if not sender:
        return None
    if isinstance(sender, (tuple, list)):
        sender = sender[-1] if sender else None
    if not sender or "@" not in str(sender):
        return None
    dom = str(sender).rsplit("@", 1)[1].strip().strip(">").strip()
    return dom or None


def _ascii_safe(wert):
    """(183) Header-Werte muessen ASCII sein — smtplib encodiert die ganze
    Botschaft mit ascii ('ascii' codec can't encode ... ordinal not in
    range(128), Fall 04.12.: Umlaut im X-Mailer liess JEDE Mail crashen).
    NFKD + ignore liefert ehrliche Transliteration (oe->o? nein: oe bleibt,
    o+Umlaut->o, ss bleibt ss)."""
    if isinstance(wert, str) and not wert.isascii():
        return unicodedata.normalize("NFKD", wert).encode(
            "ascii", "ignore").decode("ascii")
    return wert


def _zustellbarkeits_header(msg):
    """(179) Header, die Filter wie Telekom/t-online die Einordnung
    erleichtern: eigene Message-ID mit Absender-Domain (Alignment),
    List-Id (legitimer Verteiler statt Bulk-Spam) und X-Mailer.
    Reine Zuatze-Header — das Mail selbst bleibt unveraendert."""
    dom = _absender_domain()
    if dom:
        try:
            dom.encode("ascii")
        except UnicodeEncodeError:  # IDN-Domain: punycode, sonst Message-ID kaputt
            dom = dom.encode("idna").decode("ascii")
    if not getattr(msg, "extra_headers", None):
        msg.extra_headers = {}
    if dom:
        # (184) flask_mail erzeugt in Message.__init__ SELBST eine Message-ID
        # (make_msgid() mit lokalem Hostnamen) und schreibt sie immer. Eine
        # zweite ueber extra_headers ergab ZWEI Message-ID-Header -> Gmail:
        # "550 5.7.1 not RFC 5322 compliant, multiple Message-ID headers".
        # Darum ersetzen (msgId), nicht ergaenzen.
        mid = make_msgid(domain=dom)
        if hasattr(msg, "msgId"):
            msg.msgId = mid
        else:  # sehr alte flask_mail-Version: nur dann extra_headers
            msg.extra_headers.setdefault("Message-ID", mid)
        msg.extra_headers.setdefault("List-Id",
                                     _ascii_safe(f"Tipprunde <tipprunde.{dom}>"))
    msg.extra_headers.setdefault("X-Mailer", "Wulmstoerper Tipprunde (Flask)")
    # (183) Blanket-Guard: KEIN Nicht-ASCII-Header-Wert darf ueberleben
    # (Message-ID bleibt unberuehrt — make_msgid/IDNA liefert ASCII).
    for k, v in list(msg.extra_headers.items()):
        if k != "Message-ID":
            msg.extra_headers[k] = _ascii_safe(v)
    if hasattr(msg, "msgId") and isinstance(msg.msgId, str):
        try:
            msg.msgId.encode("ascii")
        except UnicodeEncodeError:
            msg.msgId = _ascii_safe(msg.msgId)


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def generate_reset_token(user_id, expires_sec=3600):
    return _serializer().dumps({"user_id": user_id}, salt="pw-reset")


def verify_reset_token(token, max_age=3600):
    try:
        data = _serializer().loads(token, salt="pw-reset", max_age=max_age)
        from models import User
        return db.session.get(User, data.get("user_id"))
    except Exception:
        return None


def apply_mail_settings():
    """Übernimmt gespeicherte SMTP-Einstellungen in die Flask-Mail-Config."""
    try:
        app = current_app._get_current_object()
        server = get_setting("mail_server")
        if server:
            app.config["MAIL_SERVER"] = server
        port = get_setting("mail_port")
        if port:
            app.config["MAIL_PORT"] = int(port)
        username = get_setting("mail_username")
        if username:
            app.config["MAIL_USERNAME"] = username
        password = get_setting("mail_password")
        if password:
            app.config["MAIL_PASSWORD"] = password
        sender = get_setting("mail_default_sender")
        if sender:
            app.config["MAIL_DEFAULT_SENDER"] = sender
        use_tls = get_setting("mail_use_tls")
        if use_tls is not None:
            app.config["MAIL_USE_TLS"] = bool(use_tls)
        use_ssl = get_setting("mail_use_ssl")
        if use_ssl is not None:
            app.config["MAIL_USE_SSL"] = bool(use_ssl)
        # Mail-Instanz reinitialisieren
        mail.init_app(app)
    except Exception:
        pass


def benachrichtigungs_fuss(base):
    """(181) Einheitliche Service-Fusszeile fuer Erinnerungs-Mails: Direktlink
    zur Benachrichtigungs-Zentrale im Profil (Kanaele, Vorlaufzeiten,
    Test-Knopf). Bewusst KEIN List-Unsubscribe: persoenliche
    Mitgliedserinnerung statt Massenmail — der mail-tester-Hinweis ist
    akzeptiert; der Profil-Link gibt dem Empfaenger die volle Steuerung."""
    if not base:
        return ""
    return (f"\n\n---\n🔔 Benachrichtigungen anpassen: "
            f"{base.rstrip('/')}/profil#benachrichtigungen\n")


def send_email(subject, recipients, body, html=None):
    """Sendet eine E-Mail. Liefert True/False.

    (179) Vor dem Versand: Zustellbarkeits-Header setzen und der
    konfigurierte Mindestabstand (MAIL_SEND_PAUSE) einhalten — im
    Testmodus und bei Pause<=0 ohne Wartezeit."""
    try:
        # (188) Absender explizit aus der Config setzen: ohne das greift der
        # flask_mail-Default und die Mail kam mit fremder Absenderadresse an
        # (Gmail statt tipprunde@wulmstorf.net).
        _sender = current_app.config.get("MAIL_DEFAULT_SENDER") or None
        msg = Message(subject, recipients=recipients, body=body, html=html,
                      sender=_sender)
        _zustellbarkeits_header(msg)
        try:
            pause = float(current_app.config.get("MAIL_SEND_PAUSE", 0) or 0)
        except (TypeError, ValueError):
            pause = 0.0
        if pause > 0 and not current_app.config.get("TESTING"):
            delta = time.monotonic() - _send_state["last"]
            if delta < pause:
                time.sleep(pause - delta)
            _send_state["last"] = time.monotonic()
        mail.send(msg)
        _send_state["fehler"] = ""
        return True
    except Exception as e:
        current_app.logger.error(f"Mail-Fehler: {e}")
        _send_state["fehler"] = str(e) or e.__class__.__name__
        return False


def send_password_reset(user):
    token = generate_reset_token(user.id)
    # (126) Basis-URL wie in send_kickoff_reminder/sieger_text aus den
    # Settings (public_base_url) bzw. PUBLIC_BASE_URL — nicht mehr aus dem
    # Host-Header der Anfrage (vorher nur innerhalb eines Request-Kontexts
    # funktionierend und Host-abhaengig = Host-Header-Injektionsflaeche).
    # Pfad fest verdrahtet mit @auth_bp.route("/passwort-zuruecksetzen/<token>")
    # — der Mail-Test (test_mail_whatsapp_pwa) wacht ueber die Verdrahtung;
    # flask-url_for waere im nackten App-Kontext (Cron) nicht aufrufbar.
    base = get_setting("public_base_url",
                       current_app.config.get("PUBLIC_BASE_URL", "")).rstrip("/")
    reset_url = base + "/passwort-zuruecksetzen/" + token
    send_email(
        "Passwort zurücksetzen – Wulmstörper Tipprunde",
        [user.email],
        f"Hallo {user.username},\n\n"
        f"um dein Passwort zurückzusetzen, klicke auf diesen Link:\n\n"
        f"{reset_url}\n\n"
        f"Der Link ist 1 Stunde gültig.\n"
        f"Falls du das nicht angefordert hast, ignoriere diese Mail.",
    )


def send_kickoff_reminder(user, match):
    """Sendet eine Anpfiff-Erinnerung per E-Mail."""
    kickoff_str = match.kickoff.strftime("%d.%m.%Y %H:%M")
    base = get_setting("public_base_url", current_app.config.get("PUBLIC_BASE_URL", "")).rstrip("/")
    tip_url = (base + f"/match/{match.id}") if base else f"/match/{match.id}"
    send_email(
        f"⚽ Anpfiff-Erinnerung: {match.home_team.name} vs {match.away_team.name}",
        [user.email],
        f"Hallo {user.username},\n\n"
        f"das Spiel {match.home_team.name} vs {match.away_team.name} "
        f"beginnt um {kickoff_str} Uhr.\n"
        f"Du hast noch keinen Tipp abgegeben!\n\n"
        f"Jetzt tippen: {tip_url}",
    )


def apply_vapid_settings():
    """Spiegelt gespeicherte VAPID-Keys aus der DB in app.config."""
    try:
        pub = get_setting("vapid_public", "")
        priv = get_setting("vapid_private", "")
        if pub:
            current_app.config["VAPID_PUBLIC_KEY"] = pub
        if priv:
            current_app.config["VAPID_PRIVATE_KEY"] = priv
    except Exception:
        pass
