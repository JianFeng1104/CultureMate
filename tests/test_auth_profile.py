from sqlalchemy import select

from culturemate.extensions import db
from culturemate.main import _normalize_interests
from culturemate.models import Language, User, UserLanguage

from .conftest import post_with_csrf, set_profile


def _interest_string(lengths):
    return ",".join(f"{index}" + "x" * (length - 1) for index, length in enumerate(lengths))


def test_session_cookie_name_is_project_specific(app, client):
    assert app.config["SESSION_COOKIE_NAME"] == "culturemate_session"
    response = client.get("/auth/login")
    cookies = response.headers.getlist("Set-Cookie")
    assert any(cookie.startswith("culturemate_session=") for cookie in cookies)
    assert not any(cookie.startswith("tripmate_session=") for cookie in cookies)


def test_registration_hashes_password_and_redirects_to_profile(app, client, auth):
    response = auth.register()
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    with app.app_context():
        user = db.session.scalar(select(User).where(User.username == "alice"))
        assert user.password_hash != "Pass1234"
        assert user.check_password("Pass1234")
    assert client.get("/profile").status_code == 200


def test_duplicate_and_invalid_registration(app, auth):
    auth.register()
    auth.logout()
    response = auth.register(email="other@example.com")
    assert "用户名或邮箱已被使用" in response.get_data(as_text=True)
    response = auth.register(username="x", email="bad", display_name="A", password="short")
    assert "用户名长度应为" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(db.func.count(User.id))) == 1


def test_csrf_and_login_protection(client):
    assert client.get("/partners").status_code == 302
    response = client.post(
        "/auth/register",
        data={
            "username": "alice",
            "email": "alice@example.com",
            "display_name": "Alice",
            "password": "Pass1234",
        },
    )
    assert response.status_code == 400
    assert "表单已过期" in response.get_data(as_text=True)


def test_login_by_email_and_external_next_is_blocked(client, auth):
    auth.register()
    auth.logout()
    response = post_with_csrf(
        client,
        "/auth/login?next=https://evil.example",
        {"identity": "alice@example.com", "password": "Pass1234"},
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/partners/discover")


def test_profile_requires_native_and_learning(app, client, auth):
    auth.register()
    with app.app_context():
        zh_id = db.session.scalar(select(Language.id).where(Language.code == "zh"))
    response = post_with_csrf(
        client,
        "/profile",
        {
            "display_name": "Alice",
            "bio": "简介",
            "interests": "电影",
            "native_languages": [str(zh_id)],
        },
    )
    assert "至少选择一种母语和一种" in response.get_data(as_text=True)


def test_same_language_cannot_be_native_and_learning(app, client, auth):
    auth.register()
    response = set_profile(app, client, native=("zh",), learning=("zh",))
    assert response.status_code == 200
    assert "不能同时标记" in response.get_data(as_text=True)


def test_profile_save_normalizes_interests(app, client, auth):
    auth.register()
    response = set_profile(
        app,
        client,
        native=("zh",),
        learning=("en", "ja"),
        display_name="小雨",
        interests="电影，旅行,电影",
    )
    assert response.status_code == 302
    with app.app_context():
        user = db.session.scalar(select(User).where(User.username == "alice"))
        assert user.display_name == "小雨"
        assert user.interests == "电影,旅行"
        assert db.session.scalar(select(db.func.count(UserLanguage.id))) == 3


def test_interests_total_length_below_300_is_saved(app, client, auth):
    auth.register()
    interests = _interest_string([30] * 9 + [20])
    assert len(interests) == 299
    response = set_profile(app, client, interests=interests)
    assert response.status_code == 302
    with app.app_context():
        assert db.session.scalar(select(User.interests)) == interests


def test_interests_total_length_of_300_is_saved(app, client, auth):
    auth.register()
    interests = _interest_string([30] * 9 + [21])
    assert len(interests) == 300
    response = set_profile(app, client, interests=interests)
    assert response.status_code == 302
    with app.app_context():
        assert db.session.scalar(select(User.interests)) == interests


def test_normalize_interests_rejects_total_length_over_300():
    interests = _interest_string([30] * 9 + [22])
    assert len(interests) == 301
    normalized, error = _normalize_interests(interests)
    assert normalized == ""
    assert error == "兴趣标签总长度不能超过 300 个字符。"


def test_profile_rejects_ten_legal_tags_over_total_limit(app, client, auth):
    auth.register()
    interests = _interest_string([30] * 10)
    assert len(interests) == 309
    response = set_profile(app, client, interests=interests)
    assert response.status_code == 200
    assert "兴趣标签总长度不能超过 300 个字符" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(User.interests)) == ""


def test_incomplete_profile_redirects_discovery(client, auth):
    auth.register()
    response = client.get("/partners/discover")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
