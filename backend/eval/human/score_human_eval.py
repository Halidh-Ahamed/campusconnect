"""Score the rankers against human grades.

Inputs: eval/human/labels/<annotator>.csv (copies of sheet.csv with the `grade` column
filled 0-3). Needs at least 1 file; agreement needs at least 2.

Outputs (docs/results/human_eval.md + .json):
  - inter-annotator agreement: quadratic-weighted Cohen's kappa for every annotator pair
    (weighted because 2-vs-3 is a smaller disagreement than 0-vs-3)
  - NDCG@5 and P@5 (relevant = mean grade >= 2) of each ranker, per scenario, using the
    MEAN human grade as ground truth. Each scenario has 10 candidates.

Rankers: random, skill-overlap count, app score with breadth cap / none / soft,
embedding similarity only. This is what decides the breadth penalty (plan step 5).

Run from backend/:  python -m eval.human.score_human_eval
"""
from __future__ import annotations

import csv
import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from app import ai
from app.ai import norm_skill

from .data import HERE, candidates, scenarios

OUT = HERE.parent.parent.parent / "docs" / "results"
LABELS = HERE / "labels"


def weighted_kappa(a: list[int], b: list[int], k: int = 4) -> float:
    """Quadratic-weighted Cohen's kappa for grades 0..k-1."""
    a, b = np.asarray(a), np.asarray(b)
    obs = np.zeros((k, k))
    for x, y in zip(a, b):
        obs[x, y] += 1
    exp = np.outer(obs.sum(1), obs.sum(0)) / obs.sum()
    w = np.array([[(i - j) ** 2 for j in range(k)] for i in range(k)]) / (k - 1) ** 2
    denom = (w * exp).sum()
    return float(1 - (w * obs).sum() / denom) if denom else 1.0


def ndcg(grades_ranked: list[float], k: int) -> float:
    g = np.array(grades_ranked[:k], dtype=float)
    disc = np.log2(np.arange(2, len(g) + 2))
    dcg = ((2 ** g - 1) / disc).sum()
    ideal = np.array(sorted(grades_ranked, reverse=True)[:k], dtype=float)
    idcg = ((2 ** ideal - 1) / np.log2(np.arange(2, len(ideal) + 2))).sum()
    return float(dcg / idcg) if idcg else 0.0


def load_labels(folder: Path = LABELS) -> dict[str, dict[str, int]]:
    """{annotator: {pair_id: grade}}; blank grades are skipped, anything else must be 0-3."""
    out = {}
    for path in sorted(folder.glob("*.csv")):
        grades = {}
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                g = (row.get("grade") or "").strip()
                if not g:
                    continue
                if g not in {"0", "1", "2", "3"}:
                    raise ValueError(f"{path.name}: pair {row['pair_id']} has grade {g!r} (must be 0-3)")
                grades[row["pair_id"]] = int(g)
        if grades:
            out[path.stem] = grades
    return out


def _skill_overlap(t, u):
    return len({norm_skill(s) for s in u.skills} & {norm_skill(s) for s in t.required_skills})


def rankers(seed: int = 0) -> dict:
    rng = random.Random(seed)
    return {
        "random": lambda t, u: rng.random(),
        "skill-overlap count": _skill_overlap,
        "app score, breadth=cap (current)": lambda t, u: ai.score_candidate(t, u, "cap")["total"],
        "app score, breadth=none": lambda t, u: ai.score_candidate(t, u, "none")["total"],
        "app score, breadth=soft": lambda t, u: ai.score_candidate(t, u, "soft")["total"],
        "embedding similarity only": lambda t, u: ai.score_candidate(t, u)["raw_cosine"],
    }


def evaluate(labels: dict[str, dict[str, int]]) -> dict:
    names = sorted(labels)
    agreement = {f"{a} vs {b}": round(weighted_kappa(*zip(*[(labels[a][p], labels[b][p])
                                                           for p in labels[a] if p in labels[b]])), 3)
                 for a, b in itertools.combinations(names, 2)
                 if set(labels[a]) & set(labels[b])}
    mean = defaultdict(list)
    for grades in labels.values():
        for p, g in grades.items():
            mean[p].append(g)
    by_scen = defaultdict(list)
    for p, gs in mean.items():
        sid, cid = p.split("-")
        by_scen[sid].append((cid, float(np.mean(gs))))

    scen, cands = scenarios(), candidates()
    res = {}
    for name, f in rankers().items():
        n5, p5 = [], []
        for sid, pool in sorted(by_scen.items()):
            if len(pool) < 5 or max(g for _, g in pool) == 0:
                continue
            ranked = sorted(pool, key=lambda cg: -f(scen[sid], cands[cg[0]]))
            gs = [g for _, g in ranked]
            n5.append(ndcg(gs, 5))
            p5.append(float(np.mean([g >= 2 for g in gs[:5]])))
        res[name] = {"ndcg@5": float(np.mean(n5)) if n5 else 0.0, "p@5": float(np.mean(p5)) if p5 else 0.0,
                     "scenarios": len(n5)}
    return {"annotators": names, "pairs_labelled": len(mean), "agreement_kappa": agreement, "rankers": res,
            "method": ai.embedder().method}


def render(r: dict) -> str:
    lines = ["# Human-judged matching evaluation", "",
             f"Annotators: {', '.join(r['annotators'])} - pairs labelled: {r['pairs_labelled']} - "
             f"embedding: `{r['method']}`", "", "## Agreement (quadratic-weighted Cohen's kappa)", ""]
    if r["agreement_kappa"]:
        lines += [f"- {k}: **{v}**" for k, v in r["agreement_kappa"].items()]
        lines += ["", "Rough guide: < 0.4 poor, 0.4-0.6 moderate, 0.6-0.8 substantial, > 0.8 strong. "
                  "If agreement is poor, fix the guidelines before trusting the ranker numbers."]
    else:
        lines.append("Only one annotator, so agreement can't be measured yet.")
    lines += ["", "## Rankers vs mean human grade", "", "| Ranker | NDCG@5 | P@5 | Scenarios |", "|---|---|---|---|"]
    for m, x in r["rankers"].items():
        lines.append(f"| {m} | {x['ndcg@5']:.3f} | {x['p@5']:.2f} | {x['scenarios']} |")
    return "\n".join(lines) + "\n"


def main():
    labels = load_labels()
    if not labels:
        sys.exit(f"No labelled files in {LABELS}. Copy eval/human/sheet.csv to labels/<your-name>.csv and fill `grade`.")
    r = evaluate(labels)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "human_eval.json").write_text(json.dumps(r, indent=2))
    (OUT / "human_eval.md").write_text(render(r))
    print(render(r))


if __name__ == "__main__":
    main()
