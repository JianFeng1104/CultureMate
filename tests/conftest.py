import pytest
from sqlalchemy import select

from culturemate import create_app
from culturemate.extensions import db
from culturemate.models import Language, ensure_languages


@pytest.fixture(autouse=True)
def block_real_deepseek_http(monkeypatch):
    """Fail immediately if an automated test reaches the real provider transport."""

    def blocked_urlopen(*_args, **_kwargs):
        pytest.fail("Automated tests must not call the real DeepSeek API.")

    monkeypatch.setattr("culturemate.agent.client.urlopen", blocked_urlopen)


@pytest.fixture()
def app():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "DEEPSEEK_API_KEY": "",
        }
    )
    with app.app_context():
        db.create_all()
        ensure_languages()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def runner(app):
    return app.test_cli_runner()


@pytest.fixture()
def auth(client):
    return AuthActions(client)


def post_with_csrf(client, path, data=None, **kwargs):
    payload = dict(data or {})
    with client.session_transaction() as session:
        session.setdefault("_csrf_token", "test-csrf-token")
        payload["_csrf_token"] = session["_csrf_token"]
    return client.post(path, data=payload, **kwargs)


class AuthActions:
    def __init__(self, client):
        self.client = client

    def register(
        self,
        username="alice",
        email="alice@example.com",
        display_name="Alice",
        password="Pass1234",
    ):
        return post_with_csrf(
            self.client,
            "/auth/register",
            {
                "username": username,
                "email": email,
                "display_name": display_name,
                "password": password,
            },
        )

    def login(self, identity="alice", password="Pass1234"):
        return post_with_csrf(
            self.client, "/auth/login", {"identity": identity, "password": password}
        )

    def logout(self):
        return post_with_csrf(self.client, "/auth/logout")


def set_profile(app, client, native=("zh",), learning=("en",), **overrides):
    with app.app_context():
        language_ids = {
            language.code: language.id for language in db.session.scalars(select(Language)).all()
        }
    data = {
        "display_name": overrides.get("display_name", "Alice"),
        "bio": overrides.get("bio", "喜欢电影和旅行。"),
        "interests": overrides.get("interests", "电影,旅行"),
        "native_languages": [str(language_ids[code]) for code in native],
        "learning_languages": [str(language_ids[code]) for code in learning],
    }
    levels = overrides.get("learning_levels", {})
    for code in learning:
        data[f"learning_level_{language_ids[code]}"] = levels.get(code, "BEGINNER")
    return post_with_csrf(client, "/profile", data)
