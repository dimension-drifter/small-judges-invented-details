"""Critic checks: length, automated openers, and sentence-length variation (only with 3+ sentences)."""

from __future__ import annotations

from study.critic import critique


def test_clean_note_scores_100() -> None:
    result = critique("Hi Mara, loved your talk on tidal sensors. I lead field ops at Kelpworks. Best, Olu")
    assert (result.score, result.issues, result.passed) == (100, (), True)


def test_over_300_characters_fails() -> None:
    result = critique("Hi Mara, " + "your tide work is great and " * 11)
    assert not result.passed and "at most 300" in result.issues[0]


def test_opener_is_case_and_apostrophe_insensitive() -> None:
    assert not critique("Hi Mara. I\u2019M REACHING OUT about your tide work.").passed


def test_even_sentences_flagged_only_with_three_or_more() -> None:
    assert critique("I liked your post. I run a lab.").issues == ()
    three = critique("I liked your post. I run a lab. I want to chat.")
    assert (three.score, three.passed, len(three.issues)) == (80, True, 1)
