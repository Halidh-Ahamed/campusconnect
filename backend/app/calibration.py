"""
Turn a raw cosine similarity into a percentile: "this profile is more similar to this team
than X% of typical profile/team pairs". Raw cosines aren't comparable across models (MiniLM
puts unrelated texts around 0.1-0.2, TF-IDF at 0.0), so a fixed rescale like `cos / 0.6`
over- or under-states similarity depending on the backend. A percentile means the same thing
whichever model is deployed.

The reference distribution is built once per embedding backend from synthetic but realistic
profile and team texts made from the app's own domain/tech/skill vocabulary, paired at random.
"""
from __future__ import annotations

import random

import numpy as np

N_PAIRS = 600


def _reference_texts(seed: int = 13) -> tuple[list[str], list[str]]:
    from .ai import DOMAINS, SKILLS, TECH_CATEGORIES
    rng = random.Random(seed)
    skills, domains, techs = list(SKILLS), list(DOMAINS), list(TECH_CATEGORIES)
    profiles, teams = [], []
    for _ in range(N_PAIRS):
        sk = rng.sample(skills, rng.randint(2, 5))
        d = rng.choice(domains)
        profiles.append(f"I like building things with {', '.join(sk[:2])}. Skills: {', '.join(sk)}. "
                        f"Interests: {d.split(' /')[0].lower()}")
        d2, t2 = rng.choice(domains), rng.choice(techs)
        words2 = " ".join(rng.sample(DOMAINS[d2].split(), 4))
        need = rng.sample(skills, rng.randint(2, 4))
        teams.append(f"A {t2.lower()} project about {words2}. Needs: {', '.join(need)}. {d2} {t2}")
    return profiles, teams


class Calibrator:
    def __init__(self, embedder):
        profiles, teams = _reference_texts()
        P, T = embedder.encode(profiles), embedder.encode(teams)
        self.reference = np.sort(np.einsum("ij,ij->i", P, T))  # random (unrelated-on-average) pairs

    def percentile(self, cos: float) -> float:
        """Fraction (0-1) of reference pairs with a lower similarity."""
        return float(np.searchsorted(self.reference, cos, side="left") / len(self.reference))
