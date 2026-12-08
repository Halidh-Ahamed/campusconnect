from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.db import Base, engine
from app.migrate import upgrade_to_head
from conftest import fresh_db


def test_migrations_build_schema_matching_models():
    fresh_db()
    upgrade_to_head()
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert diff == [], f"Models and migrations differ (run alembic revision --autogenerate): {diff}"
    fresh_db()
