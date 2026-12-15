from logging.config import fileConfig

from alembic import context
from geoalchemy2 import alembic_helpers
from sqlalchemy import engine_from_config, pool

from app.config import settings
from app.db import Base

# Import models so every table is registered on Base.metadata.
import app.models  # noqa: F401, E402  (import after Base for side effects)

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url_sync)

if config.config_file_name is not None:
    # Keep app loggers that were created before migrations ran (e.g. under pytest).
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    """Only manage objects we define; ignore PostGIS/tiger/topology system tables.

    The PostGIS image preinstalls many extension-owned tables (edges, faces, addr,
    spatial_ref_sys, ...). Without this filter, autogenerate emits DROP for all of
    them. We skip any reflected object whose table isn't in our own metadata, then
    defer to GeoAlchemy2's helper for spatial-column handling.
    """
    if reflected:
        table_name = name if type_ == "table" else getattr(getattr(obj, "table", None), "name", None)
        if table_name is not None and table_name not in target_metadata.tables:
            return False
    return alembic_helpers.include_object(obj, name, type_, reflected, compare_to)


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url_sync,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        render_item=alembic_helpers.render_item,
        process_revision_directives=alembic_helpers.writer,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            render_item=alembic_helpers.render_item,
            process_revision_directives=alembic_helpers.writer,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
