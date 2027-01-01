"""Matching category names of another app to the own categories."""

from collections.abc import Sequence

from localledger.domain.normalize import normalize_text

# Finanzblick writes umlauts as two letters.
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def fold_name(value: str) -> str:
    return normalize_text(value).translate(_UMLAUTS)


def suggest_category(
    parent: str | None, name: str, categories: Sequence[tuple[int, str, int | None]]
) -> int | None:
    """The category with the same name; ``categories`` are (id, name, parent id).

    Among several with that name the one under a main category called like
    ``parent`` wins; without it an ambiguous name gives no suggestion.
    """
    names = {category_id: fold_name(n) for category_id, n, _ in categories}
    same = [(cid, pid) for cid, n, pid in categories if fold_name(n) == fold_name(name)]
    if parent is not None:
        for category_id, parent_id in same:
            if parent_id is not None and names.get(parent_id) == fold_name(parent):
                return category_id
    return same[0][0] if len(same) == 1 else None
