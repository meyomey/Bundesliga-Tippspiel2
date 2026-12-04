"""Konfiguration der Wulmstörper Tipprunde."""
import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Sicherheit
    DEFAULT_SECRET_KEY = "change-me-in-production-please-use-32-chars-min"
    SECRET_KEY = os.environ.get("SECRET_KEY") or DEFAULT_SECRET_KEY
    REQUIRE_SECURE_CONFIG = os.environ.get("REQUIRE_SECURE_CONFIG", "").lower() in ("1", "true", "yes")
    APP_ENV = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "")).lower()
    WTF_CSRF_ENABLED = True
    # (164) Kein Zeit-Limit auf dem CSRF-Token (Standard waere 1h): Tipp-
    # seiten stehen beim Countdown STUNDENLANG offen, dann war der Token
    # weg und das Speichern lief in "Unerwartete Antwort (400)". Der Token
    # bleibt an die Session gebunden (Schutz wirkt weiter).
    WTF_CSRF_TIME_LIMIT = None

    # Datenbank
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or \
        "sqlite:///" + os.path.join(basedir, "tippspiel.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Redis Cache (optional)
    REDIS_URL = os.environ.get("REDIS_URL")  # z.B. "redis://localhost:6379/0"
    # (94) Ohne Redis einen In-Process-Memory-Cache nutzen (per Env abschaltbar)
    CACHE_MEMORY_FALLBACK = os.environ.get("CACHE_MEMORY_FALLBACK", "1") == "1"
    APIFOOTBALL_TOKEN = os.environ.get("APIFOOTBALL_TOKEN", "")

    # Sessions
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    # (81) Cookie-Härtung: HttpOnly + SameSite=Lax immer; Secure sobald die
    # oeffentliche URL HTTPS ist (Prod) oder via COOKIE_SECURE=1 erzwungen —
    # lokal/Tests (http) bleiben ohne Secure, sonst wuerde die Session fehlen.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (os.environ.get("PUBLIC_BASE_URL", "").startswith("https")
                             or os.environ.get("COOKIE_SECURE", "").lower()
                             in ("1", "true", "yes"))

    # Uploads
    UPLOAD_FOLDER = os.path.join(basedir, "static", "uploads")
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # 4 MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # Mail (Gmail-Beispiel)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@tippspiel.local")
    # (179) Zustellbarkeit: Mindestabstand zwischen zwei ausgehenden Mails
    # (Sekunden). Buendig verschickte Erinnerungen ueber ein Relay (z. B.
    # smtp.gmail.com) wirken sonst wie Massenpost — Telekom/t-online stuft
    # so etwas als Spam ab (Befund 04.12.2026: 550 grey defer).
    MAIL_SEND_PAUSE = float(os.environ.get("MAIL_SEND_PAUSE", "0.35"))

    # APIs
    FOOTBALL_DATA_TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "")
    OPENLIGADB_BASE = "https://api.openligadb.de"
    FOOTBALL_DATA_BASE = "https://api.football-data.org/v4"
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")
    TELEGRAM_WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
    # Secret fuer den HTTP-Cron-Zugang (/cron/run?key=...); ohne Secret deaktiviert
    CRON_SECRET = os.environ.get("CRON_SECRET", "")

    # Saison (Bundesliga 2025/26)
    SEASON = "2025"
    COMPETITION = "BL1"

    # Punkteberechnung (Default, in DB überschreibbar)
    POINTS_EXACT = 4
    POINTS_DIFF = 3
    POINTS_TENDENCY = 2

    # VAPID Keys (für Web Push)
    VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "")
    VAPID_CLAIM_EMAIL = os.environ.get("VAPID_CLAIM_EMAIL", "mailto:admin@tippspiel.de")

    # Default-Admin (beim ersten Start automatisch angelegt)
    ADMIN_EMAIL    = os.environ.get("ADMIN_EMAIL",    "admin@tippspiel.de")
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


class TestConfig(Config):
    """Konfiguration fuer Tests."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False
    MAIL_SUPPRESS_SEND = True
    REDIS_URL = None  # Cache deaktiviert in Tests
    CACHE_MEMORY_FALLBACK = False  # (94) Tests deterministisch ohne Cache
    RATELIMIT_ENABLED = False
