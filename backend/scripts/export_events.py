"""Export the interaction log to CSV (dataset for a future recommender).
Run from backend/:  python -m scripts.export_events events.csv"""
import csv
import json
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Event


def main(path="events.csv"):
    with SessionLocal() as db, open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "created_at", "university_id", "type", "user_id", "team_id", "payload_json"])
        n = 0
        for e in db.scalars(select(Event).order_by(Event.id)):
            w.writerow([e.id, e.created_at.isoformat(), e.university_id, e.type, e.user_id, e.team_id, json.dumps(e.payload)])
            n += 1
    print(f"Wrote {n} events to {path}")


if __name__ == "__main__":
    main(*sys.argv[1:])
