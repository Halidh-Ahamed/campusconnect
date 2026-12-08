"""Unit tests for the scoring maths in app/ai.py (no database needed)."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from app import ai


def team(required=("React", "FastAPI"), domain="E-commerce / Retail", tech="Web App", members=(),
         description="An online store for campus sellers"):
    return NS(name="T", description=description, required_skills=list(required), domain=domain,
              tech_category=tech, members=[NS(user=u) for u in members])


def user(uid=1, skills=(), interests=(), bio=""):
    return NS(id=uid, skills=list(skills), interests=list(interests), bio=bio)


# --- interest matching (audit A2) ---------------------------------------------------------
def test_interest_ai_does_not_match_retail_substring():
    assert ai.interest_hits(["ai"], team()) == []


def test_interest_matches_tag_synonym_and_whole_word():
    t = team(domain="Finance / FinTech", description="Split hostel bills via UPI")
    assert ai.interest_hits(["fintech"], t) == ["fintech"]
    assert ai.interest_hits(["UPI"], t) == ["UPI"]
    assert ai.interest_hits(["html"], team(description="ml pipeline")) == []


# --- skill gap / complementarity ----------------------------------------------------------
def test_skill_gap_scores_against_what_team_lacks():
    owner = user(uid=9, skills=["React"])
    t = team(required=("React", "FastAPI", "SQL"), members=[owner])
    dup = ai.score_candidate(t, user(skills=["React"]))           # duplicates the owner
    comp = ai.score_candidate(t, user(skills=["FastAPI", "SQL"]))  # fills the gap
    assert dup["components"]["skill_coverage"] == 0
    assert comp["components"]["skill_coverage"] == 1
    assert comp["total"] > dup["total"]


def test_aliases_normalise():
    s = ai.score_candidate(team(required=("JavaScript", "Deep Learning")), user(skills=["js", "pytorch"]))
    assert s["matched_skills"] == ["deep learning", "javascript"]


# --- empty requirements (audit A5) --------------------------------------------------------
def test_no_required_skills_renormalises_weights():
    s = ai.score_candidate(team(required=()), user(skills=["Python"]))
    assert "skill_coverage" not in s["components"]
    assert sum(s["weights"].values()) == pytest.approx(1.0, abs=1e-3)
    assert any("no required skills" in n for n in s["notes"])


# --- breadth factor is visible (audit A4) -------------------------------------------------
def test_breadth_factor_reported_in_notes():
    many = [*ai.SKILLS][:12]
    s = ai.score_candidate(team(required=("React",)), user(skills=many))
    assert s["breadth_factor"] < 1 and any("lists 12 skills" in n for n in s["notes"])


# --- calibration (audit A3) ---------------------------------------------------------------
def test_percentile_is_bounded_and_monotonic():
    cal = ai._calibrator(ai.embedder())
    xs = np.linspace(-1, 1, 41)
    ps = [cal.percentile(float(x)) for x in xs]
    assert all(0 <= p <= 1 for p in ps) and ps == sorted(ps)
    assert cal.percentile(-1.0) == 0 and cal.percentile(1.01) == 1


def test_related_profile_scores_higher_similarity_than_unrelated():
    t = team(description="An NLP chatbot that explains prescriptions to patients", domain="Healthcare",
             tech="NLP / LLM", required=("NLP", "Python"))
    rel = ai.score_candidate(t, user(skills=["NLP", "Python"], interests=["healthcare"],
                                     bio="I build chatbots and language models for patients"))
    unrel = ai.score_candidate(t, user(skills=["Blockchain"], interests=["gaming"], bio="Solidity smart contracts"))
    assert rel["components"]["semantic_similarity"] > unrel["components"]["semantic_similarity"]


# --- classifier (audit A9) ----------------------------------------------------------------
def test_ui_ux_not_forced_into_suggestions():
    r = ai.classify_idea("Network intrusion detection model for the college server logs")
    assert "UI/UX Design" not in r["suggested_skills"]


# --- complete your team (D3) --------------------------------------------------------------
def _gap_team(slots=2, members=()):
    t = team(required=("Python", "React", "UI/UX Design", "Machine Learning", "SQL"), members=members)
    t.slots_open = slots
    return t


def test_complete_team_picks_c_then_b():
    a = user(1, ["Python"])
    b = user(2, ["React", "UI/UX Design"])
    c = user(3, ["Machine Learning", "SQL", "Python"])
    r = ai.complete_team(_gap_team(), [a, b, c])
    assert [p["user"].id for p in r["picks"]] == [3, 2]
    assert r["still_missing"] == [] and r["coverage"] == 1.0
    assert r["picks"][1]["covers"] == ["React", "UI/UX Design"]


def test_complete_team_respects_slots_and_existing_members():
    owner = user(9, ["Python", "SQL"])
    a = user(1, ["React"])
    b = user(2, ["Machine Learning"])
    c = user(3, ["UI/UX Design"])
    r = ai.complete_team(_gap_team(slots=1, members=[owner]), [a, b, c])
    assert len(r["picks"]) == 1
    assert set(r["gap"]) == {"React", "UI/UX Design", "Machine Learning"}   # owner's skills aren't a gap
    assert len(r["still_missing"]) == 2


def test_complete_team_skips_people_who_add_nothing():
    r = ai.complete_team(_gap_team(slots=3), [user(1, ["Flutter"]), user(2, ["React"])])
    assert [p["user"].id for p in r["picks"]] == [2]
