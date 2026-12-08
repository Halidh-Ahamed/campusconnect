"""
Zero-data AI features (no training data, no paid APIs):

1. Project-idea classifier: embeds the idea text and compares it against short
   hand-written descriptions of each label (embedding "zero-shot" classification).
2. Candidate ranking: a transparent weighted score, NOT a learned model:
       score = 0.5 * skill_coverage + 0.3 * semantic_similarity + 0.2 * interest_overlap
   Every component is returned so users can see *why* someone ranks where they do.

Embeddings come from sentence-transformers (all-MiniLM-L6-v2, ~90 MB, runs on CPU/Apple
Silicon) when installed. Otherwise we fall back to TF-IDF so the app still runs anywhere.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache

import numpy as np

from .config import AI_MODE

log = logging.getLogger("campusconnect.ai")

DOMAINS = {
    "Healthcare": "health medical hospital clinic patient doctor nurse disease diagnosis symptom medicine pill dose "
                  "prescription fitness calorie diet mental health stress burnout counselling therapy wellness elderly "
                  "fall heart blood vaccine ambulance pharmacy",
    "Education": "education learning teaching teacher lecture classroom course syllabus quiz exam test study tutor "
                 "assignment grade marks degree certificate scholarship library textbook school homework attendance",
    "Finance / FinTech": "finance money payment bank budget expense spending split bill settle saving savings invest "
                         "investment stock fund lending loan credit debt tax insurance upi wallet transaction "
                         "subscription crowdfunding fintech",
    "Agriculture": "agriculture farming farm farmer crop soil irrigation harvest seed fertiliser pest plant leaf yield "
                   "tractor cattle dairy milk livestock fish greenhouse groundwater mandi produce village rural",
    "Environment / Sustainability": "environment climate sustainability carbon emission pollution air noise waste "
                                    "recycling recyclable compost plastic energy electricity solar green water leak "
                                    "flood forest tree wildlife biodiversity sea level reuse second-hand",
    "Social Impact / Accessibility": "social good accessibility accessible disability disabled wheelchair blind "
                                     "visually impaired deaf hearing sign language ngo charity donation volunteer "
                                     "welfare migrant poor homeless shelter slum legal women safety inclusion stammering",
    "Mobility / Smart City": "traffic transport commute carpool parking smart city road pothole street mobility bus "
                             "metro train route navigation vehicle car bicycle ev charging accident garbage truck "
                             "municipality civic urban",
    "E-commerce / Retail": "shopping shop ecommerce store retail product price inventory stock marketplace buy sell "
                           "seller customer order delivery grocery review gift sneaker fashion furniture checkout sales",
    "Cybersecurity": "security secure privacy encryption encrypt password phishing scam fraud fake deepfake attack "
                     "attacker breach intrusion malware vulnerability hacking network authentication identity log "
                     "cyber capture-the-flag",
    "Productivity / Developer Tools": "productivity developer tool code coding programming github commit pull request "
                                      "test ide extension cli automation workflow notes meeting email calendar "
                                      "schedule timetable task kanban habit focus remote team",
    "Entertainment / Media": "entertainment game gaming play music song band concert movie film anime video podcast "
                             "fest festival social media meme avatar cartoon dance fan ticket streaming story",
}

TECH_CATEGORIES = {
    "Machine Learning / AI": "machine learning model predict prediction forecast classify classification "
                             "recommendation recommend risk anomaly detect fraud score estimate",
    "NLP / LLM": "natural language text chatbot chat language model llm summarise summarize summary translate "
                 "translation subtitle caption speech voice question answer document essay review sms email simplify",
    "Computer Vision": "image photo picture camera video cctv dashcam detect recognition recognise face object scan "
                       "ocr satellite drone x-ray visual pose sketch",
    "Web App": "website web app portal platform browser marketplace booking finder search compare online page "
               "form board",
    "Mobile App": "mobile app phone smartphone android ios notification alert reminder location gps tracker "
                  "habit offline",
    "IoT / Hardware": "iot sensor arduino raspberry pi hardware device embedded smart lock band wearable pump "
                      "switch automatic monitor bin light signal",
    "Data / Analytics": "data analytics analyse analysis visualise visualization dashboard insights trends "
                        "statistics report map hotspot sql",
    "Blockchain / Web3": "blockchain web3 smart contract token nft decentralised decentralized ethereum ledger "
                         "tamper-proof crypto stablecoin transparent",
    "AR / VR": "augmented reality virtual reality ar vr 3d immersive metaverse headset try-on virtual",
}

# Skill -> keywords that suggest it. Also the canonical skill vocabulary for normalisation.
SKILLS = {
    "Python": "python script backend data ml",
    "JavaScript": "javascript web frontend interactive",
    "React": "react web frontend ui dashboard spa",
    "Node.js": "node express backend api server",
    "FastAPI": "fastapi python api backend",
    "Flutter": "flutter mobile app android ios",
    "Android": "android kotlin mobile app",
    "UI/UX Design": "design ui ux figma user interface prototype",
    "Machine Learning": "machine learning model prediction classification scikit",
    "Deep Learning": "deep learning neural network pytorch tensorflow",
    "NLP": "nlp text language chatbot sentiment llm summarization",
    "Computer Vision": "computer vision image camera detection opencv recognition",
    "Data Analysis": "data analysis pandas visualization analytics statistics",
    "SQL": "sql database postgres mysql query",
    "Cloud / DevOps": "cloud deploy docker devops aws gcp hosting",
    "IoT / Embedded": "iot arduino raspberry sensor embedded hardware",
    "Blockchain": "blockchain solidity smart contract web3 ethereum",
    "Cybersecurity": "security encryption authentication vulnerability",
    "Pitching / Presentation": "pitch presentation business demo slides",
}

ALIASES = {
    "js": "javascript", "reactjs": "react", "react.js": "react", "node": "node.js", "nodejs": "node.js",
    "ml": "machine learning", "dl": "deep learning", "cv": "computer vision", "ui": "ui/ux design",
    "ux": "ui/ux design", "figma": "ui/ux design", "design": "ui/ux design", "py": "python",
    "postgres": "sql", "postgresql": "sql", "mysql": "sql", "pandas": "data analysis",
    "devops": "cloud / devops", "docker": "cloud / devops", "aws": "cloud / devops",
    "iot": "iot / embedded", "arduino": "iot / embedded", "solidity": "blockchain",
    "pytorch": "deep learning", "tensorflow": "deep learning", "opencv": "computer vision",
    "llm": "nlp", "kotlin": "android", "pitching": "pitching / presentation",
}

# Typical skills for each tech category (combined with text-similarity skill hits).
CATEGORY_SKILLS = {
    "Machine Learning / AI": ["Python", "Machine Learning", "Data Analysis"],
    "NLP / LLM": ["Python", "NLP", "FastAPI"],
    "Computer Vision": ["Python", "Computer Vision", "Deep Learning"],
    "Web App": ["React", "FastAPI", "SQL"],
    "Mobile App": ["Flutter", "FastAPI"],
    "IoT / Hardware": ["IoT / Embedded", "Python"],
    "Data / Analytics": ["Python", "Data Analysis", "SQL"],
    "Blockchain / Web3": ["Blockchain", "JavaScript"],
    "AR / VR": ["UI/UX Design", "JavaScript"],
}

W_SKILL, W_SEMANTIC, W_INTEREST = 0.5, 0.3, 0.2
# Profiles listing more than this many skills get their skill-coverage scaled by BREADTH_CAP/n.
# Found by eval/matching_eval.py: without it, a profile listing 15 skills outranks ~3/4 of candidates.
BREADTH_CAP = 8


def norm_skill(s: str) -> str:
    s = s.strip().lower()
    return ALIASES.get(s, s)


# ---------------------------------------------------------------- embeddings
from .embeddings import CachedEmbedder, load_embedder, stem_tokens as _stem_tokens  # noqa: E402,F401


def _Embedder(mode: str = AI_MODE):  # noqa: N802 - used by the evals: strict, no silent fallback
    return load_embedder(mode, strict=True)


@lru_cache(maxsize=1)
def embedder() -> CachedEmbedder:
    inner = load_embedder(AI_MODE)
    cached = CachedEmbedder(inner)
    cached.degraded_reason = getattr(inner, "degraded_reason", None)
    return cached


def warm_up() -> dict:
    """Load the model and calibration at startup instead of on the first user request (A7)."""
    emb = embedder()
    _label_matrices()
    _calibrator(emb)
    return ai_status()


def ai_status() -> dict:
    emb = embedder()
    return {"backend": emb.method, "degraded": bool(emb.degraded_reason), "reason": emb.degraded_reason,
            "cache_items": len(emb._cache)}


@lru_cache(maxsize=1)
def _label_matrices():
    e = embedder()
    mk = lambda d: (list(d), e.encode([f"{k}: {v}" for k, v in d.items()]))
    return mk(DOMAINS), mk(TECH_CATEGORIES), mk(SKILLS)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------- classifier
def classify_idea(text: str) -> dict:
    """Return top domains, tech categories and suggested skills for a project description."""
    (d_labels, d_mat), (t_labels, t_mat), (s_labels, s_mat) = _label_matrices()
    v = embedder().encode([_clean(text)])[0]

    def top(labels, mat, k):
        sims = mat @ v
        idx = np.argsort(-sims)[:k]
        return [{"label": labels[i], "score": round(float(sims[i]), 3)} for i in idx]

    domains = top(d_labels, d_mat, 3)
    techs = top(t_labels, t_mat, 2)
    skill_sims = s_mat @ v
    idx = np.argsort(-skill_sims)
    # Keep skills clearly related to the text (relative threshold to the best match), max 6.
    best = float(skill_sims[idx[0]]) or 1e-9
    hits = [s_labels[i] for i in idx[:4] if skill_sims[i] >= 0.6 * best and skill_sims[i] > 0]
    skills = list(dict.fromkeys(CATEGORY_SKILLS.get(techs[0]["label"], []) + hits))[:6]
    # Low confidence when the text barely matches any label, or the top two are nearly tied.
    confident = domains[0]["score"] > 0.05 and domains[0]["score"] - domains[1]["score"] > 0.01
    return {
        "confidence": "ok" if confident else "low",
        "domain": domains[0]["label"],
        "tech_category": techs[0]["label"],
        "domains": domains,
        "tech_categories": techs,
        "suggested_skills": skills,
        "method": embedder().method,
        "note": "Similarity to hand-written label descriptions; a suggestion, not a trained classifier.",
    }


# ---------------------------------------------------------------- ranking
def _profile_text(user) -> str:
    return _clean(f"{user.bio or ''}. Skills: {', '.join(user.skills or [])}. Interests: {', '.join(user.interests or [])}")


def _team_text(team) -> str:
    return _clean(f"{team.name}. {team.description}. Needs: {', '.join(team.required_skills or [])}. "
                  f"{team.domain or ''} {team.tech_category or ''}")


def _team_has(team, exclude_user_id=None) -> set[str]:
    members = [m.user for m in getattr(team, "members", []) if m.user and m.user.id != exclude_user_id]
    return set().union(*[{norm_skill(s) for s in u.skills or []} for u in members]) if members else set()


# Interest phrases -> the domain / tech tags they refer to. Matching is whole-word only,
# so interest "ai" no longer matches "ret-ai-l" (audit A2).
INTEREST_TAGS = {
    "healthcare": "Healthcare", "health": "Healthcare", "medical": "Healthcare", "medtech": "Healthcare",
    "education": "Education", "edtech": "Education",
    "finance": "Finance / FinTech", "fintech": "Finance / FinTech",
    "agriculture": "Agriculture", "agritech": "Agriculture", "farming": "Agriculture",
    "environment": "Environment / Sustainability", "sustainability": "Environment / Sustainability",
    "climate": "Environment / Sustainability", "social impact": "Social Impact / Accessibility",
    "accessibility": "Social Impact / Accessibility", "social good": "Social Impact / Accessibility",
    "mobility": "Mobility / Smart City", "smart city": "Mobility / Smart City", "transport": "Mobility / Smart City",
    "ecommerce": "E-commerce / Retail", "e-commerce": "E-commerce / Retail", "retail": "E-commerce / Retail",
    "cybersecurity": "Cybersecurity", "security": "Cybersecurity",
    "productivity": "Productivity / Developer Tools", "developer tools": "Productivity / Developer Tools",
    "devtools": "Productivity / Developer Tools", "entertainment": "Entertainment / Media",
    "gaming": "Entertainment / Media", "games": "Entertainment / Media", "media": "Entertainment / Media",
    "ai": "Machine Learning / AI", "ml": "Machine Learning / AI", "machine learning": "Machine Learning / AI",
    "nlp": "NLP / LLM", "llm": "NLP / LLM", "computer vision": "Computer Vision", "cv": "Computer Vision",
    "web": "Web App", "mobile": "Mobile App", "iot": "IoT / Hardware", "hardware": "IoT / Hardware",
    "data": "Data / Analytics", "analytics": "Data / Analytics", "data science": "Data / Analytics",
    "blockchain": "Blockchain / Web3", "web3": "Blockchain / Web3", "ar": "AR / VR", "vr": "AR / VR",
}


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9+#]+", text.lower())) + " "


def interest_hits(interests, team) -> list[str]:
    """Interests that genuinely apply to the team: tag match via INTEREST_TAGS, or the
    interest appears as a whole word/phrase in the team's text."""
    tags = {t for t in (team.domain, team.tech_category) if t}
    text = _words(_team_text(team))
    hits = []
    for raw in interests or []:
        i = raw.strip().lower()
        if not i:
            continue
        if INTEREST_TAGS.get(i) in tags or i in {t.lower() for t in tags} or _words(i) in text:
            hits.append(raw.strip())
    return hits


def _breadth_factor(have: set, matched: list, mode: str) -> float:
    """cap  - current: scale by BREADTH_CAP / n_skills when a profile lists more than BREADTH_CAP
    none - no penalty
    soft - only UNMATCHED skills count toward the cap, so a perfect match isn't penalised
    The human-judged eval (eval/human) decides which one to keep."""
    if mode == "none" or not have:
        return 1.0
    n = len(have) if mode == "cap" else len(have) - len(matched)
    return min(1.0, BREADTH_CAP / n) if n > 0 else 1.0


@lru_cache(maxsize=4)
def _calibrator(emb):
    from .calibration import Calibrator
    return Calibrator(emb)


def score_candidate(team, user, breadth_mode: str = "cap") -> dict:
    """Transparent fit score (0-100) of `user` for `team`, with its breakdown.

    - skill_coverage: share of the team's skill GAP (required minus what members have) the
      candidate covers; scaled by the breadth factor for very long skill lists.
    - semantic_similarity: percentile of the profile/team cosine against typical pairs.
    - interest_overlap: interests that apply to the team (whole-word / tag match), capped at 2.
    If the team listed no skills, skill coverage is left out and the other weights re-normalised.
    """
    required = {norm_skill(s) for s in team.required_skills or []}
    need = (required - _team_has(team, exclude_user_id=user.id)) or required
    have = {norm_skill(s) for s in user.skills or []}
    matched = sorted(need & have)
    missing = sorted(need - have)
    breadth = _breadth_factor(have, matched, breadth_mode)
    skill_cov = (len(matched) / len(need)) * breadth if need else None

    emb = embedder()
    a, b = emb.encode([_profile_text(user), _team_text(team)])
    cos = float(a @ b)
    sem = _calibrator(emb).percentile(cos)

    hits = interest_hits(user.interests, team)
    interest = min(1.0, len(hits) / 2) if user.interests else 0.0

    weights = {"skill_coverage": W_SKILL, "semantic_similarity": W_SEMANTIC, "interest_overlap": W_INTEREST}
    comps = {"skill_coverage": skill_cov, "semantic_similarity": sem, "interest_overlap": interest}
    notes = []
    if skill_cov is None:
        del weights["skill_coverage"], comps["skill_coverage"]
        z = sum(weights.values())
        weights = {k: round(v / z, 3) for k, v in weights.items()}
        notes.append("This team listed no required skills, so the score uses similarity and interests only.")
    if breadth < 1:
        notes.append(f"Skill coverage scaled by {breadth:.2f} because the profile lists {len(have)} skills.")
    total = sum(weights[k] * comps[k] for k in comps)
    return {
        "total": round(100 * total),
        "components": {k: round(v, 3) for k, v in comps.items()},
        "weights": weights,
        "breadth_factor": round(breadth, 3),
        "raw_cosine": round(cos, 3),
        "matched_skills": matched,
        "missing_skills": missing,
        "matched_interests": hits,
        "notes": notes,
        "method": emb.method,
    }


def skill_gap(team, member_users) -> dict:
    """Which required skills the current team still lacks (in the team's own spelling)."""
    have = set().union(*[{norm_skill(s) for s in u.skills or []} for u in member_users]) if member_users else set()
    req = team.required_skills or []
    return {"covered": [s for s in req if norm_skill(s) in have], "missing": [s for s in req if norm_skill(s) not in have]}


# ---------------------------------------------------------------- complete your team (D3)
def complete_team(team, users, slots: int | None = None, breadth_mode: str = "cap") -> dict:
    """Greedy set cover over the team's skill gap.

    Repeatedly pick the candidate who covers the most of the REMAINING gap (gain scaled by
    the same breadth factor as the fit score, so a 14-skill list doesn't win by default;
    ties broken by the normal fit score) until the gap is closed, the slots run out, or nobody adds anything.
    Greedy is the standard (1 - 1/e) approximation to max coverage and is easy to explain.
    It knows nothing about personality or availability; it is a shortlist, not a decision.
    `users` must already exclude members, blocked users and applicants.
    """
    slots = max(0, team.slots_open if slots is None else slots)
    required = {norm_skill(s): s for s in team.required_skills or []}
    gap = set(required) - _team_has(team)
    start_gap = set(gap)
    pool = []
    for u in users:
        have = {norm_skill(s) for s in u.skills or []}
        if have & gap:
            pool.append((u, have, score_candidate(team, u, breadth_mode)))
    picks = []
    while gap and len(picks) < slots and pool:
        best = max(pool, key=lambda p: (len(p[1] & gap) * _breadth_factor(p[1], sorted(p[1] & gap), breadth_mode),
                                        p[2]["total"]))
        covers = best[1] & gap
        if not covers:
            break
        picks.append({"user": best[0], "covers": sorted(required[s] for s in covers), "score": best[2]})
        gap -= covers
        pool.remove(best)
    return {
        "picks": picks,
        "gap": sorted(required[s] for s in start_gap),
        "still_missing": sorted(required[s] for s in gap),
        "coverage": round(1 - len(gap) / len(start_gap), 3) if start_gap else 1.0,
    }
