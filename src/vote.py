"""Majority vote over final answers, as a three-member council without a critique round would do it."""
from __future__ import annotations

import re

import numpy as np

_STRIP = re.compile(r"\\left|\\right|\\!|\\,|\\;|\\displaystyle|\s")


def normalize(ans: object) -> str:
    """Cheap textual normalization of a LaTeX answer. Not a full equivalence check."""
    s = _STRIP.sub("", str(ans))
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    return s.rstrip(".")


def vote_index(answers: list[str], prior: list[float]) -> int:
    """Index of the member whose answer the council returns. Uses no labels.

    Answers are grouped by normalized text and the largest group wins. Ties go to the group holding the
    member with the highest prior (in the analysis: accuracy on the selection half only).
    """
    order = sorted(range(len(answers)), key=lambda i: -prior[i])
    groups: dict[str, list[int]] = {}
    for i in order:
        groups.setdefault(normalize(answers[i]), []).append(i)
    best = max(groups.values(), key=lambda g: (len(g), -order.index(g[0])))
    return best[0]


def majority3(codes: np.ndarray, correct: np.ndarray) -> np.ndarray:
    """Vectorized vote for many three-member councils at once.

    codes, correct: arrays of shape (councils, 3, problems); codes are integer ids of normalized answers.
    Returns an int array (councils, problems): 1/0 if a majority exists and is right/wrong, -1 if all three
    answers differ (then the caller breaks the tie by prior).
    """
    a, b, c = codes[:, 0], codes[:, 1], codes[:, 2]
    out = np.full(a.shape, -1, dtype=np.int8)
    ab_or_ac = (a == b) | (a == c)
    bc = (b == c) & ~ab_or_ac
    out[ab_or_ac] = correct[:, 0][ab_or_ac]
    out[bc] = correct[:, 1][bc]
    return out
