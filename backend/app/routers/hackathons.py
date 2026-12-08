from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Hackathon, Team, User
from ..schemas import HackathonIn, HackathonOut
from ..security import verified_user

router = APIRouter(prefix="/hackathons", tags=["hackathons"])


def _out(h: Hackathon, db: Session) -> HackathonOut:
    n = db.scalar(select(func.count()).select_from(Team).where(Team.hackathon_id == h.id, Team.status != "closed"))
    return HackathonOut.model_validate(h).model_copy(update={"team_count": n or 0})


@router.get("", response_model=list[HackathonOut])
def list_hackathons(user: User = Depends(verified_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Hackathon).where(Hackathon.university_id == user.university_id)
                      .order_by(Hackathon.start_date.is_(None), Hackathon.start_date))
    return [_out(h, db) for h in rows]


@router.post("", response_model=HackathonOut, status_code=201)
def create_hackathon(body: HackathonIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    h = Hackathon(**body.model_dump(), university_id=user.university_id, created_by=user.id)
    db.add(h)
    db.commit()
    return _out(h, db)


@router.get("/{hid}", response_model=HackathonOut)
def get_hackathon(hid: int, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    h = db.get(Hackathon, hid)
    if not h or h.university_id != user.university_id:
        raise HTTPException(404, "Hackathon not found")
    return _out(h, db)
