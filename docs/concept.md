# LocalLedger – MVP concept

As of: 2026-12-19 · Status: agreed (open questions answered, see section 11)

## 1. Goal and scope

A desktop app that helps me keep an eye on my finances. All data stays local on the computer. The app runs on **macOS, Windows and Linux** ([ADR 0006](adr/0006-platform-independence.md)).

**Constraints for the MVP**

- The data model supports multiple accounts; in the MVP, the user interface works with **exactly one account**.
- **Pending transactions are ignored**; only booked transactions are imported.
- At the start, the **transactions of the last 2 years** are imported (one-time initial import, possibly from several files), after that new exports on an ongoing basis.

**MVP features**

1. Import of transaction details as CSV (bank export)
2. Categorization of transactions (manual and rule-based)
3. Display of transactions by category (selectable period, drill-down to the individual transaction)

**Not in the MVP** (deliberately excluded, the architecture keeps the door open)

- Budgets, savings goals, forecasts
- Direct bank access (FinTS/HBCI, PSD2)
- Bank formats other than the present one (the importer is extensible)
- Synchronization between devices, multi-user operation
- Split bookings (one transaction across several categories); added on 2026-12-31, see 6.4

## 2. Analysis of the sample CSV

File: `data/Umsatzübersicht_999999999.csv`

| Property | Finding |
|---|---|
| Encoding | UTF-8 **with BOM** (`EF BB BF`) → read with `utf-8-sig` |
| Line ending | LF |
| Separator | Semicolon `;`, no quotation marks |
| Number of columns | 12 (also padded with empty fields in the header blocks) |
| Number format | German: thousands separator is a period, decimal comma, leading minus (`5.235,35`, `-21,42`) |
| Date format | `TT.MM.JJJJ` (DD.MM.YYYY); export date as `TT.MM.JJJJ, HH:MM:SS` |
| Empty values | `n/a`; IBAN/BIC partly masked as `XXXX` |

**Structure of the file: several blocks instead of a plain table**

```
Line 1    Allgemeine Informationen
Line 2    Konto;Inhaber;Exportdatum
Line 3    999999999;Tom Test, Lisa Test;19.12.2026, 16:52:44
Line 4    (empty)
Line 5    Kontostand
Line 6    Saldo;Währung für Saldo;Datum;max. Verfügungsrahmen;Währung …
Line 7    5.235,35;EUR;19.12.2026;5.235,35;EUR
Line 8    Kontoumsätze
Line 9    Header row of the transactions
Line 10+  Transactions (newest first)
```

**Columns of the transaction table**

| CSV column | Example | Target in the data model |
|---|---|---|
| `Buchung ` (with a trailing space!) | `17.12.2026` | `booking_date` |
| `Valuta` | `17.12.2026` or `vorgemerkt` | `value_date`; `vorgemerkt` (pending) → skip row |
| `Sender / Empfänger` | `REWE Markt GmbH` | `counterparty` |
| `IBAN` | `XXXX`, `n/a` | `counterparty_iban` |
| `BIC` | `XXXX`, `n/a` | `counterparty_bic` |
| `Buchungstext` | `Lastschrift (Einzugsermächtigung)` | `booking_text` |
| `Verwendungszweck` | `VISA XXX Hamburg 36,17 EUR 16.12.   10355411` | `purpose` |
| `Kategorie` | `Lebensmittel` | ignored (only in `raw`) |
| `Stichwörter` | `n/a` | `bank_tags` |
| `Umsatz geteilt` | `n/a` | `bank_split` (only stored in the MVP) |
| `Betrag` | `-36,17` | `amount_cents` (integer) |
| `Währung` | `EUR` | `currency` |

**Special cases the importer must handle**

- **Pending transactions**: `Valuta = vorgemerkt`, purpose "Vorgemerkter Umsatz: …", category `n/a`. In the sample, the booking date (Dec 29) is even after the export date. Such transactions change until they are booked (text, date, sometimes amount). **Decision: they are skipped during import** and only counted in the preview. Once booked, they come in regularly with the next export.
- **No unique transaction ID** in the export → duplicate detection via a fingerprint.
- **Find the header row instead of assuming a line number**: the importer looks for the row after `Kontoumsätze` or the row that starts with `Buchung`. Column names are trimmed.
- **Use the metadata**: account number (assignment to the account), export date and balance (plausibility check, display of the account balance).
- **Bank categories are usable but not reliable** (e.g. "BESUCH ACTION ARENA" → "Ärzte & Krankenhaus" (doctors & hospital)). They are therefore not used (decision of 2026-12-20, see chapter 11).
- **The purpose contains noise** (multiple spaces, card references, original amount/date). For rules and the fingerprint, a normalized text is used (lowercase, whitespace collapsed).
- **Card payments** appear as "Lastschrift" (direct debit) with `VISA …` in the purpose; the merchant name is in `Sender / Empfänger`.
- **Credits** have positive amounts (including refunds, e.g. a "netflix" standing order from a private individual).
- The sample file contains personal data (name, account number). Real exports do not belong in the Git repository (`.gitignore`); there is an anonymized fixture for tests.

## 3. Architecture

### 3.1 Overview

```
┌──────────────────────── Desktop window (pywebview) ────────────────────────┐
│  Frontend: React + TypeScript (Vite build, static files)                   │
│  Views: Import · Transactions · Reports · Categories & Rules               │
└───────────────▲────────────────────────────────────────────────────────────┘
                │ HTTP/JSON on 127.0.0.1 (random port + session token)
┌───────────────┴────────────────────────────────────────────────────────────┐
│  Backend: Python                                                           │
│  api/        FastAPI routers, Pydantic schemas (thin layer)                │
│  services/   Import · categorization · reports (application logic)         │
│  importers/  Bank format parsers (one module per format)                   │
│  domain/     Entities, monetary amounts, rule engine (no I/O)              │
│  db/         SQLAlchemy models, repositories, Alembic migrations           │
└───────────────▲────────────────────────────────────────────────────────────┘
                │
        SQLite file in the user data directory (platformdirs)
```

A single Python process starts the FastAPI server in a background thread and opens a native window via pywebview, which loads the built frontend. For the user, it is a normal desktop app; for development, backend and frontend can be tested separately (frontend with the Vite dev server in the browser, backend with pytest).

### 3.2 Choice of frontend

Decided: **pywebview + React/TypeScript**, backend as a local FastAPI. Details and trade-offs in [ADR 0004](adr/0004-desktop-shell-pywebview-and-react.md).

**Platforms** ([ADR 0006](adr/0006-platform-independence.md)):

| | macOS | Windows | Linux |
|---|---|---|---|
| WebView in the window | WebKit (WKWebView) | Edge WebView2 (preinstalled from Windows 10/11) | WebKitGTK (GTK backend) or Qt WebEngine |
| Data directory (platformdirs) | `~/Library/Application Support/LocalLedger` | `%LOCALAPPDATA%\LocalLedger` | `~/.local/share/localledger` |
| Distribution (PyInstaller) | `.app` (later `.dmg`) | Folder/`.exe` (later installer) | Folder/AppImage |
| System packages for development | – | – | GTK 3, WebKitGTK and, for building PyGObject 3.50 (pinned by pywebview), `libgirepository1.0-dev`, `libcairo2-dev`, `pkg-config` |

PyInstaller does not cross-compile; each platform is built on its own operating system, in practice via a CI build matrix (e.g. GitHub Actions with macOS, Windows and Ubuntu runners). Development initially takes place on macOS; the backend tests run in CI on all three systems from the start. CI tests with the lowest supported Python version (3.12), so that the runner's arbitrary default does not decide.

| Option | Pros | Cons | Conclusion |
|---|---|---|---|
| **pywebview + React (recommended)** | One Python process, one installer (PyInstaller); modern UI ecosystem (tables, charts); frontend can later be packaged in Tauri/Electron without backend changes | Two languages (Python + TS); WebView differences per OS | Best compromise between UI quality and simple distribution |
| Tauri + React + Python sidecar | Small, fast app, good OS integration | Rust toolchain, sidecar packaging of the Python backend takes a lot of effort | Sensible later step, too much infrastructure for the MVP |
| Electron + React + Python sidecar | Very widespread, uniform Chromium engine | Large (>100 MB), also has the sidecar problem | No advantage over Tauri/pywebview |
| PySide6 (Qt) | Python only, real native widgets, strong tables | Charts and modern styling more laborious; UI code tightly bound to Python | Good alternative if only one language is wanted |
| NiceGUI / Flet | Python only, very quick start | Less control over complex tables/charts, smaller ecosystem | Good for prototypes, limiting in the long run |

**Frontend building blocks (suggestion):** Vite, React, TypeScript, TanStack Query (server state), TanStack Table (transaction list), Apache ECharts (charts), a lean component kit (e.g. Mantine). The exact libraries are chosen during project setup.

### 3.3 Backend building blocks

- Python ≥ 3.12, package and environment management with **uv**
- **FastAPI** + Pydantic for the local API
- **SQLAlchemy 2** (ORM) + **Alembic** for schema migrations
- **SQLite** as the database ([ADR 0003](adr/0003-local-data-storage-with-sqlite.md))
- **pytest**, **ruff** (lint + format), **mypy** (strict for `domain/` and `services/`)
- **platformdirs** for the storage location, **pywebview** for the window, **PyInstaller** for distribution
- Paths only via `pathlib`/`platformdirs`, always open files with an explicit encoding (the system default on Windows is not UTF-8)

### 3.4 Security and privacy

- The server binds exclusively to `127.0.0.1` on a random free port.
- At startup, a random session token is generated and passed to the frontend; every API request must include it. This prevents other websites in the browser from talking to the local API.
- No telemetry, no outbound network access.
- Raw data from the import is stored as well (traceability); backup = copy of the SQLite file (export function in the app).

## 4. Data model

Amounts are stored as **integers in cents** (no floating-point numbers, [ADR 0005](adr/0005-amounts-as-integer-cents.md)). Date values as ISO dates.

**Multiple accounts:** All transactions, imports and the bank mapping belong to an `account`; the model thus supports multiple accounts from the start. In the MVP, there is no account selection in the user interface: the account is created from the account number in the CSV during the first import; a file with a different account number is rejected with a clear message. Categories and rules apply across accounts.

```
account ──< import_batch ──< transaction >── category ──< rule ──< rule_condition
                                   │             │
                                   └─────────────┘ (category_id, nullable)
deleted_transaction (duplicate keys of deleted transactions)
```

### `account`
| Field | Type | Note |
|---|---|---|
| id | int PK | |
| account_number | text unique | from the CSV metadata (`Konto`) |
| name | text | freely chosen, e.g. "Girokonto" (checking account) |
| holder | text | from the CSV (`Inhaber`) |
| currency | text | `EUR` |
| import_format | text | importer identifier, e.g. `bank_umsatzuebersicht_v1` |

### `import_batch`
| Field | Type | Note |
|---|---|---|
| id | int PK | |
| account_id | FK | |
| file_name | text | |
| file_sha256 | text | detects a repeated import of the same file |
| exported_at | datetime | from the CSV |
| imported_at | datetime | |
| balance_cents / balance_date | int / date | balance according to the export |
| rows_total, rows_new, rows_duplicate, rows_pending_skipped | int | import log |
| format_id | text | format of the file (bank export or Finanzblick), see 5.5 |

### `transaction`
| Field | Type | Note |
|---|---|---|
| id | int PK | |
| account_id | FK | |
| import_batch_id | FK | first import that created the transaction |
| booking_date | date | |
| value_date | date | |
| counterparty | text | |
| counterparty_iban, counterparty_bic | text null | `n/a`/`XXXX` → null |
| booking_text | text | |
| purpose | text | original |
| purpose_normalized | text | for rules/search |
| amount_cents | int | negative = expense |
| currency | text | |
| bank_tags, bank_split | text null | original values from the bank (`Stichwörter`, `Umsatz geteilt`) |
| fingerprint | text | see 5.3 |
| occurrence | int | consecutive number for identical fingerprints |
| category_id | FK null | null = uncategorized |
| category_source | text | `manual` / `rule` / `kept` / `none` (see 6.1) |
| rule_id | FK null | which rule matched |
| note | text null | the user's own note |
| raw | json | original CSV row |
| split_parent_id | FK null | set for parts of a split transaction: the original (see 6.4) |

Uniqueness: `UNIQUE(account_id, fingerprint, occurrence)`. Only booked transactions are stored, so there is no status field.

### `category`
| Field | Type | Note |
|---|---|---|
| id | int PK | |
| name | text | |
| parent_id | FK null | two levels: main category › subcategory |
| kind | text | `expense` / `income` / `transfer` |
| color | text | for charts |
| sort_order | int | |
| archived | bool | hide without losing transactions and rules |
| running_cost | bool | counts towards the running costs (section 7); new subcategories take over the value of the main category |
| running_cost_manual_cents | int null | monthly value set by hand (cents, signed), replaces the calculated one; no effect on transactions |
| running_cost_manual_year_cents | int null | the same per year; both values are always set or cleared together |

**Deleting** a category (after a warning) also deletes its subcategories and the rules that point to it. Its transactions then have no category and do not count as manually categorized (`category_source = none`), even if the category had been set by hand before. They are therefore picked up again the next time the rules are applied. Anyone who wants to keep transactions and reports archives the category instead.

`transfer` (e.g. a transfer between own accounts, credit card settlement) is hidden by default in income/expense reports.

### `rule` and `rule_condition`
| `rule` | Type | Note |
|---|---|---|
| id | int PK | |
| name | text | |
| category_id | FK | target |
| priority | int | smaller = earlier |
| active | bool | |
| created_from_transaction_id | FK null | "Create rule from transaction" |

| `rule_condition` | Type | Note |
|---|---|---|
| rule_id | FK | all conditions of a rule are combined with AND |
| field | text | `counterparty`, `purpose`, `booking_text`, `counterparty_iban`, `amount`, `direction` |
| operator | text | `contains`, `equals`, `starts_with`, `regex`, `between`, `is` |
| value | text | pattern or limits |

### `deleted_transaction`
| Field | Type | Note |
|---|---|---|
| id | int PK | |
| account_id | FK | |
| fingerprint, occurrence | text, int | duplicate key of the deleted transaction (5.3) |
| deleted_at | datetime | |

Transactions can be deleted in the transaction list (after confirmation, also several at once). The transaction itself is removed; only its duplicate key remains here. This way, a later, overlapping import does not create it again (ADR 0011).

## 5. Import workflow

### 5.1 Workflow from the user's perspective

1. Choose one or **several files** via drag & drop or file dialog.
2. The app detects the format and the account (first import → create the account and give it a name; different account number → rejection, see 4).
3. **Preview**: number of new transactions, duplicates, skipped pending transactions, period, balance according to the export, warnings (e.g. unreadable rows).
4. Confirm → import in one database transaction, then automatic categorization of the new transactions.
5. Result view with a link "X transactions still uncategorized".

### 5.1a Initial import of the last 2 years

The goal is to have the transactions of the last 24 months in the app at the start (at about 100–200 transactions per month, roughly 2,500–5,000 rows, not an issue for SQLite).

- Many banks limit the period of a CSV export. The import therefore accepts **several files at once** (e.g. one export per quarter or half-year). The files are processed one after another; the preview shows a total across all files.
- Overlapping periods between the files are not a problem, because duplicate detection (5.3) covers all transactions already imported and those processed in the same run.
- The preview shows the covered period and **gaps** (months without transactions between the first and last date) as a note, so that missing exports are noticed.
- After the initial import, categorizing the old data is the biggest effort. Support: transaction list grouped by counterparty ("REWE: 87 transactions → groceries, save as rule").

### 5.2 Technical steps

```
Read file (utf-8-sig)
  → Format detection: each importer checks via detect() whether it understands the file
  → Parse metadata (account, holder, export date, balance)
  → Find header row, trim column names, check required columns
  → Parse rows → ParsedTransaction (date, amount as Decimal → cents, n/a → None);
    skip and count rows with Valuta "vorgemerkt"
  → Validation (valid date, valid amount, currency EUR); collect faulty rows, do not abort
  → Compute fingerprint + occurrence
  → Compare with the database → ImportPreview
  → (after confirmation) write + categorize + import_batch log
```

Importer interface (simplified):

```python
class BankImporter(Protocol):
    format_id: str
    def detect(self, text: str) -> bool: ...
    def parse(self, text: str) -> ParsedStatement: ...  # metadata + list of ParsedTransaction
```

New bank formats = new module in `importers/` plus a test file, without changes to services or UI.

### 5.3 Duplicate detection

Bank exports typically overlap (e.g. "last 90 days"). Without a transaction ID, the following applies:

**Fingerprint** = SHA-256 over
`account_id | booking_date | amount_cents | normalize(counterparty) | normalize(booking_text) | normalize(purpose)`

`normalize` = trim, lowercase, collapse multiple spaces into one.

**Identical transactions on the same day** (e.g. the same coffee twice) have the same fingerprint. For each file, it is therefore counted how often a fingerprint occurs (`occurrence` 1, 2, …). During import, only the occurrences that exceed the number in the database are inserted. Example: the DB has the fingerprint 1×, the new file 2× → 1 new transaction.

**Deleted transactions** count like existing ones in the comparison: their fingerprint and `occurrence` from `deleted_transaction` increase the known number. They therefore appear as duplicates in the preview.

**Same file again**: the file hash is compared with `import_batch.file_sha256`; the preview points this out (all rows would be duplicates).

**Pending transactions** are not imported at all and play no role in duplicate detection. Once the bank books them, they appear as normal transactions in the next export.

**Edge case**: if the bank subsequently changes the text of a booked transaction, a seemingly new transaction arises. The preview therefore marks "possible duplicates" (same date ± 2 days, same amount, same counterparty, but a different fingerprint) for a manual decision. In the MVP, a note is sufficient; merging comes later.

### 5.4 Error handling

- File not recognized → clear message with the expected characteristics.
- Individual faulty rows → are skipped and listed with their line number in the preview.
- The file's account does not match the selected account → warning.
- Balance plausibility (optional): sum of transactions since the last import vs. difference in balance, only as a note.

### 5.5 Import from Finanzblick (ADR 0012)

To take over the transactions previously maintained in the "Finanzblick" app, the import tab offers the source "Finanzblick".

1. Choose the CSV export ("Buchungsliste"). UTF-8, semicolon, one header row; used are `Buchungsdatum`, `Wertstellungsdatum`, `Empfaenger`, `Verwendungszweck`, `Buchungstext`, `Betrag`, IBAN (column before `BIC`), `BIC`, `Kategorie`, `ParentKategorie`, `Konto`, `Notiz`, `Schlagworte`, `Splitbuchung`. All other columns remain only in `raw`.
2. If the file contains several accounts, the user chooses one. If it does not match the app's account, confirmation is required.
3. Each category in the file (with its parent category) is mapped to an existing category, newly created (name, main category and kind can be changed) or left out. The category with the same name is preselected (umlauts and "ae/oe/ue" are treated as equal), otherwise "create new".
4. Imported categories count as set by hand. Transactions without a category go through the rules.
5. Transactions already present from the bank export with the same booking date and amount are not created twice. If desired, they take over the category. Conversely, a later bank import also skips transactions that already came from Finanzblick.

An import in progress (file and mapping) is kept when switching views in the app, until it is confirmed or discarded or the app is closed. The same applies to the preview of the bank export.

---

## 6. Categorization

### 6.1 Order

For each transaction, the first applicable source applies:

1. **Manually** set category (`manual`) – never overwritten by rules.
2. **Own rules** (`rule`) – by priority, the first matching rule wins.
3. **Kept category** (`kept`) – comes from a deleted rule or a transaction whose "manual" mark was removed. It stays until a rule matches.
4. Otherwise **uncategorized** (`none`).

The bank's categories from the export are not used.

The **"manuell"** (manual) mark can be removed in the transaction list. The category then remains as `kept`, and rules may change it again. If "no category" had been set by hand, the transaction simply becomes uncategorized.

### 6.2 Rules

- Conditions on counterparty, purpose, booking text, IBAN, amount (range) and direction (income/expense); several conditions are combined with AND.
- Text comparisons run on normalized values (case-insensitive).
- Examples:
  - Counterparty contains "rewe" or "edeka" → Lebensmittel (groceries; one rule each or regex `rewe|edeka`)
  - Counterparty contains "netflix" and direction = expense → Abos & Streaming (subscriptions & streaming)
  - Booking text = "Dauerauftragsgutschrift" and counterparty = "Rüdiger Schaaf" → Erstattungen (refunds)
- **"Create rule from transaction"**: when categorizing manually in the transaction list, the app offers to suggest a rule based on the counterparty; the preview shows how many other transactions it would match.
- **Guided categorization**: the navigation shows how many transactions have no category and leads to them, grouped by counterparty. Choosing a category for a group creates a rule "counterparty equals ..." and applies it. After assigning a single transaction by hand, the app offers the same for its counterparty (with the direction as a second condition), unless a rule had categorized it. Both can be undone: the rule is deleted again and the transactions it still categorizes get their former category back.
- **Reapply rules**: to all transactions not categorized manually (e.g. after creating a rule). Result: "N transactions recategorized".
- **Delete rule**: the transactions it categorized keep their category and still count as automatically categorized (`category_source = kept`). If another rule matches when the rules are applied, it takes over the transaction. Otherwise the category stays.
- The rule engine is in `domain/` as a pure function `(transaction, rules) → match`, so that it can be tested without a database.

### 6.3 Initial categories

At the first start, a suggested set with two levels is created (with German names in the app), e.g.:

- **Wohnen** (housing): Miete (rent), Nebenkosten (utilities), Renovierung & Instandhaltung (renovation & maintenance)
- **Lebenshaltung** (living expenses): Lebensmittel (groceries), Drogerie (drugstore), Kleidung (clothing)
- **Mobilität** (mobility): Treibstoff (fuel), ÖPNV (public transport), Auto (car)
- **Freizeit** (leisure): Kommunikation & Unterhaltung (communication & entertainment), Abos & Streaming (subscriptions & streaming), Ausgehen (going out), Urlaub (vacation)
- **Gesundheit** (health): Ärzte & Krankenhaus (doctors & hospital), Apotheke (pharmacy)
- **Versicherungen & Verträge** (insurance & contracts)
- **Einnahmen** (income): Gehalt (salary), Erstattungen (refunds), Sonstige Einnahmen (other income)
- **Umbuchungen** (transfers; kind = transfer)

### 6.4 Splitting transactions (ADR 0014)

In the transaction list, a transaction can be split into several bookings ("Aufteilen …"), e.g. a purchase into groceries and drugstore items.

- Each part has its own amount, category and note; date, counterparty and texts come from the original. Together, the parts must add up to exactly the booked amount. Individual parts may have a different sign (e.g. a deposit refund).
- The parts replace the original in the list, filters, rules and reports. They are marked with "Teil von …" (part of …) and are next to each other in the list.
- The original remains stored. Later imports still recognize it as a duplicate, and the split can be changed or undone. When it is undone, the previous category applies again.
- Only all parts together can be deleted.


## 7. Views (UI)

1. **Import**: file selection (several files possible), preview (new / duplicates / skipped pending / errors / period and gaps), confirmation, import history.
2. **Transactions**: table with date, counterparty, purpose, amount, category. Filters (period, category, uncategorized, text, income/expense; account filter only with the multi-account UI), grouping by counterparty for the initial categorization, inline category changes, multi-selection for bulk assignment and deletion, "Regel erstellen" (create rule), splitting into several bookings (6.4).
3. **Report by category** (core of the MVP):
   - Period selection: month, quarter, year, custom; back/forward navigation.
   - Key figures at the top: income, expenses, balance of the period.
   - Horizontal bar chart of expenses by category (sorted in descending order), income separately. Main categories expand into subcategories.
   - Table next to it: category, total, count, share of expenses. There is deliberately no comparison with earlier periods.
   - Click on a category → filtered transaction list (drill-down). "Zurück zur Auswertung" (back to the report) leads back to the same place. The report keeps its period and the transaction list its filters while the user looks at other views; a button resets the filters.
   - **Trend over time:** bars per month over the 12 months up to the end of the selected period (for longer periods, over the entire period), optionally "Einnahmen & Ausgaben" (income & expenses) with a balance line, "Ausgaben nach Kategorie" (expenses by category) or "Einnahmen nach Kategorie" (income by category), stacked by main category. The main categories can be selected and deselected individually or all at once; if only one is selected, the chart shows its subcategories. The selected period is highlighted; clicking a month selects it without shifting the months shown. The y-axis is zoomable (mouse wheel on the axis or buttons), dragging moves the visible section; it is kept per display type when the period changes. The values can also be expanded as a table. Chart with Apache ECharts (ADR 0007).
   - **Cumulative view:** toggle "Zeitraum" / "Kumuliert" (period / cumulative) for the entire report. In cumulative mode, key figures, categories and drill-down add up from January 1 to the end of the selected period (for periods crossing the turn of the year, the year of the end date counts). The trend over time shows the running total per month, which starts anew every January.
   - Transfers hidden by default.
   - **Sub-tab "Laufende Kosten" (running costs):** average costs per month by category, averaged over the last X months (selectable in steps of one month, as a whole number in a text field or with − and +; default 12 or as many as available).
     - The first and last month with transactions are never used, so that only complete months count. The exact reporting period is displayed. Months without transactions in between count.
     - Only categories selected for this in the "Kategorien" (categories) tab count, regardless of their kind: a selected income category (e.g. refunds) reduces the costs. Transactions without a category do not count.
     - Selected categories appear even without transactions in the period (archived ones only with transactions or a manual value).
     - The "pro Jahr" (per year) column is twelve times the calculated monthly average.
     - Every calculated value can be **overridden**, per month or per year; the other value is adjusted and saved as well (a yearly value stays exact, the monthly value is rounded to the cent). The manual value counts in all totals, stays saved regardless of the period and does not change any transactions; the calculated value is shown below it and can be restored. A manual value on a main category also replaces the values of its subcategories. Entries without a sign count as costs, for income categories as income.
     - Main categories of which only some of the transactions count are marked "teilweise" (partial); there, the drill-down is only available via the subcategories.
4. **Categories & rules**: create/rename/move/archive/delete categories (with a warning), colors, selection for the running costs (for a main category, it also applies to all subcategories, which can then be changed individually); rules with priority via drag & drop, test function "matches N transactions".

## 8. API (draft)

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/imports/preview` | Upload a file, compute the preview (write nothing) |
| POST | `/api/imports/{preview_id}/commit` | Run the import |
| POST | `/api/imports/finanzblick/preview` | Upload a Finanzblick file: accounts, categories, figures (write nothing) |
| POST | `/api/imports/finanzblick/{preview_id}/commit` | Import with category mapping |
| GET | `/api/imports` | Import history |
| GET | `/api/accounts` | Accounts with balance (exactly one in the MVP) |
| GET | `/api/transactions` | List with filters and pagination |
| PATCH | `/api/transactions/{id}` | Set category/note |
| GET/PUT/DELETE | `/api/transactions/{id}/split` | Read, save, undo a split |
| POST | `/api/transactions/bulk-categorize` | Bulk assignment |
| POST | `/api/transactions/delete` | Delete transactions (duplicate key remains) |
| GET/POST/PATCH/DELETE | `/api/categories` | Categories |
| GET/POST/PATCH/DELETE | `/api/rules` | Rules |
| POST | `/api/rules/test` | Number of matches of an (unsaved) rule |
| POST | `/api/rules/apply` | Reapply rules |
| GET | `/api/reports/by-category?from=&to=&kind=` | Totals by category |
| GET | `/api/reports/monthly?from=&to=` | Monthly trend |
| GET | `/api/reports/running-costs?months=` | Running costs: average per month by category |

FastAPI's OpenAPI description serves as the basis for generating TypeScript types for the frontend (e.g. `openapi-typescript`).

## 9. Project structure

```
finanzplaner/
├── AGENTS.md                  notes for coding agents and contributors
├── README.md
├── .gitignore                 incl. data/, *.sqlite, node_modules, dist
├── .github/workflows/         CI: tests on macOS/Windows/Linux, later builds
├── docs/
│   ├── concept.md             this document
│   └── adr/                   architecture decisions (ADR)
├── data/                      local bank exports (not versioned)
├── backend/
│   ├── pyproject.toml         uv, ruff, mypy, pytest
│   ├── alembic/               migrations
│   ├── src/localledger/
│   │   ├── __main__.py        startup: server thread + pywebview window
│   │   ├── config.py          paths (platformdirs), settings
│   │   ├── domain/            entities, Money, normalization, rule engine
│   │   ├── importers/         base.py, registry.py, umsatzuebersicht.py
│   │   ├── services/          import_service, categorization_service, report_service
│   │   ├── db/                models.py, session.py, repositories/
│   │   ├── platform/          OS-specific details (paths, WebView backend)
│   │   └── api/               app.py, routers/, schemas/
│   └── tests/
│       ├── fixtures/          anonymized sample CSVs
│       ├── unit/              domain, importers
│       └── integration/       services + SQLite in-memory, API
└── frontend/
    ├── package.json           pnpm, Vite, React, TypeScript
    └── src/
        ├── api/               generated types, fetch client
        ├── features/          import/, transactions/, reports/, categories/
        ├── components/        shared UI building blocks
        └── app/               routing, layout, theme
```

## 10. Work packages for the MVP

| # | Work package | Content | Depends on | Result / Definition of Done |
|---|---|---|---|---|
| AP0 | Project setup | Repo structure, `.gitignore`, uv project, Vite project, ruff/mypy/pytest, ESLint/Vitest, AGENTS.md, ADRs, CI workflow with tests on macOS/Windows/Linux | – | `uv run pytest` and `pnpm test` pass (empty), CI green on all three OSs |
| AP1 | Data model & DB | SQLAlchemy models, first Alembic migration, initial categories, storage location | AP0 | DB is created/migrated at startup; tests with in-memory SQLite |
| AP2 | CSV parser | Importer for the present format incl. metadata, `n/a`, German number format, skipping of pending transactions; format detection | AP0 | Unit tests with anonymized fixture and edge cases (BOM, thousands separator, pending, faulty row), green on all three OSs |
| AP3 | Import service | Fingerprint, occurrence comparison, multi-file import, account check (one account), gap detection, preview/commit, import log | AP1, AP2 | Repeated import creates 0 new transactions; several overlapping files (2 years) correct; foreign account number is rejected |
| AP4 | Categorization | Rule engine, priorities, bank mapping, "apply rules", "test rule" | AP1 | Unit tests of the engine; manual assignment is never overwritten |
| AP5 | Reports | Totals by category and period, previous period/previous year, monthly trend, filter for transfers | AP1 | Totals match the test data (to the cent) |
| AP6 | API | FastAPI routers for AP3–AP5, session token, OpenAPI → TS types | AP3–AP5 | API tests with TestClient |
| AP7 | Desktop shell | `__main__`: free port, server thread, pywebview window (WebKit/WebView2/WebKitGTK), dev mode with Vite | AP0, AP6 | App starts via `uv run localledger` with a window, checked on macOS, Windows and Linux |
| AP8 | UI: import | Multi-file selection, preview incl. period/gaps, confirmation, history | AP6, AP7 | 2 years of exports can be imported via the UI in one step |
| AP9 | UI: transactions & categorization | Table, filters, inline/bulk assignment, grouping by counterparty, rule from transaction | AP6, AP7 | 2 years of transactions can be categorized quickly |
| AP10 | UI: reports | Period selection, key figures, bar chart, table, drill-down | AP6, AP7 | Report by category for one month displayed correctly |
| AP11 | UI: categories & rules | Management, priorities, mapping | AP6, AP7 | Create, test and apply rules via the UI |
| AP12 | Packaging & backup | PyInstaller builds via CI matrix for macOS, Windows and Linux; DB export/import | AP7 | The built app starts without a development environment on all three OSs |

**Suggested order:** AP0 → AP1 + AP2 (in parallel) → AP3 + AP4 → AP5 → AP6 → AP7 → AP8 → AP9 → AP10 → AP11 → AP12.
This way, after AP3 the import is functionally complete and testable before UI work begins; the first visible milestone "import and view CSV" is reached after AP8.

## 11. Decisions on the open questions (2026-12-19)

| # | Question | Decision | Impact |
|---|---|---|---|
| 1 | Operating system | macOS, Windows and Linux | ADR 0006; CI tests on all three OSs from AP0, builds via CI matrix in AP12 |
| 2 | Accounts | Data model supports multiple accounts, exactly one account in the MVP | Chapter 4; no account selection in the UI, foreign account number is rejected |
| 3 | Categories | Initial categories from 6.3 are fine. Bank categories were initially a starting suggestion, have been ignored completely since 2026-12-20 | Chapters 6.1 and 6.3; migration removes assignments and bank categories |
| 4 | Pending transactions | Are ignored | Chapters 2, 4, 5: skipped during import, no status field |
| 5 | History | Import the transactions of the last 2 years | Chapter 5.1a: multi-file import, gap detection, grouping for the initial categorization |
| 6 | Frontend | React | ADR 0004 accepted |

ADRs 0003 to 0006 are thereby accepted.
