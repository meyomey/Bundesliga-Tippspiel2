"""SQLAlchemy-Modelle für die Wulmstörper Tipprunde."""
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


class Competition(db.Model):
    """Wettbewerbe (Bundesliga, Champions League, DFB-Pokal, etc.)."""
    __tablename__ = "competitions"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)  # 'BL1', 'CL', 'DFB'
    name = db.Column(db.String(100), nullable=False)  # 'Bundesliga'
    season = db.Column(db.String(20), nullable=False)  # '2025/26'
    logo = db.Column(db.String(300), nullable=True)
    matchdays = db.Column(db.Integer, default=34)  # Anzahl Spieltage
    teams_count = db.Column(db.Integer, default=18)  # Anzahl Mannschaften
    is_active = db.Column(db.Boolean, default=True)
    external_id = db.Column(db.String(50), nullable=True)  # football-data.org ID
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Beziehungen
    matches = db.relationship("Match", backref="competition", lazy="dynamic")
    teams = db.relationship("CompetitionTeam", backref="competition", lazy="dynamic")


class InvitationCode(db.Model):
    """Einladungscode fuer kontrollierte Registrierung.

    Codes koennen per E-Mail einmalig oder als teilbarer Link mehrfach genutzt
    werden. Registrierung ohne gueltigen Code ist gesperrt.
    """
    __tablename__ = "invitation_codes"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(80), unique=True, nullable=False, index=True)
    invited_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    email = db.Column(db.String(120), nullable=True, index=True)
    max_uses = db.Column(db.Integer, default=1)
    uses = db.Column(db.Integer, default=0)
    used_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = db.Column(db.DateTime, nullable=True)
    used_at = db.Column(db.DateTime, nullable=True)

    invited_by = db.relationship("User", foreign_keys=[invited_by_user_id])
    used_by = db.relationship("User", foreign_keys=[used_by_user_id])

    def is_valid_for_email(self, email=None):
        now = datetime.now(timezone.utc)
        exp = self.expires_at
        if exp is not None and exp.tzinfo is None:
            now_cmp = now.replace(tzinfo=None)
        else:
            now_cmp = now
        if exp is not None and now_cmp > exp:
            return False
        if self.max_uses is not None and self.uses >= self.max_uses:
            return False
        if self.email and email and self.email.lower() != email.lower():
            return False
        return True


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)  # Spielername
    full_name = db.Column(db.String(120), nullable=True)                          # voller Name (privat)
    email = db.Column(db.String(120), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    avatar = db.Column(db.String(200), default="default.png")
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    push_subscription = db.Column(db.Text, nullable=True)

    # (91) Kalender-Abo: geheimer Token fuer den persoenlichen ICS-Feed
    # (Kalender-Apps koennen keine Session-Logins; Regeneration im Profil)
    calendar_token = db.Column(db.String(48), unique=True, index=True, nullable=True)

    # Benachrichtigungszentrale
    notify_enabled = db.Column(db.Boolean, default=True)
    notify_email = db.Column(db.Boolean, default=True)
    notify_push = db.Column(db.Boolean, default=True)
    notify_telegram = db.Column(db.Boolean, default=True)
    notify_whatsapp = db.Column(db.Boolean, default=True)
    notify_hours_before = db.Column(db.Integer, default=1)
    # (189) Fruehe Zusatz-Erinnerung (zweite Welle) auch pro Mitglied
    # abschaltbar — bisher gab es den Schalter nur global im Adminbereich,
    # im Profil war unsichtbar, dass zusaetzlich ~24 h vorher erinnert wird.
    notify_early_wave = db.Column(db.Boolean, default=True)
    notify_only_favorite = db.Column(db.Boolean, default=False)

    # Persoenliche Standardansicht beim Klick auf „Tippen"
    # normal = offene/normale Tippansicht, quick = Schnelltipp
    default_tip_view = db.Column(db.String(20), default="normal")

    # Lieblingsverein (verlinkt mit Team)
    favorite_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=True)
    favorite_team = db.relationship("Team", foreign_keys=[favorite_team_id])

    # Mobilfunknummer (z.B. für WhatsApp-Gruppe, Erinnerungen)
    phone = db.Column(db.String(40), nullable=True)
    whatsapp_phone  = db.Column(db.String(30), nullable=True)  # z.B. +4917612345678
    whatsapp_apikey = db.Column(db.String(20), nullable=True)  # CallMeBot API Key

    # Privacy: Soll der volle Name öffentlich sichtbar sein?
    # Default: True (für die meisten Tippspiele freundlicher)
    show_full_name = db.Column(db.Boolean, default=True)

    # Pott-Bezahlung
    has_paid = db.Column(db.Boolean, default=False)
    paid_at = db.Column(db.DateTime, nullable=True)
    paid_note = db.Column(db.String(200), nullable=True)  # z.B. "PayPal 12.08.", "Bar"

    predictions = db.relationship("Prediction", foreign_keys="Prediction.user_id",
                                   backref="user", lazy="dynamic", cascade="all, delete-orphan")
    badges = db.relationship("UserBadge", backref="user", lazy="dynamic", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def total_points(self):
        return sum(p.points or 0 for p in self.predictions)

    def joker_used_for_matchday(self, matchday, competition_id=None):
        q = Prediction.query.join(Match).filter(
            Prediction.user_id == self.id,
            Prediction.joker.is_(True),
            Match.matchday == matchday,
        )
        if competition_id is not None:
            q = q.filter(Match.competition_id == competition_id)
        return q.first() is not None


class CompetitionTeam(db.Model):
    """Verknüpfung Team <-> Wettbewerb (für mehrere Wettbewerbe)."""
    __tablename__ = "competition_teams"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=False)
    team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False)
    position = db.Column(db.Integer, default=0)  # Aktuelle Tabellenposition
    points = db.Column(db.Integer, default=0)
    played = db.Column(db.Integer, default=0)
    won = db.Column(db.Integer, default=0)
    drawn = db.Column(db.Integer, default=0)
    lost = db.Column(db.Integer, default=0)
    goals_for = db.Column(db.Integer, default=0)
    goals_against = db.Column(db.Integer, default=0)
    
    team = db.relationship("Team")
    
    __table_args__ = (db.UniqueConstraint("competition_id", "team_id", name="uq_comp_team"),)


class Team(db.Model):
    __tablename__ = "teams"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    short_name = db.Column(db.String(10), nullable=False)
    logo = db.Column(db.String(300), nullable=False)
    color = db.Column(db.String(20), default="#000000")
    external_id = db.Column(db.Integer, unique=True, nullable=True)


class Match(db.Model):
    __tablename__ = "matches"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=False, index=True)
    matchday = db.Column(db.Integer, nullable=False, index=True)
    home_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False)
    away_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False)
    kickoff = db.Column(db.DateTime, nullable=False, index=True)
    home_score = db.Column(db.Integer, nullable=True)
    away_score = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), default="scheduled", index=True)  # scheduled / live / finished
    # external_id als String: 'oldb:12345' für OpenLigaDB, 'fd:67890' für football-data
    external_id = db.Column(db.String(40), unique=True, nullable=True, index=True)
    
    # Live-Scoring Felder
    is_live = db.Column(db.Boolean, default=False)
    minute = db.Column(db.Integer, nullable=True)  # Aktuelle Minute (echter Feed-Wert; None = unbekannt)
    live_phase = db.Column(db.String(20), nullable=True)  # Live-Phase des Feeds: IN_PLAY / PAUSED (Halbzeit) / EXTRA_TIME / PENALTY_SHOOTOUT
    live_synced_at = db.Column(db.DateTime, nullable=True)  # (105) UTC ohne TZ: letzter Feed-Schreibversuch (Frische-Guard gegen eingefrorene Minute)
    events = db.Column(db.Text, nullable=True)  # JSON: Torschuetzen-Liste {kind:"gf",...} (Goal-Boost)
    venue = db.Column(db.String(80), nullable=True)  # Stadion (football-data Free-Tier, "venue"-Feld)

    home_team = db.relationship("Team", foreign_keys=[home_team_id])
    away_team = db.relationship("Team", foreign_keys=[away_team_id])
    predictions = db.relationship("Prediction", backref="match", lazy="dynamic", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="match", lazy="dynamic", cascade="all, delete-orphan")

    def is_open(self):
        """True, wenn das Spiel noch tippbar ist.

        SQLite liefert DateTime-Werte je nach Treiber/Setup teils ohne tzinfo
        zurück. Deshalb wird der Vergleich robust gegen naive und aware
        Datetimes gemacht.
        """
        now = datetime.now(timezone.utc)
        kickoff = self.kickoff
        if kickoff is None:
            return False
        if kickoff.tzinfo is None:
            now = now.replace(tzinfo=None)
        return now < kickoff and self.status == "scheduled"


class Prediction(db.Model):
    __tablename__ = "predictions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    home_tip = db.Column(db.Integer, nullable=False)
    away_tip = db.Column(db.Integer, nullable=False)
    joker = db.Column(db.Boolean, default=False)
    points = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (db.UniqueConstraint("user_id", "match_id", name="uq_user_match"),)


class Setting(db.Model):
    __tablename__ = "settings"
    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, nullable=True)


class Comment(db.Model):
    __tablename__ = "comments"
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    text = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User")


class Badge(db.Model):
    __tablename__ = "badges"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300), nullable=False)
    icon = db.Column(db.String(10), default="🏅")
    color = db.Column(db.String(20), default="#fbbf24")

    # Trigger:
    #   manual          - nur Admin vergibt manuell
    #   first_tip       - 1. Tipp abgegeben
    #   tips_count      - X Tipps abgegeben (threshold)
    #   total_points    - X Punkte erreicht (threshold)
    #   exact_count     - X exakte Tipps (threshold)
    #   joker_exact     - 1x Joker mit exaktem Tipp eingelöst
    #   perfect_day     - alle Spiele eines Spieltags exakt
    trigger_type = db.Column(db.String(30), default="manual")
    threshold = db.Column(db.Integer, default=0)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class UserBadge(db.Model):
    __tablename__ = "user_badges"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    badge_id = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False, index=True)
    awarded_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    badge = db.relationship("Badge")


class SpecialPrediction(db.Model):
    """Sondertipps wie Meister, Torschützenkönig, Absteiger.
    Bei multi_team: answer ist JSON-Liste mit Team-Namen."""
    __tablename__ = "special_predictions"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("special_questions.id"), nullable=False, index=True)
    answer = db.Column(db.Text, nullable=False)
    points = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    competition = db.relationship("Competition")
    __table_args__ = (db.UniqueConstraint("user_id", "question_id", name="uq_user_question"),)


class SpecialQuestion(db.Model):
    __tablename__ = "special_questions"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=True, index=True)
    text = db.Column(db.String(300), nullable=False)
    description = db.Column(db.String(500), nullable=True)

    # Antworttyp:
    #   text       = Freitext (Default)
    #   choice     = Multiple-Choice (eigene Optionen)
    #   team       = Genau 1 Mannschaft aus den Bundesliga-Teams
    #   multi_team = Mehrere Mannschaften (z.B. Absteiger)
    #   yes_no     = Ja / Nein
    #   number     = Zahl (mit min/max)
    answer_type = db.Column(db.String(20), default="text", nullable=False)

    # Bei choice: JSON-Array eigener Optionen
    # Bei multi_team: JSON-Array korrekter Antworten (für correct_answer)
    options = db.Column(db.Text, nullable=True)

    # Min/Max für answer_type=number
    number_min = db.Column(db.Integer, nullable=True)
    number_max = db.Column(db.Integer, nullable=True)

    # Anzahl gewünschter Antworten bei multi_team (z.B. 3 Absteiger)
    multi_count = db.Column(db.Integer, default=1)

    # Korrekte Antwort:
    #   - bei multi_team: JSON-Liste
    #   - sonst: String (z.B. "Bayern", "ja", "42")
    correct_answer = db.Column(db.Text, nullable=True)

    deadline = db.Column(db.DateTime, nullable=False)
    points_value = db.Column(db.Integer, default=10)
    season = db.Column(db.String(20), default="2025/26")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    competition = db.relationship("Competition")


class Prize(db.Model):
    """Frei konfigurierbare Gewinne. Werden auf der /preise-Seite angezeigt."""
    __tablename__ = "prizes"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=True, index=True)
    rank = db.Column(db.Integer, nullable=False)            # Platz: 1, 2, 3, ... oder 0 für Sonderpreis
    title = db.Column(db.String(120), nullable=False)       # z.B. "1. Platz", "Schlechtester Tipper"
    description = db.Column(db.String(500), nullable=True)  # Kategorie-Beschreibung
    icon = db.Column(db.String(10), default="🏆")            # Emoji
    color = db.Column(db.String(20), default="#fbbf24")     # Hex-Farbe
    amount = db.Column(db.String(50), nullable=True)        # z.B. "60 €" oder "Pokal" oder "Bier-Gutschein"
    detail = db.Column(db.String(500), nullable=True)       # zusätzliche Beschreibung
    active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)           # für eigene Sortierung
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    competition = db.relationship("Competition")


class MatchdayWinner(db.Model):
    """Dokumentiert den Spieltagsieger pro Spieltag.
    Bei Gleichstand können mehrere User pro Spieltag eingetragen sein
    (geteilter Sieg). Wird nach jedem Sync automatisch neu berechnet."""
    __tablename__ = "matchday_winners"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=True, index=True)
    matchday = db.Column(db.Integer, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    points = db.Column(db.Integer, default=0)            # erzielte Punkte
    exact_count = db.Column(db.Integer, default=0)       # # exakte Tipps
    is_shared = db.Column(db.Boolean, default=False)     # geteilter Sieg
    season = db.Column(db.String(20), default="2025/26")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User")
    competition = db.relationship("Competition")
    __table_args__ = (
        db.UniqueConstraint("competition_id", "matchday", "user_id", "season", name="uq_comp_md_user_season"),
    )


class SeasonArchive(db.Model):
    """Ewige Tabelle: Saisonergebnisse werden hier persistent abgelegt."""
    __tablename__ = "season_archive"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    season = db.Column(db.String(20), nullable=False)
    rank = db.Column(db.Integer, nullable=False)
    points = db.Column(db.Integer, default=0)
    exact_count = db.Column(db.Integer, default=0)
    diff_count = db.Column(db.Integer, default=0)
    tendency_count = db.Column(db.Integer, default=0)
    wrong_count = db.Column(db.Integer, default=0)
    archived_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User")
    competition = db.relationship("Competition")
    __table_args__ = (db.UniqueConstraint("competition_id", "user_id", "season", name="uq_comp_user_season"),)


class NotificationLog(db.Model):
    """Merkt sich versendete Benachrichtigungen, damit Scheduler/Cron nicht spammt."""
    __tablename__ = "notification_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    channel = db.Column(db.String(20), nullable=False, index=True)  # email/push/telegram/whatsapp
    kind = db.Column(db.String(30), default="match_reminder", nullable=False, index=True)
    sent_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User")
    match = db.relationship("Match")
    __table_args__ = (
        db.UniqueConstraint("user_id", "match_id", "channel", "kind", name="uq_notification_once"),
    )


class AdminActivityLog(db.Model):
    """Audit-Trail fuer wichtige Admin-Aktionen."""
    __tablename__ = "admin_activity_log"
    id = db.Column(db.Integer, primary_key=True)
    admin_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(80), nullable=True, index=True)
    entity_id = db.Column(db.String(80), nullable=True, index=True)
    message = db.Column(db.String(500), nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    user_agent = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    admin = db.relationship("User")

    @property
    def meta(self):
        """Geparste Metadaten (dict) oder None bei leerem/ungueltigem JSON.

        Achtung: Nicht ``metadata`` nennen — das ueberschreibt das
        SQLAlchemy-Decl-MetaData-Attribut und bricht den Boot.
        """
        if not self.metadata_json:
            return None
        try:
            import json
            data = json.loads(self.metadata_json)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    @property
    def diff(self):
        """before/after-Diff aus den Metadaten (falls vorhanden)."""
        meta = self.meta
        if not meta:
            return None
        diff = meta.get("diff")
        return diff if isinstance(diff, dict) and diff else None


class SchemaMigration(db.Model):
    """Versionierte, app-interne DB-Migrationen fuer Hosting ohne SSH."""
    __tablename__ = "schema_migrations"
    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.String(300), nullable=True)
    success = db.Column(db.Boolean, default=True)
    message = db.Column(db.Text, nullable=True)
    applied_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class OptimizerRun(db.Model):
    """Gespeicherter Optimizer-Zustand (Tipp-Satz eines Spieltags) zum
    prospektiven Modellguete-Tracking. Wird nur von der Admin-Seite
    /admin/tip-optimizer geschrieben – fuer Teilnehmer unsichtbar.
    """
    __tablename__ = "optimizer_runs"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=False, index=True)
    matchday = db.Column(db.Integer, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    tips = db.relationship("OptimizerRunTip", backref="run",
                           lazy="dynamic", cascade="all, delete-orphan")


class OptimizerRunTip(db.Model):
    """Einzel-Tipp eines gespeicherten Optimizer-Zustands inkl. Modell-
    Ausgangaengen (EP, 1X2-Wahrscheinlichkeiten, Sicherheit, lambda, Quoten).
    """
    __tablename__ = "optimizer_run_tips"
    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.Integer, db.ForeignKey("optimizer_runs.id"), nullable=False, index=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    tip_h = db.Column(db.Integer, nullable=False)
    tip_a = db.Column(db.Integer, nullable=False)
    ep = db.Column(db.Float, nullable=True)
    p1 = db.Column(db.Float, nullable=True)
    px = db.Column(db.Float, nullable=True)
    p2 = db.Column(db.Float, nullable=True)
    pge2 = db.Column(db.Float, nullable=True)  # P(>= 2 Punkte) – "Sicherheit"
    pge3 = db.Column(db.Float, nullable=True)
    pex = db.Column(db.Float, nullable=True)
    lh = db.Column(db.Float, nullable=True)
    la = db.Column(db.Float, nullable=True)
    o1 = db.Column(db.Float, nullable=True)  # verwendete 1X2-Quoten (Konsens)
    ox = db.Column(db.Float, nullable=True)
    o2 = db.Column(db.Float, nullable=True)

    match = db.relationship("Match")


class OddsSnapshot(db.Model):
    """Ein gespeicherter Quoten-Stand eines Spiels (Zeitpunkt eines
    „Quoten online laden“-Abrufs). Dient der Quoten-Bewegungs-Karte und
    (V2) einem Backtest mit Odds-Anker. 0 € — nur eigene, abgerufene Werte."""
    __tablename__ = "odds_snapshots"
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey("competitions.id"), nullable=False, index=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    matchday = db.Column(db.Integer, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    o1 = db.Column(db.Float, nullable=True)
    ox = db.Column(db.Float, nullable=True)
    o2 = db.Column(db.Float, nullable=True)
    ou25 = db.Column(db.Float, nullable=True)
    btts = db.Column(db.Float, nullable=True)
    ou35 = db.Column(db.Float, nullable=True)
    source = db.Column(db.String(20), nullable=False, default="online")

    match = db.relationship("Match")
