from datetime import date

from localledger.domain.dedup import (
    compute_fingerprint,
    decide_occurrences,
    is_possible_duplicate,
)
from localledger.domain.normalize import normalize_text
from localledger.domain.periods import find_month_gaps

DAY = date(2026, 12, 17)


def test_normalize_text() -> None:
    assert normalize_text("  VISA  XXX\tHamburg   36,17 ") == "visa xxx hamburg 36,17"
    assert normalize_text(None) == ""
    assert normalize_text("") == ""


def test_fingerprint_ignores_case_and_whitespace() -> None:
    a = compute_fingerprint("1", DAY, -3617, "REWE Markt", "Lastschrift", "VISA  XXX  Hamburg")
    b = compute_fingerprint("1", DAY, -3617, "rewe markt ", "LASTSCHRIFT", "visa xxx hamburg")
    assert a == b
    assert len(a) == 64


def test_fingerprint_changes_with_relevant_fields() -> None:
    base = compute_fingerprint("1", DAY, -3617, "REWE", "Lastschrift", "x")
    assert base != compute_fingerprint("2", DAY, -3617, "REWE", "Lastschrift", "x")
    assert base != compute_fingerprint("1", date(2026, 12, 18), -3617, "REWE", "Lastschrift", "x")
    assert base != compute_fingerprint("1", DAY, -3618, "REWE", "Lastschrift", "x")
    assert base != compute_fingerprint("1", DAY, -3617, "REWE", "Lastschrift", "y")
    assert base == compute_fingerprint("1", DAY, -3617, "REWE", "Lastschrift", "x")


def test_none_and_empty_texts_give_same_fingerprint() -> None:
    assert compute_fingerprint("1", DAY, 1, None, None, None) == compute_fingerprint(
        "1", DAY, 1, "", "", ""
    )


def test_occurrences_are_numbered_per_fingerprint() -> None:
    decisions = decide_occurrences(["a", "b", "a", "a"], {})
    assert [(d.fingerprint, d.occurrence) for d in decisions] == [
        ("a", 1),
        ("b", 1),
        ("a", 2),
        ("a", 3),
    ]
    assert all(d.is_new for d in decisions)


def test_only_occurrences_beyond_known_count_are_new() -> None:
    # Concept example: DB has the fingerprint once, new file twice -> one new.
    decisions = decide_occurrences(["a", "a"], {"a": 1})
    assert [d.is_new for d in decisions] == [False, True]


def test_known_more_often_than_in_file() -> None:
    assert not any(d.is_new for d in decide_occurrences(["a"], {"a": 3}))


def test_possible_duplicate_window() -> None:
    assert is_possible_duplicate(DAY, -100, "REWE", date(2026, 12, 19), -100, "rewe ")
    assert not is_possible_duplicate(DAY, -100, "REWE", date(2026, 12, 20), -100, "REWE")
    assert not is_possible_duplicate(DAY, -100, "REWE", DAY, -101, "REWE")
    assert not is_possible_duplicate(DAY, -100, "REWE", DAY, -100, "EDEKA")


def test_month_gaps() -> None:
    dates = [date(2025, 11, 3), date(2026, 2, 1), date(2025, 12, 24)]
    assert find_month_gaps(dates) == [(2026, 1)]
    assert find_month_gaps([]) == []
    assert find_month_gaps([DAY, DAY]) == []
    assert find_month_gaps([date(2026, 1, 1), date(2026, 4, 30)]) == [(2026, 2), (2026, 3)]
