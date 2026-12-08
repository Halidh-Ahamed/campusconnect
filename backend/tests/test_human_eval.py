"""The human-eval kit: sheet is deterministic and complete; kappa and scoring behave."""
import csv

import pytest

from eval.human import make_sheet, score_human_eval as she
from eval.human.data import candidates, scenarios


def test_sheet_is_deterministic_and_covers_every_scenario():
    a, b = make_sheet.build(), make_sheet.build()
    assert a == b
    assert len(a) == 300 and len({r["pair_id"] for r in a}) == 300
    per = {}
    for r in a:
        per.setdefault(r["pair_id"].split("-")[0], set()).add(r["pair_id"])
    assert len(per) == len(scenarios()) == 30 and all(len(v) == 10 for v in per.values())
    assert all(r["grade"] == "" for r in a)                      # no hints in the sheet
    assert not any("score" in k for k in a[0])


def test_every_candidate_and_scenario_parses():
    assert len(candidates()) == 60
    for t in scenarios().values():
        assert t.required_skills and t.description, t.id


def test_weighted_kappa():
    g = [0, 1, 2, 3] * 5
    assert she.weighted_kappa(g, g) == pytest.approx(1.0)
    assert she.weighted_kappa(g, [3 - x for x in g]) < 0           # systematic disagreement
    assert she.weighted_kappa(g, [min(3, x + 1) for x in g]) > she.weighted_kappa(g, [3 - x for x in g])


def _write(path, rows, grade_fn):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({**r, "grade": grade_fn(r)})


def test_scoring_end_to_end(tmp_path):
    rows = make_sheet.build()
    # Fake annotators who grade purely by skill overlap with the team's missing skills.
    scen, cands = scenarios(), candidates()

    def by_overlap(r):
        sid, cid = r["pair_id"].split("-")
        t, c = scen[sid], cands[cid]
        miss = set(t.required_skills) - set(t.already_has)
        return str(min(3, len(miss & set(c.skills))))

    _write(tmp_path / "a.csv", rows, by_overlap)
    _write(tmp_path / "b.csv", rows, by_overlap)
    labels = she.load_labels(tmp_path)
    r = she.evaluate(labels)
    assert r["pairs_labelled"] == 300
    assert r["agreement_kappa"]["a vs b"] == pytest.approx(1.0)
    rk = r["rankers"]
    assert rk["skill-overlap count"]["ndcg@5"] > rk["random"]["ndcg@5"]
    assert "Rankers vs mean human grade" in she.render(r)


def test_bad_grade_is_rejected(tmp_path):
    rows = make_sheet.build()[:3]
    _write(tmp_path / "x.csv", rows, lambda r: "5")
    with pytest.raises(ValueError, match="must be 0-3"):
        she.load_labels(tmp_path)
