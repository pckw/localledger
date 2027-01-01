# 0011 – Remember deleted transactions by their duplicate key

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Patrick

## Context

It should be possible to delete transactions in the user interface. Bank exports overlap, however (concept 5.3): a deleted transaction would appear again in the next export and, without further measures, would be created again.

## Decision

- Deleting permanently removes the transaction from `transaction`.
- Its duplicate key (`account_id`, `fingerprint`, `occurrence`) and the time of deletion go into the new table `deleted_transaction`. No other data from the bank export is stored there.
- Duplicate detection counts these keys like existing transactions. A later import therefore does not create the transaction again; the preview counts it as a duplicate.
- Rules created from the transaction remain (`created_from_transaction_id` becomes empty).
- A deleted transaction cannot be restored in the MVP, except via a backup (ADR 0009).

## Alternatives considered

- **Soft delete (field `deleted_at` in `transaction`)**: allows restoring. But every query (list, reports, rules, counts) would have to filter out deleted transactions, a source of errors that is easily forgotten.
- **Permanent deletion without remembering**: simple, but overlapping imports bring deleted transactions back.

## Consequences

- Positive: Deleted transactions stay deleted, and all existing queries remain unchanged.
- Negative: No "trash". Anyone who accidentally deletes a transaction can only get it back via a backup.
- Negative: Deliberately re-importing a deleted transaction is not supported.
