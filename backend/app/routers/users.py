from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..ai import SKILLS
from ..config import settings
from ..db import get_db
from ..models import User
from ..schemas import MeOut, ProfileIn, PublicUser
from ..security import current_user, verified_user

router = APIRouter(tags=["users"])


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return MeOut.model_validate(user).model_copy(update={"is_admin": settings.is_admin_email(user.email)})


@router.put("/me", response_model=MeOut)
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    return user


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
