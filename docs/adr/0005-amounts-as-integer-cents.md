# 0005 – Monetary amounts as integers in cents

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

The CSV provides amounts in German format (`-1.234,56`). Totals by category and period must be correct to the cent. Floating-point numbers lead to rounding errors in totals; SQLite has no true decimal type.

## Decision

Amounts are stored as **integers in cents** everywhere in the backend and in the database (`amount_cents`), together with the currency. During import, they are parsed via `decimal.Decimal` and then converted to cents. The API returns cent values; the frontend formats them for display with `Intl.NumberFormat`. Sign: negative = expense, positive = income.

## Alternatives considered

- **Float** – rounding errors, ruled out.
- **Decimal as TEXT in SQLite** – exact, but totals in SQL are cumbersome and slower.

## Consequences

- Positive: Exact totals directly in SQL (`SUM(amount_cents)`), simple comparisons for duplicate detection.
- Negative: Conversion at the edges (import, display) must be done consistently; foreign currencies with a different number of decimal places would require an extension (EUR only in the MVP).
