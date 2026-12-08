from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from .. import github
from ..ai import SKILLS
from ..limits import GITHUB, limiter, user_or_ip
from ..config import settings
from ..db import get_db
from ..events import log_event
from ..models import Application, Block, Team, TeamMember, User, now
from ..schemas import MeOut, ProfileIn, PublicUser
from ..security import current_user, verify_password, verified_user

router = APIRouter(tags=["users"])


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return _me_out(user)


def _me_out(user: User) -> MeOut:
    return MeOut.model_validate(user).model_copy(update={"is_admin": settings.is_admin_email(user.email)})


@router.put("/me", response_model=MeOut)
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    return _me_out(user)


class DeleteMeIn(BaseModel):
    password: str


@router.delete("/me", status_code=204)
def delete_me(body: DeleteMeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete my account (audit D4; right to erasure under India's DPDP Act).

    Personal data is erased, but the row stays as "Deleted user" so foreign keys and the
    anonymous event log stay valid (a hard DELETE would orphan or cascade through other
    people's teams and applications). The email is freed so the student can sign up again."""
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(403, "Wrong password")
    # Pending applications are withdrawn
    for a in db.scalars(select(Application).where(Application.user_id == user.id, Application.status == "pending")):
        a.status = "withdrawn"
    # Leave teams I joined: the slot opens again
    for m in db.scalars(select(TeamMember).where(TeamMember.user_id == user.id, TeamMember.role != "owner")):
        t = db.get(Team, m.team_id)
        t.slots_open += 1
        if t.status == "full":
            t.status = "open"
        db.delete(m)
    # Teams I own are closed (other members keep their membership record)
    for t in db.scalars(select(Team).where(Team.owner_id == user.id)):
        t.status = "closed"
    db.execute(delete(Block).where(or_(Block.blocker_id == user.id, Block.blocked_id == user.id)))
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.name, user.bio, user.skills, user.interests = "Deleted user", "", [], []
    user.year = user.department = user.github_username = user.contact_handle = None
    user.password_hash, user.pending_password_hash, user.verify_code_hash = "!", None, None
    user.deleted_at = now()
    log_event(db, "account_deleted", user.university_id, user.id)
    db.commit()


@router.get("/users/{user_id}", response_model=PublicUser)
def get_user(user_id: int, viewer: User = Depends(verified_user), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or u.university_id != viewer.university_id:
        raise HTTPException(404, "User not found")
    return u


@router.get("/skills")
def skill_vocab():
    """Suggested skill names for the profile/team forms (free text is also allowed)."""
    return sorted(SKILLS)


@router.get("/github")
@limiter.limit(GITHUB, key_func=user_or_ip)
def github_summary(request: Request, username: str = Query(max_length=39, pattern=r"^[A-Za-z0-9-]+$"),
                   _: User = Depends(verified_user)):
    """Languages and recent repos for a GitHub username (server-side, cached for an hour)."""
    try:
        data = github.summary(username)
    except github.GitHubUnavailable:
        raise HTTPException(503, "GitHub is unavailable right now, try again later")
    if data is None:
        raise HTTPException(404, "GitHub user not found")
    return data
