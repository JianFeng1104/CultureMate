from sqlalchemy import select

from culturemate.extensions import db
from culturemate.models import Language, User, UserLanguage

from .conftest import set_profile


def _prepare_current_user(app, auth, client):
    auth.register()
    set_profile(app, client, native=("zh",), learning=("en",))


def _add_candidates(
    app,
    count,
    *,
    prefix="Candidate",
    native="en",
    learning="zh",
):
    with app.app_context():
        language_ids = {
            language.code: language.id
            for language in db.session.scalars(select(Language)).all()
        }
        for index in range(count):
            username = f"{prefix.lower()}{index:02d}"
            candidate = User(
                username=username,
                email=f"{username}@example.com",
                password_hash="unused-test-hash",
                display_name=f"{prefix} {index:02d}",
                bio="分页测试用户",
                interests="语言交换",
            )
            db.session.add(candidate)
            db.session.flush()
            db.session.add_all(
                [
                    UserLanguage(
                        user_id=candidate.id,
                        language_id=language_ids[native],
                        type="NATIVE",
                    ),
                    UserLanguage(
                        user_id=candidate.id,
                        language_id=language_ids[learning],
                        type="LEARNING",
                        level="BEGINNER",
                    ),
                ]
            )
        db.session.commit()


def test_discover_paginates_twelve_cards_per_page(app, client, auth):
    _prepare_current_user(app, auth, client)
    _add_candidates(app, 13)

    first_page = client.get("/partners/discover").get_data(as_text=True)
    second_page = client.get("/partners/discover?page=2").get_data(as_text=True)

    assert "Candidate 00" in first_page
    assert "Candidate 11" in first_page
    assert "Candidate 12" not in first_page
    assert "第 1 / 2 页" in first_page
    assert "Candidate 12" in second_page
    assert "Candidate 00" not in second_page
    assert "第 2 / 2 页" in second_page


def test_discover_pagination_preserves_language_filters(app, client, auth):
    _prepare_current_user(app, auth, client)
    _add_candidates(app, 13)

    page = client.get(
        "/partners/discover?native=en&learning=zh"
    ).get_data(as_text=True)

    assert "native=en" in page
    assert "learning=zh" in page
    assert "page=2" in page
    assert 'value="en" selected' in page
    assert 'value="zh" selected' in page


def test_exact_matches_are_sorted_before_pagination(app, client, auth):
    _prepare_current_user(app, auth, client)
    _add_candidates(app, 12, prefix="Exact")
    _add_candidates(app, 1, prefix="Partial", native="ja", learning="zh")

    first_page = client.get("/partners/discover").get_data(as_text=True)
    second_page = client.get("/partners/discover?page=2").get_data(as_text=True)

    assert "Partial 00" not in first_page
    assert "Partial 00" in second_page


def test_discover_invalid_and_out_of_range_pages_are_safe(app, client, auth):
    _prepare_current_user(app, auth, client)
    _add_candidates(app, 13)

    invalid_page = client.get("/partners/discover?page=not-a-number")
    negative_page = client.get("/partners/discover?page=-3")
    high_page = client.get("/partners/discover?page=999")

    assert invalid_page.status_code == 200
    assert "Candidate 00" in invalid_page.get_data(as_text=True)
    assert negative_page.status_code == 200
    assert "Candidate 00" in negative_page.get_data(as_text=True)
    assert high_page.status_code == 200
    assert "Candidate 12" in high_page.get_data(as_text=True)
    assert "第 2 / 2 页" in high_page.get_data(as_text=True)
