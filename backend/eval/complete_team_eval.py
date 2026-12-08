"""Offline check for "Complete your team": greedy set vs individual top-k.

For each team and k in (2, 3): skill-gap coverage of
  - individual top-k by the app's fit score (what the suggestions list shows today)
  - the greedy set from ai.complete_team(slots=k)
Datasets: the synthetic teams from matching_eval, and the 30 hand-written scenarios in
eval/human (all 60 candidates as the pool). Human relevance of the sets needs the labels
(eval/human); until then this answers only "does the set cover more of the gap?".

Run from backend/:  python -m eval.complete_team_eval
"""
from __future__ import annotations

import json
import random

import numpy as np

from app import ai
from app.ai import norm_skill

from . import matching_eval as me
from .human.data import candidates, scenarios

OUT = me.OUT


def coverage(team, users) -> float:
    gap = {norm_skill(s) for s in team.required_skills} - ai._team_has(team)
    got = set().union(*[{norm_skill(s) for s in u.skills} for u in users]) if users else set()
    return len(gap & got) / len(gap) if gap else 1.0


def compare(team, pool, k) -> tuple[float, float]:
    top = sorted(pool, key=lambda u: -ai.score_candidate(team, u)["total"])[:k]
    greedy = [p["user"] for p in ai.complete_team(team, pool, slots=k)["picks"]]
    return coverage(team, top), coverage(team, greedy)


def run() -> dict:
    datasets = {}
    syn = []
    for seed in (1, 2, 3):
        rng = random.Random(seed)
        for t in range(30):
            info = me.make_team(t + 1, rng)
            syn.append((info[0], [u for u, _ in me.make_pool(info, rng)]))
    datasets["synthetic (90 teams x 40 candidates)"] = syn
    cands = list(candidates().values())
    datasets["hand-written scenarios (30 x 60)"] = [(t, cands) for t in scenarios().values()]
    res = {}
    for name, items in datasets.items():
        for k in (2, 3):
            pairs = [compare(t, pool, k) for t, pool in items]
            top, gr = zip(*pairs)
            res[f"{name}, k={k}"] = {"top_k": float(np.mean(top)), "greedy": float(np.mean(gr)),
                                     "greedy_wins": int(sum(g > t for t, g in pairs)),
                                     "greedy_loses": int(sum(g < t for t, g in pairs)), "teams": len(pairs)}
    return res


def render(r: dict) -> str:
    lines = ["# Complete your team: greedy set vs individual top-k", "",
             f"Embedding: `{ai.embedder().method}`. Metric: share of the team's skill gap covered.", "",
             "| Dataset | top-k coverage | greedy coverage | greedy better / worse (teams) |", "|---|---|---|---|"]
    for k, x in r.items():
        lines.append(f"| {k} | {x['top_k']:.2f} | {x['greedy']:.2f} | {x['greedy_wins']} / {x['greedy_loses']} of {x['teams']} |")
    return "\n".join(lines) + "\n"


def main():
    r = run()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "complete_team.json").write_text(json.dumps(r, indent=2))
    (OUT / "complete_team.md").write_text(render(r))
    print(render(r))


if __name__ == "__main__":
    main()
