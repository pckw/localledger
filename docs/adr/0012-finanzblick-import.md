# 0012 – Import from Finanzblick with category mapping

- **Status:** Accepted
- **Date:** 2026-12-22
- **Deciders:** Patrick

## Context

Patrick wants to take over the transactions maintained in the "Finanzblick" app, including their categories. Its CSV export differs from the bank export: it can contain several accounts, brings its own two-level categories, and the texts of the transactions (recipient, purpose, booking text) differ from the bank export. Duplicate detection via the fingerprint (concept 5.3) therefore does not recognize the same transaction from both sources.

## Decision

- Finanzblick gets its **own import workflow**: choose an account; map each category in the file to an existing one, create it or leave it out; then confirm. The module `importers/finanzblick.py` sits next to the bank importers but does not implement the `BankImporter` interface.
- Only **one account** is imported from the file. If it does not match the app's account number (a German IBAN is reduced to the account number), the user must confirm this.
- Imported categories count as **set by hand** (`manual`); rules do not overwrite them.
- **Cross-source duplicates** are detected in both directions by booking date and amount only; each existing transaction covers at most one new row. Such rows are not created. In the Finanzblick import, the existing transaction can take over the category and the note, unless its category was set by hand.
- For this purpose, `import_batch` remembers the format (`format_id`).
- The category mapping is not saved.

## Alternatives considered

- **Finanzblick as a regular bank importer**: without a mapping step, the categories would be lost or created without asking.
- **Fingerprint only**: with overlapping periods, almost every transaction would be in the app twice.
- **Additionally comparing the counterparty**: the spellings differ (umlauts, shortened names), so many duplicates would remain.

## Consequences

- Positive: The maintained categories are preserved, even for transactions that are already there from the bank export.
- Negative: Two different payments with the same date and amount from different sources are treated as the same one. The preview only shows their number.
- Negative: If the booking dates of the sources differ or split bookings are broken down into parts, duplicates arise.
- Negative: A deleted transaction (ADR 0011) can reappear via the respective other source.
