import os
import sys
from alembic import context
from sqlalchemy import engine_from_config, pool

sys.path.insert(0, os.getcwd())
from src.db import Base, get_db_url  # noqa: E402

config = context.config
url = get_db_url()
config.set_main_option("sqlalchemy.url", url)
if url.startswith("sqlite:///") and not url.endswith(":memory:"):
    os.makedirs(os.path.dirname(url.replace("sqlite:///", "", 1)) or ".", exist_ok=True)

eng = engine_from_config(config.get_section(config.config_ini_section),
                         prefix="sqlalchemy.", poolclass=pool.NullPool)
with eng.connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
