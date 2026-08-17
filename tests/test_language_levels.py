import pytest
from sqlalchemy import select

from culturemate.extensions import db
from culturemate.models import Language, User, UserLanguage

from .conftest import post_with_csrf, set_profile


def _language_ids(app):
    with app.app_context():
        return {
            language.code: language.id for language in db.session.scalars(select(Language)).all()
        }


def test_learning_language_requires_valid_level(app, client, auth):
    auth.register()
    language_ids = _language_ids(app)
    response = post_with_csrf(
        client,
        "/profile",
        {
            "display_name": "Alice",
            "bio": "简介",
            "interests": "电影",
            "native_languages": [str(language_ids["zh"])],
            "learning_languages": [str(language_ids["en"])],
        },
    )
    assert response.status_code == 200
    assert "请为每一种学习语言选择有效的熟练程度" in response.get_data(as_text=True)


def test_native_level_is_null_and_beginner_persists(app, client, auth):
    auth.register()
    set_profile(app, client, native=("zh",), learning=("en",))

    with app.app_context():
        entries = db.session.scalars(select(UserLanguage).order_by(UserLanguage.type)).all()
        native = next(item for item in entries if item.type == "NATIVE")
        learning = next(item for item in entries if item.type == "LEARNING")
        assert native.level is None
        assert learning.level == "BEGINNER"


@pytest.mark.parametrize("level", ["INTERMEDIATE", "ADVANCED"])
def test_valid_learning_level_persists(app, client, auth, level):
    auth.register()
    response = set_profile(
        app,
        client,
        native=("zh",),
        learning=("en",),
        learning_levels={"en": level},
    )
    assert response.status_code == 302
    with app.app_context():
        assert db.session.scalar(
            select(UserLanguage.level).where(UserLanguage.type == "LEARNING")
        ) == level


def test_invalid_learning_level_is_rejected(app, client, auth):
    auth.register()
    response = set_profile(
        app,
        client,
        native=("zh",),
        learning=("en",),
        learning_levels={"en": "EXPERT"},
    )
    assert response.status_code == 200
    assert "请为每一种学习语言选择有效的熟练程度" in response.get_data(as_text=True)


def test_profile_update_maintains_level_language_mapping(app, client, auth):
    auth.register()
    set_profile(
        app,
        client,
        native=("zh",),
        learning=("en", "ja"),
        learning_levels={"en": "INTERMEDIATE", "ja": "ADVANCED"},
    )
    set_profile(
        app,
        client,
        native=("zh",),
        learning=("en", "ja"),
        learning_levels={"en": "ADVANCED", "ja": "BEGINNER"},
    )

    with app.app_context():
        mapping = {
            entry.language.code: entry.level
            for entry in db.session.scalars(
                select(UserLanguage).where(UserLanguage.type == "LEARNING")
            ).all()
        }
        assert mapping == {"en": "ADVANCED", "ja": "BEGINNER"}


def test_public_profile_displays_learning_level(app, client, auth):
    auth.register()
    set_profile(
        app,
        client,
        native=("zh",),
        learning=("en",),
        learning_levels={"en": "INTERMEDIATE"},
    )
    with app.app_context():
        user_id = db.session.scalar(select(User.id))

    page = client.get(f"/users/{user_id}").get_data(as_text=True)
    assert "英语" in page
    assert "中级" in page
