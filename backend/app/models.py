"""Database models. Every tenant-scoped table carries university_id for multi-university expansion."""
from datetime import date, datetime, timezone

from sqlalchemy import JSON, false, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    """Naive UTC timestamp (portable across SQLite and Postgres)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def campus_today() -> date:
    """Today's date where the students are (APP_TIMEZONE, default Asia/Kolkata), not on the
    server: a Render box runs in UTC, 5.5 h behind IST, so deadlines closed late (audit D6)."""
    from zoneinfo import ZoneInfo

    from .config import settings
    return datetime.now(ZoneInfo(settings.app_timezone)).date()


class University(Base):
    __tablename__ = "universities"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email_domain: Mapped[str] = mapped_column(String(120), unique=True, index=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    name: Mapped[str] = mapped_column(String(120))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    # Email verification: only an HMAC of the code is stored; it expires and allows few attempts.
    verify_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verify_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verify_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    verify_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    codes_sent_in_window: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    code_window_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Set when someone re-registers an unverified email; applied only after that code is verified.
    pending_password_hash: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Per-account login throttling (survives restarts, unlike the in-memory IP limits)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    first_failed_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    login_locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    bio: Mapped[str] = mapped_column(Text, default="")
    skills: Mapped[list] = mapped_column(JSON, default=list)
    interests: Mapped[list] = mapped_column(JSON, default=list)
    github_username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_handle: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Moderation / account lifecycle (migration 0005)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Hackathon(Base):
    __tablename__ = "hackathons"
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Team(Base):
    __tablename__ = "teams"
    # Last line of defence if a future bug slips past the API (audit D5); migration 0004.
    __table_args__ = (CheckConstraint("slots_open >= 0", name="ck_teams_slots_nonneg"),
                      CheckConstraint("status IN ('open', 'full', 'closed')", name="ck_teams_status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    slots_open: Mapped[int] = mapped_column(Integer, default=1)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tech_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | full | closed
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # hidden by a moderator
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    members: Mapped[list["TeamMember"]] = relationship(back_populates="team", cascade="all, delete-orphan")


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="member")  # owner | member
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    team: Mapped[Team] = relationship(back_populates="members")
    user: Mapped[User] = relationship()


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),
                      CheckConstraint("status IN ('pending', 'accepted', 'rejected', 'withdrawn')",
                                      name="ck_applications_status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | accepted | rejected | withdrawn
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship()
    team: Mapped[Team] = relationship()


class Block(Base):
    __tablename__ = "blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    blocker_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    blocked_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    target_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    resolution: Mapped[str | None] = mapped_column(String(20), nullable=True)  # dismiss | hide_team | suspend_user
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_reports_resolved_by"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Event(Base):
    """Interaction log: raw material for a future learned recommender (apply/accept/reject/view)."""
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(40), index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
