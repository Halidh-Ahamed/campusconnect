# Complete your team: greedy set vs individual top-k

Embedding: `tfidf-hash`. Metric: share of the team's skill gap covered.

| Dataset | top-k coverage | greedy coverage | greedy better / worse (teams) |
|---|---|---|---|
| synthetic (90 teams x 40 candidates), k=2 | 1.00 | 1.00 | 1 / 0 of 90 |
| synthetic (90 teams x 40 candidates), k=3 | 1.00 | 1.00 | 0 / 0 of 90 |
| hand-written scenarios (30 x 60), k=2 | 0.83 | 1.00 | 11 / 0 of 30 |
| hand-written scenarios (30 x 60), k=3 | 0.88 | 1.00 | 7 / 0 of 30 |
