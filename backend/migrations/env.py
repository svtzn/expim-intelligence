from alembic import context
from app.database import engine, Base
from app import models  # noqa: F401

with engine.begin() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
