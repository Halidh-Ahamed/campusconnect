# Student test plan (≈20 min per student)

Goal: learn if students would actually use this to form teams, and where it breaks. Aim for 8–15 students from at least 3 departments and years.

## Setup
- Share the deployed link (or run locally and use your laptop).
- Ask them to think aloud. Don't help unless they're stuck for 60+ seconds; note where.
- Seed one hackathon that's actually coming up at your university.

## Tasks (time each, note success/fail)
1. Sign up with your university email and verify.
2. Fill your profile: at least 3 skills, interests, contact handle (GitHub optional).
3. Find a team you'd actually want to join. Open it and read "why this fit".
4. Apply to it with a short note.
5. Post your own team idea. Use "Analyze idea". Did the suggested domain/skills make sense?
6. (Pair two testers) Owner accepts the applicant. Can both see each other's contact?
7. Report or block someone (just find where it is; cancel the dialog).

## What to record (spreadsheet columns)
`tester_id, dept, year, task, success (y/n), time_sec, where_stuck, quote`

## Feedback form (make it in Google Forms, free; put the link in `VITE_FEEDBACK_URL`)
1. How do you find hackathon teammates today? (WhatsApp groups / friends / Discord / don't participate / other)
2. How hard is that? (1 very easy – 5 very hard)
3. Did the fit score match your own judgement of the teams? (1 not at all – 5 exactly)
4. Were the "Analyze idea" suggestions useful? (1–5) What was wrong?
5. Would you use this for the next hackathon? (yes / maybe / no) Why?
6. Is showing your contact only after acceptance the right privacy level? (too private / right / too open)
7. One thing that confused you:
8. One feature you'd want before you'd use it:
9. Would you recommend it to a friend? (0–10)

## After testing
- Summarise: task success rate, median time per task, top 3 confusions, NPS.
- Export the interaction log for analysis: `python -m scripts.export_events events.csv` (apply → accept rates by fit-score bucket tells you if the score predicts real decisions).
