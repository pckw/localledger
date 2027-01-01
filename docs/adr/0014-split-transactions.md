# 0014 – Split transactions as separate transactions referencing the original

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Patrick

## Context

It should be possible to split a transaction into several bookings, e.g. a purchase into groceries and drugstore items. Each part needs its own amount and its own category. The list, filters, rules and reports should work with the parts. The import, however, must still recognize the original transaction as known (concept 5.3), also when matching with Finanzblick by date and amount (ADR 0012).

## Decision

- Each part is a separate record in `transaction` and references the original via `split_parent_id`. It takes over the date, counterparty and texts and has its own amount, category and note.
- The original remains stored unchanged. As soon as it has parts, it no longer appears in the list, rules and reports. For duplicate detection, in contrast, only the original counts.
- The two views are available as `counted()` and `imported()` in `db/repositories/splits.py`. Every query on `transaction` uses one of them.
- The parts always add up to exactly the amount of the original (at least two parts, none with €0). Different signs are allowed (e.g. a deposit refund).
- Categories chosen in the split dialog count as set by hand. Parts without a category remain open; rules may assign them later.
- Undoing a split deletes the parts; the original applies again with its previous category. Deleting is only possible for all parts together and also deletes the original (ADR 0011).

## Alternatives considered

- **A separate table with only amount and category per part**: separates bank data and split cleanly. But the list, filters, bulk assignment, rules and reports would have to combine two tables everywhere.
- **Replacing the original with the parts**: no special cases in the queries. But the original amount would be lost, and with it the ability to undo the split and to match with other sources.

## Consequences

- Positive: Parts behave like normal transactions everywhere, including bulk assignment and "Regel erstellen" (create rule).
- Negative: New queries must use `counted()` or `imported()`, otherwise split transactions are counted twice.
- Negative: Counts (e.g. "8 transactions") count the parts, not the bank's bookings.
