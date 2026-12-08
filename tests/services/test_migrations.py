from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command


def test_alembic_upgrade_head_on_empty_db(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    from app.config import get_settings

    get_settings.cache_clear()
    try:
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(cfg, "head")

        engine = create_engine(db_url)
        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "inbody_records",
            "characters",
            "boss_instances",
            "activity_logs",
            "quest_completions",
            "streaks",
            "user_titles",
            "weekly_judgements",
            "events",
        }.issubset(tables)
    finally:
        get_settings.cache_clear()
