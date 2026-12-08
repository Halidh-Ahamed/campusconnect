"""Campus moderation. Admins are listed in ADMIN_EMAILS and only ever see their own
university. Every action is reversible (unsuspend / unhide) and logged in `events`."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..events import log_event
from ..models import Report, Team, User, now
from ..pagination import Page
from ..security import admin_user

router = APIRouter(prefix="/admin", tags=["admin"])


class ResolveIn(BaseModel):
    action: Literal["dismiss", "hide_team", "suspend_user"]
    note: str = Field("", max_length=1000)


def _report(db: Session, rid: int, admin: User) -> Report:
    r = db.get(Report, rid)
    if not r or r.university_id != admin.university_id:
        raise HTTPException(404, "Report not found")
    return r


def _user(db: Session, uid: int, admin: User) -> User:
    u = db.get(User, uid)
    if not u or u.university_id != admin.university_id:
        raise HTTPException(404, "User not found")
    return u


def _team(db: Session, tid: int, admin: User) -> Team:
    t = db.get(Team, tid)
    if not t or t.university_id != admin.university_id:
        raise HTTPException(404, "Team not found")
    return t


@router.get("/reports")
def list_reports(status: Literal["open", "resolved", "all"] = Query("open"), response: Response = None,
                 page: Page = Depends(), admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    where = [Report.university_id == admin.university_id]
    if status != "all":
        where.append(Report.status == status)
    total = db.scalar(select(func.count()).select_from(Report).where(*where))
    rows = db.scalars(page.apply(select(Report).where(*where).order_by(Report.created_at.desc(), Report.id.desc()),
                                 total, response)).all()
    uids = {i for r in rows for i in (r.reporter_id, r.target_user_id) if i}
    tids = {r.target_team_id for r in rows if r.target_team_id}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(uids)))} if uids else {}
    teams = {t.id: t for t in db.scalars(select(Team).where(Team.id.in_(tids)))} if tids else {}

    def who(uid):
        u = users.get(uid)
        return {"id": u.id, "name": u.name, "is_suspended": u.is_suspended} if u else None

    def team(tid):
        t = teams.get(tid)
        return {"id": t.id, "name": t.name, "is_hidden": t.is_hidden} if t else None

    return [{"id": r.id, "reason": r.reason, "status": r.status, "created_at": r.created_at,
             "reporter": who(r.reporter_id), "target_user": who(r.target_user_id), "target_team": team(r.target_team_id),
             "resolution": r.resolution, "resolution_note": r.resolution_note, "resolved_at": r.resolved_at}
            for r in rows]


@router.post("/reports/{rid}/resolve")
def resolve(rid: int, body: ResolveIn, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    r = _report(db, rid, admin)
    if r.status != "open":
        raise HTTPException(400, "Report is already resolved")
    if body.action == "hide_team":
        if not r.target_team_id:
            raise HTTPException(400, "This report is not about a team")
        _team(db, r.target_team_id, admin).is_hidden = True
    elif body.action == "suspend_user":
        if not r.target_user_id:
            raise HTTPException(400, "This report is not about a user")
        target = _user(db, r.target_user_id, admin)
        if target.id == admin.id or settings.is_admin_email(target.email):
            raise HTTPException(400, "Moderators can't be suspended here")
        target.is_suspended = True
    r.status, r.resolution, r.resolution_note = "resolved", body.action, body.note
    r.resolved_by, r.resolved_at = admin.id, now()
    log_event(db, "admin_action", admin.university_id, admin.id, r.target_team_id, action=body.action,
              report_id=r.id, target_user_id=r.target_user_id, note=body.note)
    db.commit()
    return {"id": r.id, "status": r.status, "resolution": r.resolution}


@router.post("/users/{uid}/unsuspend")
def unsuspend(uid: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    u = _user(db, uid, admin)
    u.is_suspended = False
    log_event(db, "admin_action", admin.university_id, admin.id, action="unsuspend", target_user_id=uid)
    db.commit()
    return {"id": uid, "is_suspended": False}


@router.post("/teams/{tid}/unhide")
def unhide(tid: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    t = _team(db, tid, admin)
    t.is_hidden = False
    log_event(db, "admin_action", admin.university_id, admin.id, tid, action="unhide")
    db.commit()
    return {"id": tid, "is_hidden": False}
