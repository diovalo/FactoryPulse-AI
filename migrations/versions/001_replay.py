"""FD001 replay and versioned model outputs."""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE observations (
        engine integer NOT NULL CHECK(engine>0),
        cycle integer NOT NULL CHECK(cycle>0),
        readings jsonb NOT NULL,
        PRIMARY KEY(engine,cycle))""")
    op.execute("""CREATE TABLE candidates (
        version integer PRIMARY KEY, model text NOT NULL, run_id text NOT NULL UNIQUE,
        dataset_hash text NOT NULL, metrics jsonb NOT NULL, importance jsonb)""")
    op.execute("""CREATE TABLE estimates (
        version integer REFERENCES candidates(version),
        engine integer, cycle integer CHECK(cycle>=30), prediction double precision NOT NULL,
        explanation jsonb, PRIMARY KEY(version,engine,cycle),
        FOREIGN KEY(engine,cycle) REFERENCES observations(engine,cycle))""")
    op.execute("""CREATE TABLE drift_reports (
        run_id text PRIMARY KEY, version integer REFERENCES candidates(version),
        scenario text NOT NULL, report jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""")


def downgrade():
    for table in ["drift_reports", "estimates", "candidates", "observations"]:
        op.drop_table(table)
