from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from .. import ai
from ..db import get_db
from ..events import log_event
from ..limits import CLASSIFY, SUGGESTIONS, limiter, user_or_ip
from ..pagination import Page
from ..models import campus_today, now, Application, Block, Hackathon, Team, TeamMember, User
from ..schemas import ApplicationOut, ApplyIn, ClassifyIn, MemberOut, PublicUser, TeamIn, TeamOut, TeamPatch
from ..security import verified_user

router = APIRouter(tags=["teams"])


# ---------------------------------------------------------------- helpers
def blocked_ids(db: Session, uid: int) -> set[int]:
    rows = db.execute(select(Block.blocker_id, Block.blocked_id)
                      .where(or_(Block.blocker_id == uid, Block.blocked_id == uid))).all()
    return {b if a == uid else a for a, b in rows}


def get_team(db: Session, tid: int, user: User) -> Team:
    t = db.get(Team, tid, options=[selectinload(Team.members).selectinload(TeamMember.user)])
    if not t or t.university_id != user.university_id:
        raise HTTPException(404, "Team not found")
    if t.is_hidden and all(m.user_id != user.id for m in t.members):
        raise HTTPException(404, "Team not found")   # hidden by a moderator: only its members see it
    return t


class _Ctx:
    """Everything team_out needs that isn't on the Team row, loaded for MANY teams at once
    (2 queries total instead of 2 per team: audit D2)."""

    def __init__(self, db: Session, teams: list[Team], viewer: User):
        ids = [t.id for t in teams]
        hk_ids = {t.hackathon_id for t in teams}
        self.hk_names = dict(db.execute(select(Hackathon.id, Hackathon.name).where(Hackathon.id.in_(hk_ids))).all()) \
            if hk_ids else {}
        self.app_status = dict(db.execute(select(Application.team_id, Application.status).where(
            Application.user_id == viewer.id, Application.team_id.in_(ids))).all()) if ids else {}


def team_out(db: Session, t: Team, viewer: User, detail: bool = False, with_match: bool = True,
             ctx: _Ctx | None = None) -> TeamOut:
    ctx = ctx or _Ctx(db, [t], viewer)
    member_ids = {m.user_id for m in t.members}
    if viewer.id == t.owner_id:
        my = "owner"
    elif viewer.id in member_ids:
        my = "member"
    else:
        my = ctx.app_status.get(t.id)
    is_member = viewer.id in member_ids
    members = []
    if detail:
        members = [MemberOut(user=PublicUser.model_validate(m.user), role=m.role,
                             contact_handle=m.user.contact_handle if is_member else None) for m in t.members]
    base = {k: getattr(t, k) for k in ("id", "hackathon_id", "owner_id", "name", "description", "required_skills",
                                       "slots_open", "deadline", "domain", "tech_category", "status", "created_at")}
    return TeamOut(**base, **{
        "hackathon_name": ctx.hk_names.get(t.hackathon_id),
        "member_count": len(t.members),
        "members": members,
        "my_status": my,
        "match": ai.score_candidate(t, viewer) if with_match and not is_member else None,
    })


def app_out(a: Application, team: Team, reveal: bool = False, score: dict | None = None) -> ApplicationOut:
    return ApplicationOut.model_validate(a).model_copy(update={
        "user": PublicUser.model_validate(a.user), "team_name": team.name, "score": score,
        "contact_handle": a.user.contact_handle if reveal else None,
    })


# ---------------------------------------------------------------- AI
@router.post("/ai/classify")
@limiter.limit(CLASSIFY, key_func=user_or_ip)
def classify(request: Request, body: ClassifyIn, user: User = Depends(verified_user)):
    return ai.classify_idea(body.text)


# ---------------------------------------------------------------- teams
@router.get("/teams", response_model=list[TeamOut])
def list_teams(hackathon_id: int | None = None, skill: str | None = None, q: str | None = None,
               only_open: bool = True, sort: str = Query("match", pattern="^(match|new|deadline)$"),
               response: Response = None, page: Page = Depends(), user: User = Depends(verified_user),
               db: Session = Depends(get_db)):
    """Filtering happens in SQL where it can; the skill filter and "best fit" sort need every
    candidate team scored, so those run before the page is cut (embeddings are cached)."""
    stmt = (select(Team).options(selectinload(Team.members).selectinload(TeamMember.user))
            .where(Team.university_id == user.university_id, Team.is_hidden.is_(False)))
    if hackathon_id:
        stmt = stmt.where(Team.hackathon_id == hackathon_id)
    if only_open:
        stmt = stmt.where(Team.status == "open")
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(Team.name.ilike(like), Team.description.ilike(like)))
    blocked = blocked_ids(db, user.id)
    teams = [t for t in db.scalars(stmt) if t.owner_id not in blocked]
    if skill:
        s = ai.norm_skill(skill)
        teams = [t for t in teams if s in {ai.norm_skill(x) for x in t.required_skills}]
    if sort == "match":
        ctx = _Ctx(db, teams, user)
        outs = [team_out(db, t, user, ctx=ctx) for t in teams]
        outs.sort(key=lambda o: -(o.match or {"total": -1})["total"])
        return page.slice(outs, response)
    if sort == "deadline":
        teams.sort(key=lambda t: t.deadline or date.max)
    else:
        teams.sort(key=lambda t: t.created_at, reverse=True)
    teams = page.slice(teams, response)          # only score the teams on this page
    ctx = _Ctx(db, teams, user)
    return [team_out(db, t, user, ctx=ctx) for t in teams]


@router.post("/teams", response_model=TeamOut, status_code=201)
def create_team(body: TeamIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    hk = db.get(Hackathon, body.hackathon_id)
    if not hk or hk.university_id != user.university_id:
        raise HTTPException(404, "Hackathon not found")
    data = body.model_dump()
    if not data["domain"] or not data["tech_category"]:
        guess = ai.classify_idea(f"{body.name}. {body.description}") if len(body.description) >= 10 else None
        if guess:
            data["domain"] = data["domain"] or guess["domain"]
            data["tech_category"] = data["tech_category"] or guess["tech_category"]
    t = Team(**data, owner_id=user.id, university_id=user.university_id)
    t.members.append(TeamMember(user_id=user.id, role="owner"))
    db.add(t)
    db.flush()
    log_event(db, "team_created", user.university_id, user.id, t.id, required_skills=t.required_skills,
              domain=t.domain, tech_category=t.tech_category)
    db.commit()
    return team_out(db, get_team(db, t.id, user), user, detail=True)


@router.get("/teams/{tid}")
def team_detail(tid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    t = get_team(db, tid, user)
    if t.owner_id in blocked_ids(db, user.id):
        raise HTTPException(404, "Team not found")
    out = team_out(db, t, user, detail=True).model_dump()
    out["skill_gap"] = ai.skill_gap(t, [m.user for m in t.members])
    log_event(db, "team_view", user.university_id, user.id, t.id)
    db.commit()
    return out


@router.patch("/teams/{tid}", response_model=TeamOut)
def update_team(tid: int, body: TeamPatch, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    t = get_team(db, tid, user)
    if t.owner_id != user.id:
        raise HTTPException(403, "Only the team owner can edit")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("name") is None:
        changes.pop("name", None)
    slots = changes.get("slots_open", t.slots_open)
    status = changes.get("status", t.status)
    # The rules live here, not in the frontend (audit B5).
    if "slots_open" in changes and "status" not in changes:
        if t.status == "full" and slots > 0:
            status = "open"          # owner added a slot to a full team
        elif t.status == "open" and slots == 0:
            status = "full"          # owner removed the last slot
    if status == "open" and slots < 1:
        raise HTTPException(400, "An open team needs at least 1 open slot")
    changes["status"] = status
    for k, v in changes.items():
        setattr(t, k, v)
    db.commit()
    return team_out(db, t, user, detail=True)


@router.get("/me/teams", response_model=list[TeamOut])
def my_teams(user: User = Depends(verified_user), db: Session = Depends(get_db)):
    teams = db.scalars(select(Team).options(selectinload(Team.members).selectinload(TeamMember.user))
                       .join(TeamMember).where(TeamMember.user_id == user.id,
                                               Team.university_id == user.university_id)).unique().all()
    ctx = _Ctx(db, teams, user)
    return [team_out(db, t, user, detail=True, ctx=ctx) for t in teams]


# ---------------------------------------------------------------- applications
@router.post("/teams/{tid}/apply", response_model=ApplicationOut, status_code=201)
def apply(tid: int, body: ApplyIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    t = get_team(db, tid, user)
    if t.owner_id in blocked_ids(db, user.id):
        raise HTTPException(404, "Team not found")
    if t.status != "open" or t.slots_open < 1:
        raise HTTPException(400, "Team is not accepting applications")
    if t.deadline and t.deadline < campus_today():
        raise HTTPException(400, "Application deadline has passed")
    if any(m.user_id == user.id for m in t.members):
        raise HTTPException(400, "You are already in this team")
    existing = db.scalar(select(Application).where(Application.team_id == tid, Application.user_id == user.id))
    if existing and existing.status != "withdrawn":
        raise HTTPException(409, "You already applied")
    score = ai.score_candidate(t, user)
    if existing:
        existing.status, existing.message, existing.created_at, existing.decided_at = "pending", body.message, now(), None
        a = existing
    else:
        a = Application(team_id=tid, user_id=user.id, message=body.message, university_id=user.university_id)
        db.add(a)
    db.flush()
    log_event(db, "apply", user.university_id, user.id, tid, application_id=a.id, score=score)
    db.commit()
    return app_out(a, t, score=score)


@router.get("/teams/{tid}/applications", response_model=list[ApplicationOut])
def team_applications(tid: int, response: Response = None, page: Page = Depends(),
                      user: User = Depends(verified_user), db: Session = Depends(get_db)):
    t = get_team(db, tid, user)
    if t.owner_id != user.id:
        raise HTTPException(403, "Only the team owner can see applications")
    apps = db.scalars(select(Application).options(selectinload(Application.user))
                      .where(Application.team_id == tid, Application.status != "withdrawn")).all()
    blocked = blocked_ids(db, user.id)
    outs = [app_out(a, t, reveal=a.status == "accepted", score=ai.score_candidate(t, a.user))
            for a in apps if a.user_id not in blocked]
    order = {"pending": 0, "accepted": 1, "rejected": 2}
    outs.sort(key=lambda o: (order.get(o.status, 3), -o.score["total"]))
    return page.slice(outs, response)


def _owned_app(aid: int, user: User, db: Session) -> tuple[Application, Team]:
    a = db.get(Application, aid)
    if not a or a.university_id != user.university_id:
        raise HTTPException(404, "Application not found")
    t = get_team(db, a.team_id, user)
    if t.owner_id != user.id:
        raise HTTPException(403, "Only the team owner can decide")
    if a.status != "pending":
        raise HTTPException(400, f"Application is already {a.status}")
    return a, t


def _decide(db: Session, a: Application, status: str) -> None:
    """Move a PENDING application to `status` atomically. If two requests race (two tabs, a
    double click), only one UPDATE matches `status = 'pending'`; the other changes 0 rows."""
    res = db.execute(update(Application).where(Application.id == a.id, Application.status == "pending")
                     .values(status=status, decided_at=now()).execution_options(synchronize_session=False))
    if res.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Application was already decided")


def claim_slot(db: Session, team_id: int) -> bool:
    """Take one open slot atomically (audit S10). The check and the decrement are ONE statement,
    so two concurrent accepts can't both see "1 slot left": the database serialises the row
    update and the loser's WHERE no longer matches. Marks the team full when the last slot goes."""
    res = db.execute(update(Team).where(Team.id == team_id, Team.slots_open > 0)
                     .values(slots_open=Team.slots_open - 1,
                             status=case((Team.slots_open == 1, "full"), else_=Team.status))
                     .execution_options(synchronize_session=False))
    return res.rowcount == 1


@router.post("/applications/{aid}/accept", response_model=ApplicationOut)
def accept(aid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    a, t = _owned_app(aid, user, db)
    if not claim_slot(db, t.id):
        db.rollback()
        raise HTTPException(409, "No open slots left")
    _decide(db, a, "accepted")
    db.add(TeamMember(team_id=t.id, user_id=a.user_id, role="member"))
    db.flush()
    db.refresh(a)
    db.refresh(t)
    score = ai.score_candidate(t, a.user)
    log_event(db, "accept", user.university_id, a.user_id, t.id, application_id=a.id, decided_by=user.id, score=score)
    db.commit()
    return app_out(a, t, reveal=True, score=score)


@router.post("/applications/{aid}/reject", response_model=ApplicationOut)
def reject(aid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    a, t = _owned_app(aid, user, db)
    _decide(db, a, "rejected")
    db.refresh(a)
    score = ai.score_candidate(t, a.user)
    log_event(db, "reject", user.university_id, a.user_id, t.id, application_id=a.id, decided_by=user.id, score=score)
    db.commit()
    return app_out(a, t, score=score)


@router.post("/applications/{aid}/withdraw", response_model=ApplicationOut)
def withdraw(aid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    a = db.get(Application, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Application not found")
    if a.status != "pending":
        raise HTTPException(400, f"Application is already {a.status}")
    a.status = "withdrawn"
    log_event(db, "withdraw", user.university_id, user.id, a.team_id, application_id=a.id)
    db.commit()
    return app_out(a, db.get(Team, a.team_id))


@router.get("/me/applications", response_model=list[ApplicationOut])
def my_applications(response: Response = None, page: Page = Depends(), user: User = Depends(verified_user),
                    db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(Application).where(Application.user_id == user.id))
    apps = db.scalars(page.apply(select(Application).options(selectinload(Application.user), selectinload(Application.team))
                                 .where(Application.user_id == user.id)
                                 .order_by(Application.created_at.desc(), Application.id.desc()), total, response)).all()
    owner_ids = {a.team.owner_id for a in apps if a.status == "accepted"}
    handles = dict(db.execute(select(User.id, User.contact_handle).where(User.id.in_(owner_ids))).all()) \
        if owner_ids else {}
    out = []
    for a in apps:
        o = app_out(a, a.team)
        if a.status == "accepted":  # reveal the team owner's contact to the accepted applicant
            o = o.model_copy(update={"contact_handle": handles.get(a.team.owner_id)})
        out.append(o)
    return out


# ---------------------------------------------------------------- suggestions
@router.get("/teams/{tid}/suggestions")
@limiter.limit(SUGGESTIONS, key_func=user_or_ip)
def suggestions(request: Request, tid: int, limit: int = Query(10, le=50),
                mode: str = Query("rank", pattern="^(rank|complete)$"), user: User = Depends(verified_user),
                db: Session = Depends(get_db)):
    """Owner-only: students at the same university ranked by fit (contacts NOT revealed).
    mode=complete returns a small SET of people who together cover the team's skill gap."""
    t = get_team(db, tid, user)
    if t.owner_id != user.id:
        raise HTTPException(403, "Only the team owner can see suggestions")
    applied = set(db.scalars(select(Application.user_id).where(Application.team_id == tid)))
    exclude = {m.user_id for m in t.members} | blocked_ids(db, user.id) | applied
    users = db.scalars(select(User).where(User.university_id == user.university_id, User.is_verified.is_(True),
                                          User.is_suspended.is_(False), User.deleted_at.is_(None))).all()
    if mode == "complete":
        pool = [u for u in users if u.id not in exclude and u.skills]
        res = ai.complete_team(t, pool)
        res["picks"] = [{**p, "user": PublicUser.model_validate(p["user"]).model_dump()} for p in res["picks"]]
        return res
    ranked = sorted(({"user": PublicUser.model_validate(u).model_dump(), "score": ai.score_candidate(t, u)}
                     for u in users if u.id not in exclude and u.skills), key=lambda r: -r["score"]["total"])
    return ranked[:limit]
