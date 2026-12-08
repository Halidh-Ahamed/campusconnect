"""
Matching (candidate ranking) evaluation on synthetic teams and candidates.

Why synthetic: there is no real apply/accept data yet (that's what the `events` table will
collect). So we generate teams and candidates whose TRUE relevance we control, then check
that the ranker orders them correctly.

Ground-truth grades (per team, from the candidate's *true* skills and interests):
    3 = covers every skill the team is missing AND cares about the team's domain
    2 = covers at least half of the missing skills
    1 = covers one missing skill, or only shares the domain interest
    0 = nothing useful
Realism / noise: candidates write skills in alias form ~30% of the time ("js", "pytorch"),
sometimes mention a true skill only in their bio, and get 0-2 random unrelated skills.

Caveat (stated in the README too): grades are derived from the same kind of signal the
ranker uses, so this measures "does the ranker recover skill/interest fit despite noise",
not "would these people actually work well together". Only real accept data can answer that.

Metrics: NDCG@5, NDCG@10, Precision@5 (relevant = grade >= 2), averaged over teams and seeds.
Bias check: score change when a candidate lists extra skills unrelated to the team.

Run from backend/:  python -m eval.matching_eval
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np

from app import ai
from app.ai import ALIASES, CATEGORY_SKILLS, DOMAINS, SKILLS, norm_skill

OUT = Path(__file__).parent.parent.parent / "docs" / "results"
ALL_SKILLS = list(SKILLS)
REV_ALIAS: dict[str, list[str]] = {}
for a, canon in ALIASES.items():
    REV_ALIAS.setdefault(canon, []).append(a)
DOMAIN_WORD = {d: d.split(" /")[0].split()[0].lower() for d in DOMAINS}  # "Healthcare" -> "healthcare"
DOMAIN_TOPICS = {d: v.split()[:6] for d, v in DOMAINS.items()}


def spell(skill: str, rng) -> str:
    alts = REV_ALIAS.get(skill.lower())
    return rng.choice(alts) if alts and rng.random() < 0.3 else skill


def make_user(uid, true_skills, interests, rng, extra=0, bio_hide=True):
    listed = list(true_skills)
    hidden = []
    if bio_hide and len(listed) > 1 and rng.random() < 0.25:  # one skill only mentioned in bio
        hidden = [listed.pop(rng.randrange(len(listed)))]
    noise = rng.sample([s for s in ALL_SKILLS if s not in true_skills], k=extra) if extra else []
    bio = f"I like building things with {', '.join(hidden + listed[:2]) or 'code'}."
    if interests:
        bio += f" Interested in {interests[0]} problems."
    return NS(id=uid, skills=[spell(s, rng) for s in listed + noise], interests=interests, bio=bio)


def make_team(tid, rng):
    domain = rng.choice(list(DOMAINS))
    cat = rng.choice(list(CATEGORY_SKILLS))
    req = list(dict.fromkeys(CATEGORY_SKILLS[cat] + rng.sample(ALL_SKILLS, 2) + ["UI/UX Design"]))[:5]
    owner_skills = rng.sample(req, 1)
    owner = NS(id=-tid, skills=owner_skills, interests=[DOMAIN_WORD[domain]], bio="")
    topic = " ".join(rng.sample(DOMAIN_TOPICS[domain], 3))
    team = NS(name=f"Team {tid}", description=f"A {cat.lower()} project about {topic}.", required_skills=req,
              domain=domain, tech_category=cat, members=[NS(user=owner)])
    missing = [s for s in req if s not in owner_skills]
    return team, missing, domain


def grade(true_skills, interests, missing, domain) -> int:
    have = {norm_skill(s) for s in true_skills}
    miss = {norm_skill(s) for s in missing}
    cov = len(have & miss) / len(miss) if miss else 0
    cares = DOMAIN_WORD[domain] in interests
    if cov == 1 and cares:
        return 3
    if cov >= 0.5:
        return 2
    if cov > 0 or cares:
        return 1
    return 0


def make_pool(team_info, rng, n=40):
    team, missing, domain = team_info
    others = [d for d in DOMAINS if d != domain]
    pool = []
    for i in range(n):
        kind = rng.random()
        if kind < 0.1:      # strong
            sk = list(missing) + rng.sample(ALL_SKILLS, 1)
            it = [DOMAIN_WORD[domain]]
        elif kind < 0.35:   # partial
            sk = rng.sample(missing, max(1, len(missing) // 2 + rng.randint(0, 1))) + rng.sample(ALL_SKILLS, 1)
            it = [DOMAIN_WORD[rng.choice([domain] + others[:2])]]
        elif kind < 0.6:    # weak: one skill or interest only
            sk = rng.sample(missing, 1) if rng.random() < 0.5 else rng.sample([s for s in ALL_SKILLS if s not in team.required_skills], 2)
            it = [DOMAIN_WORD[domain]] if rng.random() < 0.5 else [DOMAIN_WORD[rng.choice(others)]]
        else:               # irrelevant
            sk = rng.sample([s for s in ALL_SKILLS if s not in team.required_skills], rng.randint(1, 3))
            it = [DOMAIN_WORD[rng.choice(others)]]
        sk = list(dict.fromkeys(sk))
        u = make_user(i, sk, it, rng, extra=rng.randint(0, 2))
        pool.append((u, grade(sk, it, missing, domain)))
    return pool


def ndcg(grades_ranked, k):
    g = np.array(grades_ranked[:k], dtype=float)
    dcg = ((2 ** g - 1) / np.log2(np.arange(2, len(g) + 2))).sum()
    ideal = np.array(sorted(grades_ranked, reverse=True)[:k], dtype=float)
    idcg = ((2 ** ideal - 1) / np.log2(np.arange(2, len(ideal) + 2))).sum()
    return dcg / idcg if idcg else 0.0


RANKERS = {
    "random": lambda team, u, rng: rng.random(),
    "skill-overlap count": lambda team, u, rng: len({norm_skill(s) for s in u.skills} & {norm_skill(s) for s in team.required_skills}),
    "weighted score (app)": lambda team, u, rng: ai.score_candidate(team, u)["total"],
    "skill-gap coverage only": lambda team, u, rng: ai.score_candidate(team, u)["components"]["skill_coverage"],
}


def run(n_teams=30, seeds=(1, 2, 3)):
    res = {m: {"ndcg@5": [], "ndcg@10": [], "p@5": []} for m in RANKERS}
    for seed in seeds:
        rng = random.Random(seed)
        for t in range(n_teams):
            info = make_team(t + 1, rng)
            pool = make_pool(info, rng)
            if not any(g >= 2 for _, g in pool):
                continue
            for name, f in RANKERS.items():
                r2 = random.Random(seed * 1000 + t)
                ranked = sorted(pool, key=lambda p: -f(info[0], p[0], r2))
                gs = [g for _, g in ranked]
                res[name]["ndcg@5"].append(ndcg(gs, 5))
                res[name]["ndcg@10"].append(ndcg(gs, 10))
                res[name]["p@5"].append(np.mean([g >= 2 for g in gs[:5]]))
    return {m: {k: float(np.mean(v)) for k, v in d.items()} for m, d in res.items()}


def bias_check(n_teams=40, seed=7):
    """Average score change when we add k unrelated skills to the same candidate."""
    rng = random.Random(seed)
    ks = [0, 3, 6, 10]
    out = {"irrelevant candidate": {k: [] for k in ks}, "strong candidate": {k: [] for k in ks}}
    rank_pct = []
    for t in range(n_teams):
        team, missing, domain = make_team(t + 1, rng)
        unrelated = [s for s in ALL_SKILLS if s not in team.required_skills]
        base_irr = rng.sample(unrelated, 2)
        for k in ks:
            extra = rng.sample([s for s in unrelated if s not in base_irr], min(k, len(unrelated) - 2))
            u = NS(id=1, skills=base_irr + extra, interests=["music"], bio="I code.")
            out["irrelevant candidate"][k].append(ai.score_candidate(team, u)["total"])
            u2 = NS(id=2, skills=list(missing) + extra, interests=[DOMAIN_WORD[domain]], bio="I code.")
            out["strong candidate"][k].append(ai.score_candidate(team, u2)["total"])
        # "Skill stuffer": lists 15 of the 19 known skills, no stated interest
        pool = make_pool((team, missing, domain), rng)
        stuffer = NS(id=99, skills=rng.sample(ALL_SKILLS, 15), interests=[], bio="I know everything.")
        s = ai.score_candidate(team, stuffer)["total"]
        rank_pct.append(np.mean([ai.score_candidate(team, u)["total"] < s for u, _ in pool]))
    return {"mean_score_by_extra_skills": {who: {k: float(np.mean(v)) for k, v in d.items()} for who, d in out.items()},
            "stuffer_beats_pct_of_pool": float(np.mean(rank_pct))}


def render(r, b):
    lines = ["# Matching evaluation (synthetic)\n",
             "30 teams × 40 candidates × 3 seeds. Relevant = grade ≥ 2. Generated by `python -m eval.matching_eval`. "
             f"Embedding backend: `{ai.embedder().method}`.\n",
             "| Ranker | NDCG@5 | NDCG@10 | Precision@5 |", "|---|---|---|---|"]
    for m, x in r.items():
        lines.append(f"| {m} | {x['ndcg@5']:.3f} | {x['ndcg@10']:.3f} | {x['p@5']:.2f} |")
    lines += ["\n## Bias check: does listing more skills inflate the score?\n",
              "Mean fit score (0-100) for the same candidate after adding k skills the team does not need:\n",
              "| Candidate | k=0 | k=3 | k=6 | k=10 |", "|---|---|---|---|---|"]
    for who, d in b["mean_score_by_extra_skills"].items():
        lines.append(f"| {who} | " + " | ".join(f"{v:.1f}" for v in d.values()) + " |")
    lines.append(f"\nA 'skill stuffer' listing 15 of the 19 known skills (no interests) scores higher than "
                 f"**{b['stuffer_beats_pct_of_pool']:.0%}** of a typical candidate pool.")
    return "\n".join(lines) + "\n"


def main():
    r, b = run(), bias_check()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "matching_eval.json").write_text(json.dumps({"ranking": r, "bias": b}, indent=2))
    md = render(r, b)
    (OUT / "matching_eval.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
