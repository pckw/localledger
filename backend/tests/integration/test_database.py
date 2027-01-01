from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from localledger.config import load_settings
from localledger.db.init import init_database
from localledger.db.migrate import alembic_config, migration_connection
from localledger.db.models import Account, Base, Category, ImportBatch, Rule, Transaction
from localledger.db.seed import seed_default_categories
from localledger.db.session import create_db_engine, sqlite_url
from localledger.domain.default_categories import DEFAULT_CATEGORIES
from localledger.domain.enums import CategoryKind, CategorySource

EXPECTED_CATEGORY_COUNT = sum(1 + len(t.children) for t in DEFAULT_CATEGORIES)

EXPECTED_TABLES = {
    "deleted_transaction",
    "account",
    "import_batch",
    "transaction",
    "category",
    "rule",
    "rule_condition",
    "alembic_version",
}


def _account_with_batch(session: Session) -> tuple[Account, ImportBatch]:
    account = Account(
        account_number="999999999",
        name="Girokonto",
        holder="Tom Test",
        import_format="bank_umsatzuebersicht_v1",
    )
    batch = ImportBatch(
        account=account,
        file_name="Umsatzübersicht_test.csv",
        file_sha256="0" * 64,
        imported_at=datetime.now(UTC).replace(tzinfo=None),
    )
    session.add_all([account, batch])
    session.flush()
    return account, batch


def _transaction(account: Account, batch: ImportBatch, occurrence: int = 1) -> Transaction:
    return Transaction(
        account=account,
        import_batch=batch,
        booking_date=date(2026, 12, 17),
        value_date=date(2026, 12, 17),
        counterparty="REWE Markt GmbH",
        booking_text="Lastschrift (Einzugsermächtigung)",
        purpose="VISA XXX Hamburg",
        purpose_normalized="visa xxx hamburg",
        amount_cents=-3617,
        fingerprint="a" * 64,
        occurrence=occurrence,
        raw={"Betrag": "-36,17"},
    )


def test_migration_creates_all_tables(engine: Engine) -> None:
    assert set(inspect(engine).get_table_names()) == EXPECTED_TABLES


def test_migrations_match_models(engine: Engine) -> None:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        diff = compare_metadata(context, Base.metadata)
    assert diff == []


def test_downgrade_and_upgrade_roundtrip(engine: Engine) -> None:
    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        assert set(inspect(connection).get_table_names()) == {"alembic_version"}
        command.upgrade(config, "head")
        assert set(inspect(connection).get_table_names()) == EXPECTED_TABLES


def test_running_cost_migration_keeps_categories_and_their_transactions(session: Session) -> None:
    rent = session.scalars(select(Category).where(Category.name == "Miete")).one()
    account, batch = _account_with_batch(session)
    transaction = _transaction(account, batch)
    transaction.category_id = rent.id
    session.add(transaction)
    session.commit()
    rent_id, engine = rent.id, session.get_bind()
    assert isinstance(engine, Engine)
    session.close()

    config = alembic_config()
    with migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "9a3f7c5d2e18")
        command.upgrade(config, "head")

    assert session.scalars(select(Transaction.category_id)).one() == rent_id
    assert session.scalars(select(Category.running_cost).distinct()).all() == [False]


def test_split_migration_keeps_transactions_and_drops_parts_on_downgrade(
    session: Session,
) -> None:
    account, batch = _account_with_batch(session)
    original = _transaction(account, batch)
    part = _transaction(account, batch)
    part.fingerprint = "split:1"
    original.split_parts = [part]
    session.add(original)
    session.flush()
    category = session.scalars(select(Category).where(Category.name == "Miete")).one()
    session.add_all(
        [
            Rule(name="a", category=category, created_from_transaction_id=original.id),
            Rule(name="b", category=category, created_from_transaction_id=part.id),
        ]
    )
    session.commit()
    original_id, engine = original.id, session.get_bind()
    assert isinstance(engine, Engine)
    session.close()

    config = alembic_config()
    with migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "3b96f1c8de54")
        command.upgrade(config, "head")

    stored = session.scalars(select(Transaction)).one()
    assert (stored.id, stored.amount_cents, stored.split_parent_id) == (original_id, -3617, None)
    assert stored.raw == {"Betrag": "-36,17"}
    origins = session.scalars(select(Rule.created_from_transaction_id).order_by(Rule.name)).all()
    assert origins == [original_id, None]


def test_yearly_value_is_added_to_existing_manual_values(session: Session) -> None:
    rent = session.scalars(select(Category).where(Category.name == "Miete")).one()
    rent.running_cost_manual_cents = -5000
    session.commit()
    engine = session.get_bind()
    assert isinstance(engine, Engine)
    session.close()

    config = alembic_config()
    with migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "e7a20d95b3c1")
        command.upgrade(config, "head")

    years = session.scalars(select(Category.running_cost_manual_year_cents).distinct()).all()
    assert set(years) == {None, -60000}


def test_default_categories_are_seeded(session: Session) -> None:
    main_categories = session.scalars(
        select(Category).where(Category.parent_id.is_(None)).order_by(Category.sort_order)
    ).all()

    assert [c.name for c in main_categories][:2] == ["Wohnen", "Lebenshaltung"]
    by_name = {c.name: c for c in main_categories}
    assert [c.name for c in by_name["Gesundheit"].children] == ["Ärzte & Krankenhaus", "Apotheke"]
    assert by_name["Umbuchungen"].kind is CategoryKind.TRANSFER
    assert all(child.kind is CategoryKind.INCOME for child in by_name["Einnahmen"].children)
    # Two levels only.
    assert all(not child.children for c in main_categories for child in c.children)


def test_seeding_twice_does_not_duplicate(session: Session) -> None:
    before = session.scalar(select(func.count()).select_from(Category))

    assert seed_default_categories(session) == 0
    assert session.scalar(select(func.count()).select_from(Category)) == before


def test_seeding_skips_when_user_has_categories(session: Session) -> None:
    session.query(Category).filter(Category.parent_id.is_not(None)).delete()
    session.query(Category).delete()
    session.add(Category(name="Eigene", kind=CategoryKind.EXPENSE))
    session.flush()

    assert seed_default_categories(session) == 0
    assert session.scalars(select(Category.name)).all() == ["Eigene"]


def test_transaction_roundtrip_keeps_cents_and_dates(session: Session) -> None:
    account, batch = _account_with_batch(session)
    session.add(_transaction(account, batch))
    session.commit()
    session.expunge_all()

    stored = session.scalars(select(Transaction)).one()
    assert stored.amount_cents == -3617
    assert isinstance(stored.amount_cents, int)
    assert stored.booking_date == date(2026, 12, 17)
    assert stored.category_source is CategorySource.NONE
    assert stored.category_id is None
    assert stored.raw == {"Betrag": "-36,17"}


def test_fingerprint_occurrence_is_unique_per_account(session: Session) -> None:
    account, batch = _account_with_batch(session)
    session.add_all([_transaction(account, batch, 1), _transaction(account, batch, 2)])
    session.flush()

    session.add(_transaction(account, batch, 2))
    with pytest.raises(IntegrityError):
        session.flush()


def test_foreign_keys_are_enforced(session: Session) -> None:
    session.add(
        Category(name="Waise", kind=CategoryKind.EXPENSE, parent_id=12345),
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_invalid_enum_value_is_rejected_by_database(session: Session) -> None:
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                "INSERT INTO category (name, kind, sort_order, archived, running_cost)"
                " VALUES ('x', 'foo', 0, 0, 0)"
            )
        )


def test_init_database_creates_file_and_is_idempotent(isolated_data_dir: Path) -> None:
    settings = load_settings()
    assert not settings.database_path.exists()

    init_database(settings).dispose()
    init_database(settings).dispose()

    assert settings.database_path.is_file()
    engine = create_db_engine(sqlite_url(settings.database_path))
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Category)) == EXPECTED_CATEGORY_COUNT
    engine.dispose()
