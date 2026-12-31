from pathlib import Path

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.config import normalize_database_url
from app.database import build_engine
from app.models import ChecklistItem, ReviewStat, VagueTerm
from app.seed import SEED_CHECKLIST_ITEMS, SEED_VAGUE_TERMS, init_db


def test_normalize_postgresql_url() -> None:
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"


def test_engine_enables_pool_pre_ping(tmp_path: Path) -> None:
    db_file = tmp_path / "test_ping.db"
    eng = build_engine(f"sqlite:///{db_file}")
    assert eng.pool._pre_ping is True
    eng.dispose()


def test_init_db_is_idempotent(tmp_path: Path) -> None:
    db_file = tmp_path / "test_seed.db"
    eng = build_engine(f"sqlite:///{db_file}")

    init_db(eng)
    init_db(eng)  # Running twice must not duplicate or error.

    with Session(bind=eng) as db:
        terms = db.scalars(select(VagueTerm)).all()
        checklist = db.scalars(select(ChecklistItem)).all()

        assert len(terms) == len(SEED_VAGUE_TERMS)
        assert len(checklist) == len(SEED_CHECKLIST_ITEMS)
        assert {t.term for t in terms} == {r["term"] for r in SEED_VAGUE_TERMS}
        assert {c.key for c in checklist} == {r["key"] for r in SEED_CHECKLIST_ITEMS}

    eng.dispose()


def test_schema_stores_no_request_text_or_ips(tmp_path: Path) -> None:
    db_file = tmp_path / "test_privacy.db"
    eng = build_engine(f"sqlite:///{db_file}")
    init_db(eng)

    inspector = inspect(eng)
    table_names = set(inspector.get_table_names())
    assert table_names == {"vague_terms", "checklist_items", "review_stats", "users", "projects"}

    review_stat_cols = {c["name"] for c in inspector.get_columns("review_stats")}
    assert review_stat_cols == {
        "id",
        "created_at",
        "confirmed_count",
        "unclear_count",
        "missing_count",
        "mode",
    }

    with Session(bind=eng) as db:
        stat = ReviewStat(
            confirmed_count=2,
            unclear_count=3,
            missing_count=5,
            mode="rules",
        )
        db.add(stat)
        db.commit()
        assert stat.id is not None

    eng.dispose()
