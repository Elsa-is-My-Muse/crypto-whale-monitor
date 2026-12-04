import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import get_settings
from app.db import make_engine, make_sessions
from app.services import seed_rules


def main():
    parser = argparse.ArgumentParser(description="Crypto Whale Monitor administration")
    parser.add_argument("action", choices=["init-db", "seed"])
    args = parser.parse_args()
    settings = get_settings()
    if args.action == "init-db":
        backend = Path(__file__).resolve().parents[1]
        config = Config(str(backend / "alembic.ini"))
        config.set_main_option("script_location", str(backend / "migrations"))
        command.upgrade(config, "head")
    engine = make_engine(settings.database_url)
    try:
        seed_rules(make_sessions(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
