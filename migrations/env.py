from alembic import context
from sqlalchemy import create_engine

from factorypulse.config import Settings

engine = create_engine(Settings().database_url)
with engine.connect() as conn:
    context.configure(connection=conn)
    with context.begin_transaction():
        context.run_migrations()
