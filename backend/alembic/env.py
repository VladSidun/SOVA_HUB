from logging.config import fileConfig

from alembic import context
from app.db.session import Base, engine
from app.models import finance, foundation, learning, schedule  # noqa: F401

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)


if context.is_offline_mode():
    context.configure(
        url=engine.url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:

    def migrate(connection):
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()

    existing = config.attributes.get("connection")
    if existing is not None:
        migrate(existing)
    else:
        with engine.connect() as connection:
            migrate(connection)
