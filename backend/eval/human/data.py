"""Load the hand-written scenarios and candidates into the shapes app.ai expects."""
from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace as NS

HERE = Path(__file__).parent


def _split(v: str) -> list[str]:
    return [s.strip() for s in (v or "").split(";") if s.strip()]


def _rows(name: str) -> list[dict]:
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="|"))


def scenarios() -> dict[str, NS]:
    out = {}
    for r in _rows("scenarios.csv"):
        owner = NS(id=-1, skills=_split(r["already_has"]), interests=[], bio="")
        out[r["id"]] = NS(id=r["id"], name=r["name"], description=r["description"],
                          required_skills=_split(r["required_skills"]), already_has=_split(r["already_has"]),
                          domain=r["domain"], tech_category=r["tech"], members=[NS(user=owner)])
    return out


def candidates() -> dict[str, NS]:
    return {r["id"]: NS(id=int(r["id"][1:]), key=r["id"], bio=r["bio"], skills=_split(r["skills"]),
                        interests=_split(r["interests"])) for r in _rows("candidates.csv")}
