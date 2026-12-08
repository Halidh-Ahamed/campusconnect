# Labelling guidelines (human-judged matching eval)

You will see 300 rows. Each row is one **hackathon team** (its idea, the skills it needs,
and the skills it already has) and one **student profile**. Scores from the app are hidden
on purpose. Grade each row on one question:

> **Would you want this person to join this team?**

| Grade | Meaning |
|---|---|
| **3** | Yes, clearly. Covers most of what the team is still missing, and the profile fits the idea. |
| **2** | Probably. Covers some of what's missing, or is a solid fit for the idea. |
| **1** | Maybe. Small overlap (one useful skill, or only a shared interest). |
| **0** | No. Nothing the team needs. |

## Rules
- Judge against what the team is **still missing** (`team_needs` minus `team_already_has`).
  A second Python person for a team that already has Python is worth less.
- Read the bio. "Built a Flutter app for my hostel" is real evidence even if the skills list is short.
- A long skills list is **not** automatically good. Ask yourself whether you believe it.
- Don't overthink it: about 10 seconds per row. Go with your first honest answer.
- Work alone. Don't compare grades with the other annotators until everyone is done.

## Examples
- Team needs React + UI/UX + FastAPI, already has FastAPI. Candidate: "Frontend person,
  React, UI/UX Design". -> **3**
- Same team. Candidate: "ML student, Python, PyTorch, interested in education". -> **0**
  (nothing missing is covered), or **1** if the idea is in education.
- Same team. Candidate lists 14 skills including React, bio "I list everything I've ever
  touched". -> your call; that's exactly what this eval measures.

## How to submit
1. Copy `eval/human/sheet.csv` to `eval/human/labels/<your-first-name>.csv`.
2. Open it in Google Sheets or Excel, fill the `grade` column with 0, 1, 2 or 3, and save as CSV.
3. When everyone is done (aim for 3 people), run from `backend/`:
   `python -m eval.human.score_human_eval`
   This writes `docs/results/human_eval.md`.
