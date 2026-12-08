"""Alembic-miljø: henter database-URL fra appens konfiguration (miljøvariabler)."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

import app.identity.orm  # noqa: F401  – registrerer tabeller i metadata
import app.project_financials.infrastructure.orm  # noqa: F401
import app.risk_actions.infrastructure.orm  # noqa: F401
import app.risk_assessment.infrastructure.orm  # noqa: F401
from app.config import get_settings
from app.db import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=get_settings().database_url, target_metadata=target_metadata,
                      literal_binds=True, include_schemas=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, include_schemas=True,
                          version_table_schema="public")
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
