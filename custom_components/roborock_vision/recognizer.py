"""Learns to tell pets apart from the photos sorted by the user. Plain calculations.

A photo is described by numbers that are close for similar animals. They come from the
optional recognition app. What is learned here only uses photos sorted by hand, so that
a mistake never teaches another one.
"""

from collections import Counter
from dataclasses import dataclass

import numpy as np

# Photos sorted by hand that a pet needs before others are sorted without asking.
MIN_PHOTOS = 5
MIN_PROBABILITY = 0.8
_ROUNDS = 250
_SCALE = 6.0
_DECAY = 0.01
_MIN_CHECKED = 20


@dataclass(frozen=True)
class Guess:
    """What a photo looks like."""

    label: str
    probability: float
    certain: bool


class Recognizer:
    """Knows the pets of one library."""

    def __init__(self, features: np.ndarray, labels: list[str]) -> None:
        """Learn from photos sorted by hand."""
        self._labels = sorted(set(labels))
        self._known = features
        self._owners = np.array([self._labels.index(label) for label in labels])
        self._counts = np.bincount(self._owners)
        self._center = features.mean(0)
        self._weights = self._learn()
        self._reach = self._find_reach()

    def _prepare(self, features: np.ndarray) -> np.ndarray:
        scaled = (features - self._center) * _SCALE
        return np.concatenate([scaled, np.ones((len(features), 1))], 1)

    def _learn(self) -> np.ndarray:
        """Fit a softmax regression where every pet weighs the same."""
        data = self._prepare(self._known)
        wanted = np.eye(len(self._labels))[self._owners]
        share = (1 / (len(self._labels) * self._counts))[self._owners][:, None]
        weights = np.zeros((data.shape[1], len(self._labels)))
        previous = weights.copy()
        step = 4 / (1 + (data**2).sum(1).max())
        for turn in range(_ROUNDS):
            ahead = weights + turn / (turn + 3) * (weights - previous)
            error = (_softmax(data @ ahead) - wanted) * share
            previous = weights
            weights = ahead - step * (data.T @ error + _DECAY * ahead)
        return weights

    def _find_reach(self) -> np.ndarray:
        """Return how close a photo must be to those of each pet to be believed."""
        near = self._known @ self._known.T
        np.fill_diagonal(near, -1)
        reach = np.full(len(self._labels), 2.0)
        for index, count in enumerate(self._counts):
            if count >= MIN_PHOTOS:
                own = self._owners == index
                reach[index] = np.quantile(near[own][:, own].max(1), 0.1) - 0.05
        return reach

    def guess(self, features: np.ndarray) -> list[Guess]:
        """Tell who is on each photo, and whether it can be sorted without asking."""
        chances = _softmax(self._prepare(features) @ self._weights)
        near = features @ self._known.T
        guesses = []
        for chance, close in zip(chances, near, strict=True):
            best = int(chance.argmax())
            certain = (
                len(self._labels) > 1
                and chance[best] >= MIN_PROBABILITY
                # The most similar photo must agree, and be similar enough: a new pet
                # looks a little like one of the others, but not that much.
                and self._owners[close.argmax()] == best
                and close.max() >= self._reach[best]
            )
            guesses.append(
                Guess(self._labels[best], round(float(chance[best]), 2), bool(certain))
            )
        return guesses


def measure(
    features: np.ndarray, labels: list[str], days: list[str]
) -> dict[str, float] | None:
    """Return how well photos are sorted, or nothing when there are too few.

    Each day is sorted with what the other days teach: photos of the same day look too
    much alike to be a fair test.
    """
    groups = sorted(set(days))
    if len(groups) < 2 or len(labels) < _MIN_CHECKED:
        return None
    if len(groups) > 5:
        # Five groups of whole days are enough.
        rank = {day: index % 5 for index, day in enumerate(groups)}
        owners = np.array([rank[day] for day in days])
    else:
        owners = np.array([groups.index(day) for day in days])
    sorted_alone = right = 0
    for group in set(owners.tolist()):
        others = owners != group
        taught = [label for label, other in zip(labels, others, strict=True) if other]
        if len(Counter(taught)) < 2:
            continue
        asked = [
            label for label, other in zip(labels, others, strict=True) if not other
        ]
        guesses = Recognizer(features[others], taught).guess(features[~others])
        for label, guess in zip(asked, guesses, strict=True):
            sorted_alone += guess.certain
            right += guess.certain and guess.label == label
    return {
        "sorted": round(sorted_alone / len(labels), 2),
        "right": round(right / sorted_alone, 2) if sorted_alone else 0.0,
    }


def _softmax(values: np.ndarray) -> np.ndarray:
    shifted = np.exp(values - values.max(1, keepdims=True))
    return shifted / shifted.sum(1, keepdims=True)
