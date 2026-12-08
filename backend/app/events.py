from sqlalchemy.orm import Session

from .models import Event


def log_event(db: Session, type: str, university_id: int, user_id: int | None = None,
              team_id: int | None = None, **payload) -> None:
    """Append an interaction event (committed with the caller's transaction)."""
    db.add(Event(type=type, university_id=university_id, user_id=user_id, team_id=team_id, payload=payload))
