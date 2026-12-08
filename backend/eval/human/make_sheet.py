"""Generate the labelling sheet: 30 scenarios x 10 candidates = 300 pairs.

Candidate choice per scenario uses ONLY simple, model-free rules (so the sheet is not
biased toward the app's own ranker): 4 candidates who share at least one missing skill,
1 who shares nothing (a clear negative), the rest random. Rows are shuffled and no
scores are shown. Deterministic (seed 42) so every annotator gets the same sheet.

Run from backend/:  python -m eval.human.make_sheet
Writes eval/human/sheet.csv. Each annotator copies it to eval/human/labels/<name>.csv.
"""
from __future__ import annotations

import csv
import random

from app.ai import norm_skill

from .data import HERE, candidates, scenarios

PER_SCENARIO = 10
SEED = 42


def pick(team, cands, rng) -> list[str]:
    missing = {norm_skill(s) for s in team.required_skills} - {norm_skill(s) for s in team.already_has}
    overlap = [k for k, c in cands.items() if missing & {norm_skill(s) for s in c.skills}]
    none = [k for k, c in cands.items() if not ({norm_skill(s) for s in team.required_skills} & {norm_skill(s) for s in c.skills})]
    chosen = rng.sample(sorted(overlap), min(4, len(overlap)))
    rest = [k for k in sorted(none) if k not in chosen]
    if rest:
        chosen.append(rng.choice(rest))
    others = [k for k in sorted(cands) if k not in chosen]
    chosen += rng.sample(others, PER_SCENARIO - len(chosen))
    return chosen


def build() -> list[dict]:
    rng = random.Random(SEED)
    scen, cands = scenarios(), candidates()
    rows = []
    for sid, t in scen.items():
        for cid in pick(t, cands, rng):
            c = cands[cid]
            rows.append({"pair_id": f"{sid}-{cid}", "team": t.name, "idea": t.description,
                         "team_needs": "; ".join(t.required_skills), "team_already_has": "; ".join(t.already_has),
                         "candidate_bio": c.bio, "candidate_skills": "; ".join(c.skills),
                         "candidate_interests": "; ".join(c.interests), "grade": ""})
    rng.shuffle(rows)
    return rows


def main():
    rows = build()
    fields = list(rows[0])
    with open(HERE / "sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} pairs to {HERE / 'sheet.csv'}")


if __name__ == "__main__":
    main()
