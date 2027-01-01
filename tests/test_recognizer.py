"""Tests of what is learned from the photos, with made-up descriptions."""

import numpy as np

from custom_components.roborock_vision.recognizer import Recognizer, measure

PETS = ["cat", "dog", "rabbit", "ferret", "parrot"]


def photos(pets, count, seed=1, noise=0.9):
    """Return descriptions: one direction per pet, one they share, and some noise."""
    names = np.random.default_rng(0).normal(size=(len(PETS) + 2, 384))
    names /= np.linalg.norm(names, axis=1, keepdims=True)
    rng = np.random.default_rng(seed)
    labels = [pet for pet in pets for _ in range(count)]
    found = []
    for label in labels:
        index = PETS.index(label) if label in PETS else len(PETS)
        other = rng.normal(size=384) / np.sqrt(384) * noise
        vector = names[index] + 0.7 * names[-1] + other
        found.append(vector / np.linalg.norm(vector))
    return np.array(found), labels


def test_known_pets_are_sorted():
    learned = Recognizer(*photos(PETS, 8))
    asked, labels = photos(PETS, 20, seed=2)
    guesses = learned.guess(asked)
    alone = [
        (g.label, label) for g, label in zip(guesses, labels, strict=True) if g.certain
    ]
    assert len(alone) > 80
    assert all(guess == label for guess, label in alone)


def test_an_unknown_pet_waits_for_the_user():
    learned = Recognizer(*photos(PETS, 8))
    asked, _ = photos(["newcomer"], 30, seed=3)
    assert sum(guess.certain for guess in learned.guess(asked)) <= 1


def test_four_photos_are_not_enough():
    learned = Recognizer(*photos(PETS, 4))
    guesses = learned.guess(photos(PETS, 5, seed=4)[0])
    assert not any(guess.certain for guess in guesses)


def test_uneven_numbers_of_photos():
    many, few = photos(["cat"], 100), photos(["dog"], 5, seed=5)
    learned = Recognizer(np.concatenate([many[0], few[0]]), many[1] + few[1])
    guesses = learned.guess(photos(["dog"], 20, seed=6)[0])
    assert all(guess.label == "dog" for guess in guesses)


def test_measure():
    features, labels = photos(PETS, 10)
    days = [str(index % 3) for index in range(len(labels))]
    result = measure(features, labels, days)
    assert result["right"] == 1 and result["sorted"] > 0.7
    assert measure(features, labels, ["1"] * len(labels)) is None
    assert measure(features[:10], labels[:10], days[:10]) is None
