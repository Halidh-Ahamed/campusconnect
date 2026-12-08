from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Hackathon, Team, User
from ..pagination import Page
from ..schemas import HackathonIn, HackathonOut
from ..security import verified_user

router = APIRouter(prefix="/hackathons", tags=["hackathons"])


def _team_counts(db: Session, ids: list[int]) -> dict[int, int]:
    """Active team count per hackathon in ONE grouped query (no per-row count: audit D2)."""
    if not ids:
        return {}
    return dict(db.execute(select(Team.hackathon_id, func.count()).where(
        Team.hackathon_id.in_(ids), Team.status != "closed", Team.is_hidden.is_(False)).group_by(Team.hackathon_id)).all())


def _out(h: Hackathon, db: Session, counts: dict[int, int] | None = None) -> HackathonOut:
    counts = _team_counts(db, [h.id]) if counts is None else counts
    return HackathonOut.model_validate(h).model_copy(update={"team_count": counts.get(h.id, 0)})


@router.get("", response_model=list[HackathonOut])
def list_hackathons(response: Response = None, page: Page = Depends(), user: User = Depends(verified_user),
                    db: Session = Depends(get_db)):
    mine = Hackathon.university_id == user.university_id
    total = db.scalar(select(func.count()).select_from(Hackathon).where(mine))
    rows = db.scalars(page.apply(select(Hackathon).where(mine)
                                 .order_by(Hackathon.start_date.is_(None), Hackathon.start_date, Hackathon.id),
                                 total, response)).all()
    counts = _team_counts(db, [h.id for h in rows])
    return [_out(h, db, counts) for h in rows]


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
