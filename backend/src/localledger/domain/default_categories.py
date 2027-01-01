"""Suggested starter categories created on first start (concept 6.3)."""

from dataclasses import dataclass, field

from localledger.domain.enums import CategoryKind


@dataclass(frozen=True)
class CategoryTemplate:
    name: str
    kind: CategoryKind
    color: str
    children: tuple[str, ...] = field(default=())


DEFAULT_CATEGORIES: tuple[CategoryTemplate, ...] = (
    CategoryTemplate(
        "Wohnen",
        CategoryKind.EXPENSE,
        "#4e79a7",
        ("Miete", "Nebenkosten", "Renovierung & Instandhaltung"),
    ),
    CategoryTemplate(
        "Lebenshaltung",
        CategoryKind.EXPENSE,
        "#f28e2b",
        ("Lebensmittel", "Drogerie", "Kleidung"),
    ),
    CategoryTemplate("Mobilität", CategoryKind.EXPENSE, "#e15759", ("Treibstoff", "ÖPNV", "Auto")),
    CategoryTemplate(
        "Freizeit",
        CategoryKind.EXPENSE,
        "#76b7b2",
        ("Kommunikation & Unterhaltung", "Abos & Streaming", "Ausgehen", "Urlaub"),
    ),
    CategoryTemplate(
        "Gesundheit", CategoryKind.EXPENSE, "#59a14f", ("Ärzte & Krankenhaus", "Apotheke")
    ),
    CategoryTemplate("Versicherungen & Verträge", CategoryKind.EXPENSE, "#edc948"),
    CategoryTemplate(
        "Einnahmen",
        CategoryKind.INCOME,
        "#b07aa1",
        ("Gehalt", "Erstattungen", "Sonstige Einnahmen"),
    ),
    CategoryTemplate("Umbuchungen", CategoryKind.TRANSFER, "#9c9c9c"),
)
