from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from culturemate import create_app
from culturemate.extensions import db


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"
HEAD_REVISION = "cm_20260815_lifecycle"


def test_migration_repository_has_expected_head():
    config = Config(str(MIGRATIONS_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    scripts = ScriptDirectory.from_config(config)

    assert scripts.get_heads() == [HEAD_REVISION]
    assert scripts.get_revision(HEAD_REVISION).down_revision == "cm_20260815_baseline"


def test_empty_database_upgrade_creates_current_schema(tmp_path):
    database_path = tmp_path / "empty-culturemate.db"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        }
    )

    with app.app_context():
        assert inspect(db.engine).get_table_names() == []

    result = app.test_cli_runner().invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, result.output

    with app.app_context():
        inspector = inspect(db.engine)
        assert {
            "user",
            "language",
            "user_language",
            "partner_request",
            "alembic_version",
        } <= set(inspector.get_table_names())
        language_uniques = {
            item["name"]: tuple(item["column_names"])
            for item in inspector.get_unique_constraints("user_language")
        }
        partner_uniques = {
            item["name"]: tuple(item["column_names"])
            for item in inspector.get_unique_constraints("partner_request")
        }
        language_foreign_keys = {
            (tuple(item["constrained_columns"]), item["referred_table"])
            for item in inspector.get_foreign_keys("user_language")
        }
        partner_foreign_keys = {
            (tuple(item["constrained_columns"]), item["referred_table"])
            for item in inspector.get_foreign_keys("partner_request")
        }
        partner_checks = {
            item["name"]: item["sqltext"]
            for item in inspector.get_check_constraints("partner_request")
        }

        assert language_uniques["uq_user_language_type"] == (
            "user_id",
            "language_id",
            "type",
        )
        assert partner_uniques["uq_partner_pair"] == ("pair_low_id", "pair_high_id")
        assert "CANCELLED" in partner_checks["ck_partner_request_status"]
        assert "REMOVED" in partner_checks["ck_partner_request_status"]
        assert language_foreign_keys == {
            (("user_id",), "user"),
            (("language_id",), "language"),
        }
        assert partner_foreign_keys == {
            (("sender_id",), "user"),
            (("receiver_id",), "user"),
            (("pair_low_id",), "user"),
            (("pair_high_id",), "user"),
        }
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
        assert db.session.scalar(text("SELECT COUNT(*) FROM language")) == 0
        assert db.session.scalar(text("SELECT version_num FROM alembic_version")) == (
            HEAD_REVISION
        )


def test_relationship_migration_preserves_existing_status_data(tmp_path):
    database_path = tmp_path / "culturemate-before-lifecycle.db"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        }
    )
    runner = app.test_cli_runner()
    previous = runner.invoke(args=["db", "upgrade", "cm_20260815_baseline"])
    assert previous.exit_code == 0, previous.output

    with app.app_context():
        db.session.execute(
            text(
                """
                INSERT INTO user
                    (id, username, email, password_hash, display_name, bio, interests, created_at)
                VALUES
                    (1, 'one', 'one@example.com', 'hash', 'One', '', '', '2026-01-01'),
                    (2, 'two', 'two@example.com', 'hash', 'Two', '', '', '2026-01-01'),
                    (3, 'three', 'three@example.com', 'hash', 'Three', '', '', '2026-01-01'),
                    (4, 'four', 'four@example.com', 'hash', 'Four', '', '', '2026-01-01'),
                    (5, 'five', 'five@example.com', 'hash', 'Five', '', '', '2026-01-01'),
                    (6, 'six', 'six@example.com', 'hash', 'Six', '', '', '2026-01-01')
                """
            )
        )
        db.session.execute(
            text(
                """
                INSERT INTO language (id, code, name_zh, name_en)
                VALUES (1, 'en', '英语', 'English')
                """
            )
        )
        db.session.execute(
            text(
                """
                INSERT INTO user_language (id, user_id, language_id, type, level)
                VALUES (1, 1, 1, 'LEARNING', NULL)
                """
            )
        )
        db.session.execute(
            text(
                """
                INSERT INTO partner_request
                    (id, sender_id, receiver_id, pair_low_id, pair_high_id, message,
                     status, created_at, handled_at)
                VALUES
                    (1, 1, 2, 1, 2, '', 'PENDING', '2026-01-01', NULL),
                    (2, 3, 4, 3, 4, '', 'ACCEPTED', '2026-01-01', '2026-01-02'),
                    (3, 5, 6, 5, 6, '', 'REJECTED', '2026-01-01', '2026-01-02')
                """
            )
        )
        db.session.commit()

    upgraded = runner.invoke(args=["db", "upgrade"])
    assert upgraded.exit_code == 0, upgraded.output
    with app.app_context():
        assert db.session.execute(
            text("SELECT id, status FROM partner_request ORDER BY id")
        ).all() == [(1, "PENDING"), (2, "ACCEPTED"), (3, "REJECTED")]
        assert db.session.scalar(
            text("SELECT level FROM user_language WHERE id = 1")
        ) == "BEGINNER"
        assert db.session.scalar(text("SELECT version_num FROM alembic_version")) == (
            HEAD_REVISION
        )
