from datetime import date, datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth ----
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)


class VerifyIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendIn(BaseModel):
    email: EmailStr


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


def clean_tags(values: list[str] | None, max_items: int = 30, max_len: int = 50) -> list[str] | None:
    """Trim, drop blanks, de-duplicate case-insensitively, cap length and count. One rule for
    profile skills/interests and team skills (audit B4: team skills used to be unbounded)."""
    if values is None:
        return None
    seen, out = set(), []
    for v in values:
        v = (v or "").strip()[:max_len]
        if v and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out[:max_items]


# ---- users ----
class ProfileIn(BaseModel):
    name: str | None = Field(None, max_length=120)
    year: int | None = Field(None, ge=1, le=6)
    department: str | None = Field(None, max_length=120)
    bio: str | None = Field(None, max_length=2000)
    skills: list[str] | None = None
    interests: list[str] | None = None
    github_username: str | None = Field(None, max_length=100, pattern=r"^[A-Za-z0-9-]*$")
    contact_handle: str | None = Field(None, max_length=200)

    @field_validator("skills", "interests")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v)


class PublicUser(ORM):
    id: int
    name: str
    year: int | None
    department: str | None
    bio: str
    skills: list[str]
    interests: list[str]
    github_username: str | None


class MeOut(PublicUser):
    email: str
    is_verified: bool
    university_id: int
    contact_handle: str | None
    is_admin: bool = False


# ---- hackathons ----
class HackathonIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    url: str | None = Field(None, max_length=300)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("url")
    @classmethod
    def _http_only(cls, v: str | None) -> str | None:
        # Blocks javascript:/data: links that would run in other students' browsers
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return v or None


class HackathonOut(ORM):
    id: int
    name: str
    description: str
    url: str | None
    start_date: date | None
    end_date: date | None
    team_count: int = 0


# ---- teams ----
class TeamIn(BaseModel):
    hackathon_id: int
    name: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    required_skills: list[str] = []
    slots_open: int = Field(1, ge=1, le=10)
    deadline: date | None = None
    domain: str | None = Field(None, max_length=80)
    tech_category: str | None = Field(None, max_length=80)

    @field_validator("required_skills")
    @classmethod
    def _skills(cls, v):
        return clean_tags(v, max_items=15)


class TeamPatch(BaseModel):
    """Owner edits. Every field optional; the endpoint checks the combined result (audit B1/B5)."""
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    required_skills: list[str] | None = None
    slots_open: int | None = Field(None, ge=0, le=10)
    deadline: date | None = None
    domain: str | None = Field(None, max_length=80)
    tech_category: str | None = Field(None, max_length=80)
    status: Literal["open", "full", "closed"] | None = None

    @field_validator("required_skills")
    @classmethod
    def _skills(cls, v):
        return clean_tags(v, max_items=15)


class MemberOut(BaseModel):
    user: PublicUser
    role: str
    contact_handle: str | None = None  # only revealed to fellow members


class TeamOut(ORM):
    id: int
    hackathon_id: int
    owner_id: int
    name: str
    description: str
    required_skills: list[str]
    slots_open: int
    deadline: date | None
    domain: str | None
    tech_category: str | None
    status: str
    created_at: datetime
    hackathon_name: str | None = None
    member_count: int = 0
    members: list[MemberOut] = []
    my_status: str | None = None  # owner | member | pending | rejected | None
    match: dict | None = None     # viewer's fit score vs this team


# ---- applications ----
class ApplyIn(BaseModel):
    message: str = Field("", max_length=1000)


class ApplicationOut(ORM):
    id: int
    team_id: int
    status: str
    message: str
    created_at: datetime
    user: PublicUser | None = None
    team_name: str | None = None
    score: dict | None = None
    contact_handle: str | None = None


# ---- moderation ----
class ReportIn(BaseModel):
    target_user_id: int | None = None
    target_team_id: int | None = None
    reason: str = Field(min_length=3, max_length=1000)


# ---- AI ----
class ClassifyIn(BaseModel):
    text: str = Field(min_length=10, max_length=4000)
