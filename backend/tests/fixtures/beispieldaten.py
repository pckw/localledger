"""Generate a fictitious bank export with about 500 transactions over 12 months.

All names, accounts and amounts are made up. The output is deterministic
(fixed seed), so the committed CSV can be regenerated exactly::

    uv run python tests/fixtures/beispieldaten.py
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

OUTPUT = Path(__file__).parent / "Umsatzübersicht_beispiel_12_monate.csv"
EXPORT_DAY = date(2026, 12, 19)
FIRST_DAY = date(2025, 12, 20)
START_BALANCE_CENTS = 4_120_55
ACCOUNT = "123456789"
HOLDER = "Erika Beispiel, Jonas Beispiel"
TEST_IBAN = "DE02120300000000202051"  # public example IBAN
TEST_BIC = "BYLADEM1001"
COLUMNS = 12

DEBIT = "Lastschrift (Einzugsermächtigung)"
STANDING_ORDER = "Dauerauftrag"
TRANSFER = "Überweisung"
CREDIT = "Gutschrift"
MONTHS = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]  # fmt: skip


@dataclass
class Row:
    day: date
    counterparty: str
    booking_text: str
    purpose: str
    bank_category: str
    cents: int
    iban: str = "XXXX"
    bic: str = "XXXX"
    keywords: str = "n/a"
    pending: bool = False


def euro(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}{whole:,}".replace(",", ".") + f",{rest:02d}"


def card(rng: random.Random, day: date, city: str, cents: int) -> str:
    paid = day - timedelta(days=rng.choice([0, 1, 1, 2]))
    return f"VISA XXX {city} {euro(-cents)} EUR {paid:%d.%m.}"


def month_starts() -> list[date]:
    starts = []
    current = date(FIRST_DAY.year, FIRST_DAY.month, 1)
    while current <= EXPORT_DAY:
        starts.append(current)
        current = date(current.year + current.month // 12, current.month % 12 + 1, 1)
    return starts


def in_range(day: date) -> bool:
    return FIRST_DAY <= day <= EXPORT_DAY


def fixed_costs(rng: random.Random) -> list[Row]:
    rows: list[Row] = []
    for start in month_starts():
        month = MONTHS[start.month - 1]
        own = {"iban": TEST_IBAN, "bic": TEST_BIC}
        monthly = [
            (1, "Beispiel Arbeitgeber GmbH", "Gehalt/Rente", f"Gehalt {month}", "Gehalt",
             345_678 + rng.choice([0, 0, 0, 12_050]), own),
            (1, "Hausverwaltung Muster", STANDING_ORDER, f"Miete {month} Musterstraße 1",
             "Miete", -125_000, own),
            (2, "Stadtwerke Musterstadt", DEBIT, f"Abschlag Strom/Gas {month}", "Nebenkosten",
             -14_200, own),
            (3, "Familienkasse", CREDIT, f"Kindergeld {month}", "n/a", 25_500, own),
            (4, "Telekom Beispiel AG", DEBIT, f"Rechnung Internet {month}", "Internet & Telefon",
             -3_999, own),
            (5, "Mobilfunk Muster GmbH", DEBIT, f"Handyrechnung {month}", "Internet & Telefon",
             -1_999, own),
            (6, "Beispiel Versicherung AG", DEBIT, f"Beitrag Hausrat/Haftpflicht {month}",
             "Versicherungen", -4_890, own),
            (10, "Streamflix", DEBIT, f"Abo {month}", "Unterhaltung", -1_399, own),
            (12, "Musikdienst Beispiel", DEBIT, f"Premium {month}", "Unterhaltung", -1_099, own),
            (15, "FitWerk Studio", DEBIT, f"Mitgliedsbeitrag {month}", "Sport", -2_990, own),
            (15, "Erika Beispiel", STANDING_ORDER, "Sparrate Tagesgeld", "Umbuchung", -30_000, own),
            (20, "Kita Sonnenschein e.V.", DEBIT, f"Betreuungsbeitrag {month}", "Kinderbetreuung",
             -18_500, own),
        ]  # fmt: skip
        for day, party, text, purpose, category, cents, bank in monthly:
            booked = start.replace(day=day)
            if in_range(booked):
                rows.append(Row(booked, party, text, purpose, category, cents, **bank))
    yearly = [
        (date(2026, 1, 15), "Beispiel Versicherung AG", "Kfz-Versicherung 2026", -61_240),
        (date(2026, 3, 1), "Rundfunkbeitrag", "Beitrag 03-05/2026", -5_508),
        (date(2026, 6, 1), "Rundfunkbeitrag", "Beitrag 06-08/2026", -5_508),
        (date(2026, 9, 1), "Rundfunkbeitrag", "Beitrag 09-11/2026", -5_508),
        (date(2026, 12, 1), "Rundfunkbeitrag", "Beitrag 12/2026-02/2027", -5_508),
        (date(2026, 4, 10), "Stadtwerke Musterstadt", "Jahresabrechnung Nachzahlung", -21_377),
        (date(2026, 7, 28), "Finanzamt Musterstadt", "Einkommensteuer 2025 Erstattung", 84_312),
        (date(2026, 11, 27), "Beispiel Arbeitgeber GmbH", "Weihnachtsgeld", 172_839),
    ]
    for day, party, purpose, cents in yearly:
        text = CREDIT if cents > 0 else DEBIT
        rows.append(Row(day, party, text, purpose, "n/a", cents, TEST_IBAN, TEST_BIC))
    return rows


# (counterparty, city, bank category, min cents, max cents, visits per week)
SHOPS = [
    ("REWE Markt GmbH", "Musterstadt", "Lebensmittel", 1_200, 9_500, 1.3),
    ("EDEKA Mueller", "Musterstadt", "Lebensmittel", 800, 6_000, 0.6),
    ("ALDI SUED", "Musterstadt", "Lebensmittel", 1_500, 7_000, 0.7),
    ("Baeckerei Korn", "Musterstadt", "Lebensmittel", 250, 1_200, 0.9),
    ("dm-drogerie markt", "Musterstadt", "Drogerie", 500, 4_500, 0.4),
    ("Café Muster", "Musterstadt", "Ausgehen", 320, 1_150, 0.8),
    ("Trattoria Bella", "Musterstadt", "Ausgehen", 2_400, 8_900, 0.2),
    ("ARAL Station", "Musterstadt", "Tanken", 4_000, 8_500, 0.35),
    ("Apotheke am Markt", "Musterstadt", "Ärzte & Krankenhaus", 450, 3_500, 0.12),
    ("OBI Baumarkt", "Nachbarstadt", "Haushalt", 900, 12_000, 0.1),
    ("Buchhandlung Seite", "Musterstadt", "Freizeit", 900, 3_500, 0.08),
    ("Kino Lichtspiel", "Musterstadt", "Freizeit", 1_100, 3_600, 0.08),
]
ONLINE = [
    ("Versandhaus Beispiel", "Online-Bestellung", "Shopping", 1_299, 14_999, 0.35),
    ("Modeladen Online GmbH", "Bestellung Kleidung", "Kleidung", 2_995, 12_990, 0.1),
    ("Bahn Beispiel", "Fahrkarte", "Reisen", 1_990, 8_990, 0.12),
]


def everyday(rng: random.Random) -> list[Row]:
    rows: list[Row] = []
    day = FIRST_DAY
    while day <= EXPORT_DAY:
        if day.weekday() < 6:  # shops are closed on Sundays
            for party, city, category, low, high, per_week in SHOPS:
                if rng.random() < per_week / 6:
                    cents = -rng.randint(low, high)
                    rows.append(
                        Row(day, party, DEBIT, card(rng, day, city, cents), category, cents)
                    )
        for party, purpose, category, low, high, per_week in ONLINE:
            if rng.random() < per_week / 7:
                cents = -rng.randint(low, high)
                order = rng.randint(100_000, 999_999)
                rows.append(
                    Row(
                        day,
                        party,
                        DEBIT,
                        f"{purpose} {order}",
                        category,
                        cents,
                        TEST_IBAN,
                        TEST_BIC,
                    )
                )
        if day.weekday() == 4 and rng.random() < 0.35:
            cents = -rng.choice([5_000, 10_000, 20_000])
            rows.append(Row(day, "n/a", "Bargeldauszahlung", f"GA Musterstadt {day:%d.%m.}",
                            "Bargeld", cents, "n/a", "n/a"))  # fmt: skip
        day += timedelta(days=1)
    return rows


def specials() -> list[Row]:
    """Rows that exercise edge cases: same-day duplicates, refunds, a shared bill."""
    day = date(2026, 8, 14)
    coffee = "VISA XXX Musterstadt 3,50 EUR 13.08."
    return [
        Row(day, "Café Muster", DEBIT, coffee, "Ausgehen", -350),
        Row(day, "Café Muster", DEBIT, coffee, "Ausgehen", -350),
        Row(date(2026, 3, 18), "Versandhaus Beispiel", CREDIT, "Erstattung Rücksendung 482913",
            "Shopping", 4_999, TEST_IBAN, TEST_BIC),
        Row(date(2026, 5, 23), "Jonas Beispiel", TRANSFER, "Anteil Urlaub Ferienwohnung",
            "n/a", 45_000, TEST_IBAN, TEST_BIC),
        Row(date(2026, 5, 2), "Ferienwohnung Seeblick", TRANSFER, "Buchung 2026-117 Restzahlung",
            "Reisen", -89_000, TEST_IBAN, TEST_BIC, keywords="Urlaub"),
        Row(date(2026, 10, 9), "Dr. med. Muster", TRANSFER, "Rechnung 2026-4411",
            "Ärzte & Krankenhaus", -8_643, TEST_IBAN, TEST_BIC),
    ]  # fmt: skip


def pending() -> list[Row]:
    """Pending rows (skipped by the importer, only counted in the preview)."""
    return [
        Row(date(2026, 12, 22), "Beispiel Versicherung AG", DEBIT,
            "Vorgemerkter Umsatz: Beitrag Januar", "n/a", -4_890, "n/a", "n/a", pending=True),
        Row(date(2026, 12, 19), "Café Muster", DEBIT,
            "Vorgemerkter Umsatz: VISA XXX Musterstadt", "n/a", -420, "n/a", "n/a", pending=True),
    ]  # fmt: skip


def line(row: Row) -> str:
    values = [
        f"{row.day:%d.%m.%Y}",
        "vorgemerkt" if row.pending else f"{row.day:%d.%m.%Y}",
        row.counterparty,
        row.iban,
        row.bic,
        row.booking_text,
        row.purpose,
        row.bank_category,
        row.keywords,
        "n/a",
        euro(row.cents),
        "EUR",
    ]
    return ";".join(values)


def build() -> str:
    rng = random.Random(20261220)
    booked = fixed_costs(rng) + everyday(rng) + specials()
    booked.sort(key=lambda row: row.day, reverse=True)
    balance = START_BALANCE_CENTS + sum(row.cents for row in booked)
    empty = ";" * (COLUMNS - 1)

    def padded(*cells: str) -> str:
        return ";".join(cells) + ";" * (COLUMNS - len(cells))

    lines = [
        padded("Allgemeine Informationen"),
        padded("Konto", "Inhaber", "Exportdatum"),
        padded(ACCOUNT, HOLDER, f"{EXPORT_DAY:%d.%m.%Y}, 18:04:12"),
        empty,
        padded("Kontostand"),
        padded(
            "Saldo",
            "Währung für Saldo",
            "Datum",
            "max. Verfügungsrahmen",
            "Währung für max. Verfügungsrahmen",
        ),
        padded(euro(balance), "EUR", f"{EXPORT_DAY:%d.%m.%Y}", euro(balance), "EUR"),
        padded("Kontoumsätze"),
        "Buchung ;Valuta;Sender / Empfänger;IBAN;BIC;Buchungstext;Verwendungszweck;"
        "Kategorie;Stichwörter;Umsatz geteilt;Betrag;Währung",
    ]
    lines += [line(row) for row in pending() + booked]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(build(), encoding="utf-8-sig", newline="")
    print(OUTPUT)
