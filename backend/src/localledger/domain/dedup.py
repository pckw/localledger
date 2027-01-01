"""Duplicate detection without bank transaction ids (concept 5.3)."""

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from localledger.domain.normalize import normalize_text

POSSIBLE_DUPLICATE_DAYS = 2


def compute_fingerprint(
    account_number: str,
    booking_date: date,
    amount_cents: int,
    counterparty: str | None,
    booking_text: str | None,
    purpose: str | None,
) -> str:
    """SHA-256 over account, date, amount and the normalized texts."""
    parts = (
        account_number.strip(),
        booking_date.isoformat(),
        str(amount_cents),
        normalize_text(counterparty),
        normalize_text(booking_text),
        normalize_text(purpose),
    )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class OccurrenceDecision:
    """Whether the n-th row with a fingerprint inside one file is new."""

    fingerprint: str
    occurrence: int
    is_new: bool


def decide_occurrences(
    fingerprints: Iterable[str], known_counts: Mapping[str, int]
) -> list[OccurrenceDecision]:
    """Number identical rows of one file and decide which ones are new.

    Each row gets ``occurrence`` = how often its fingerprint appeared so far
    in this file (1, 2, ...). A row is new only if that number exceeds how
    often the fingerprint is already known (database plus files processed
    earlier in the same run). Example: known 1x, file 2x -> one new row.
    """
    seen: Counter[str] = Counter()
    decisions: list[OccurrenceDecision] = []
    for fingerprint in fingerprints:
        seen[fingerprint] += 1
        occurrence = seen[fingerprint]
        decisions.append(
            OccurrenceDecision(
                fingerprint=fingerprint,
                occurrence=occurrence,
                is_new=occurrence > known_counts.get(fingerprint, 0),
            )
        )
    return decisions


def match_other_source(
    keys: Sequence[tuple[date, int]], others: Counter[tuple[date, int]]
) -> list[bool]:
    """Which rows already exist from another source (ADR 0012).

    The texts of two sources differ, so only booking date and amount are
    compared. Each entry of ``others`` absorbs one row; ``others`` is consumed.
    """
    matches: list[bool] = []
    for key in keys:
        found = others[key] > 0
        if found:
            others[key] -= 1
        matches.append(found)
    return matches


def is_possible_duplicate(
    booking_date: date,
    amount_cents: int,
    counterparty: str | None,
    other_booking_date: date,
    other_amount_cents: int,
    other_counterparty: str | None,
) -> bool:
    """Same amount and counterparty within +-2 days (different fingerprint assumed)."""
    return (
        amount_cents == other_amount_cents
        and normalize_text(counterparty) == normalize_text(other_counterparty)
        and abs((booking_date - other_booking_date).days) <= POSSIBLE_DUPLICATE_DAYS
    )
