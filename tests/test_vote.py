import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from vote import majority3, normalize, vote_index  # noqa: E402


def test_normalize_spacing_and_frac():
    assert normalize(r"\left( \dfrac{1}{2} \right).") == normalize(r"(\frac{1}{2})")


def test_majority_wins_over_strong_prior():
    assert vote_index(["2", "2", "3"], [0.1, 0.1, 0.9]) in (0, 1)


def test_tie_goes_to_strongest_prior():
    assert vote_index(["1", "2", "3"], [0.2, 0.9, 0.5]) == 1


def test_equivalent_forms_are_not_merged_without_labels():
    # 1/2 and 0.5 are different text, so this is a three-way tie and the strongest prior wins
    assert vote_index([r"\frac12", "0.5", "0.6"], [0.75, 0.80, 0.95]) == 2


def test_vectorized_matches_reference():
    rng = np.random.default_rng(1)
    codes = rng.integers(0, 3, size=(500, 3, 7))
    correct = rng.integers(0, 2, size=(500, 3, 7))
    prior = [0.9, 0.5, 0.1]                      # member 0 strongest, so ties go to member 0
    fast = majority3(codes, correct)
    fast = np.where(fast >= 0, fast, correct[:, 0])
    for t in range(500):
        for p in range(7):
            i = vote_index([str(x) for x in codes[t, :, p]], prior)
            assert fast[t, p] == correct[t, i, p]
