from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Load env vars from webapp/data/.env regardless of where alembic is invoked from.
# Variables already set in the shell take precedence over the file.
load_dotenv(Path(__file__).resolve().parent.parent / "data" / ".env", override=False)

# When tunneling, override host/port/db to point at the local tunnel, e.g.
# MYSQL_PORT=3307 MYSQL_DB=autokmdb_test alembic current
user = os.environ["MYSQL_USER"]
password = quote_plus(os.environ["MYSQL_PASS"])
host = os.environ["MYSQL_HOST"]
port = os.environ["MYSQL_PORT"]
db = os.environ["MYSQL_DB"]

config.set_main_option(
    "sqlalchemy.url",
    f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{db}",
)


# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
target_metadata = None

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def include_name(name, type_, parent_names):
    if type_ == "table":
        return name.startswith("autokmdb_")
    return True


def allow_zero_dates(connection) -> None:
    """Drop the zero-date sql_modes for the migration session.

    The timestamps of the autokmdb_* tables default to '0000-00-00 00:00:00'.
    MySQL 8's default sql_mode (strict + NO_ZERO_DATE) rejects such a default
    in CREATE TABLE and in every ALTER TABLE of these tables, CREATE INDEX and
    DROP INDEX included. MySQL 5.5 does not set these modes by default.
    """
    mode = connection.exec_driver_sql("SELECT @@SESSION.sql_mode").scalar()
    keep = [m for m in mode.split(",") if m and m not in ("NO_ZERO_DATE", "NO_ZERO_IN_DATE")]
    connection.exec_driver_sql("SET SESSION sql_mode = %s", (",".join(keep),))
    # End the transaction the statements above began, so that alembic's
    # begin_transaction() below opens and commits its own.
    connection.commit()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_name=include_name,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        allow_zero_dates(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_name=include_name,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
