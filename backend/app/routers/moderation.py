from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..events import log_event
from ..limits import REPORTS, limiter, user_or_ip
from ..models import Block, Report, Team, User
from ..schemas import ReportIn
from ..security import verified_user

router = APIRouter(tags=["moderation"])


@router.post("/reports", status_code=201)
@limiter.limit(REPORTS, key_func=user_or_ip)
def report(request: Request, body: ReportIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    if not body.target_user_id and not body.target_team_id:
        raise HTTPException(400, "Report a user or a team")
    if body.target_user_id and not db.get(User, body.target_user_id):
        raise HTTPException(404, "User not found")
    if body.target_team_id and not db.get(Team, body.target_team_id):
        raise HTTPException(404, "Team not found")
    r = Report(**body.model_dump(), reporter_id=user.id, university_id=user.university_id)
    db.add(r)
    log_event(db, "report", user.university_id, user.id, body.target_team_id, target_user_id=body.target_user_id)
    db.commit()
    return {"id": r.id, "message": "Thanks, the report was recorded."}


@router.post("/blocks/{uid}", status_code=201)
def block(uid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    if uid == user.id or not db.get(User, uid):
        raise HTTPException(400, "Invalid user")
    if not db.scalar(select(Block).where(Block.blocker_id == user.id, Block.blocked_id == uid)):
        db.add(Block(blocker_id=user.id, blocked_id=uid))
        db.commit()
    return {"blocked": uid}


@router.delete("/blocks/{uid}")
def unblock(uid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    db.execute(delete(Block).where(Block.blocker_id == user.id, Block.blocked_id == uid))
    db.commit()
    return {"unblocked": uid}


@router.get("/blocks")
def my_blocks(user: User = Depends(verified_user), db: Session = Depends(get_db)):
    rows = db.execute(select(User.id, User.name).join(Block, Block.blocked_id == User.id)
                      .where(Block.blocker_id == user.id)).all()
    return [{"id": i, "name": n} for i, n in rows]
