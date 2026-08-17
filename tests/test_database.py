import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from culturemate.extensions import db
from culturemate.models import Language, UserLanguage


def test_sqlite_foreign_keys_are_enabled(app):
    with app.app_context():
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1


def test_invalid_foreign_key_is_rejected(app):
    with app.app_context():
        language_id = db.session.scalar(select(Language.id).limit(1))
        db.session.add(
            UserLanguage(
                user_id=999_999,
                language_id=language_id,
                type="NATIVE",
            )
        )
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        assert db.session.scalar(select(db.func.count(UserLanguage.id))) == 0
