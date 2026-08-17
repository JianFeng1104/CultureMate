from sqlalchemy import select

from culturemate.extensions import db
from culturemate.models import Language, User, UserLanguage
from culturemate.services import (
    calculate_match_score,
    get_common_interests,
    get_public_partner_profile,
    search_partners,
)


def _add_profile(
    username,
    *,
    native=("zh",),
    learning=None,
    interests="",
    display_name=None,
):
    learning = learning or {"en": "BEGINNER"}
    language_ids = {
        language.code: language.id for language in db.session.scalars(select(Language)).all()
    }
    user = User(
        username=username,
        email=f"{username}@example.com",
        display_name=display_name or username.title(),
        bio=f"{username} bio",
        interests=interests,
    )
    user.set_password("Pass1234")
    db.session.add(user)
    db.session.flush()
    db.session.add_all(
        [
            UserLanguage(
                user_id=user.id,
                language_id=language_ids[code],
                type="NATIVE",
            )
            for code in native
        ]
        + [
            UserLanguage(
                user_id=user.id,
                language_id=language_ids[code],
                type="LEARNING",
                level=level,
            )
            for code, level in learning.items()
        ]
    )
    db.session.flush()
    return user


def test_exact_reciprocal_match_gives_sixty_language_points(app):
    with app.app_context():
        current = _add_profile("alice")
        candidate = _add_profile("emma", native=("en",), learning={"zh": "BEGINNER"})
        db.session.commit()

        result = calculate_match_score(current.id, candidate.id)

        assert result["language_score"] == 60
        assert result["reciprocal_match"] is True


def test_one_way_language_match_gives_thirty_points(app):
    with app.app_context():
        current = _add_profile("alice")
        candidate = _add_profile("emma", native=("en",), learning={"ja": "BEGINNER"})
        db.session.commit()

        result = calculate_match_score(current.id, candidate.id)

        assert result["language_score"] == 30
        assert result["reciprocal_match"] is False


def test_no_language_match_gives_zero(app):
    with app.app_context():
        current = _add_profile("alice")
        candidate = _add_profile("haru", native=("ja",), learning={"ko": "BEGINNER"})
        db.session.commit()

        assert calculate_match_score(current.id, candidate.id)["language_score"] == 0


def test_common_interest_scoring_is_exact_and_capped_at_thirty(app):
    with app.app_context():
        current = _add_profile("alice", interests="旅行,电影,摄影,美食")
        one = _add_profile(
            "one", native=("en",), learning={"zh": "BEGINNER"}, interests="旅行,阅读"
        )
        three = _add_profile(
            "three",
            native=("en",),
            learning={"zh": "BEGINNER"},
            interests="旅行,电影,摄影",
        )
        four = _add_profile(
            "four",
            native=("en",),
            learning={"zh": "BEGINNER"},
            interests="旅行,电影,摄影,美食",
        )
        db.session.commit()

        assert calculate_match_score(current.id, one.id)["interest_score"] == 10
        assert calculate_match_score(current.id, three.id)["interest_score"] == 30
        assert calculate_match_score(current.id, four.id)["interest_score"] == 30
        assert get_common_interests(current.id, one.id) == ["旅行"]


def test_compatible_learning_levels_give_ten_points(app):
    with app.app_context():
        current = _add_profile("alice", learning={"en": "BEGINNER"})
        candidate = _add_profile(
            "emma", native=("en",), learning={"zh": "INTERMEDIATE"}
        )
        db.session.commit()

        result = calculate_match_score(current.id, candidate.id)

        assert result["level_score"] == 10
        assert result["level_compatible"] is True


def test_incompatible_learning_levels_give_zero(app):
    with app.app_context():
        current = _add_profile("alice", learning={"en": "BEGINNER"})
        candidate = _add_profile("emma", native=("en",), learning={"zh": "ADVANCED"})
        db.session.commit()

        assert calculate_match_score(current.id, candidate.id)["level_score"] == 0


def test_missing_level_does_not_invent_points_or_reason(app):
    with app.app_context():
        current = _add_profile("alice", learning={"en": None})
        candidate = _add_profile(
            "emma", native=("en",), learning={"zh": "INTERMEDIATE"}
        )
        db.session.commit()

        result = calculate_match_score(current.id, candidate.id)

        assert result["level_score"] == 0
        assert result["levels_comparable"] is False
        assert not any("熟练程度" in reason for reason in result["reasons"])


def test_match_score_never_exceeds_one_hundred_and_reasons_are_real(app):
    with app.app_context():
        current = _add_profile("alice", interests="旅行,电影,摄影,美食")
        candidate = _add_profile(
            "emma",
            native=("en",),
            learning={"zh": "INTERMEDIATE"},
            interests="旅行,电影,摄影,美食",
        )
        db.session.commit()

        result = calculate_match_score(current.id, candidate.id)

        assert result["score"] == 100
        assert result["reasons"] == [
            "TA 会说英语，并正在学习你会的中文",
            "共同兴趣：旅行、电影、摄影",
            "双方相关学习语言的熟练程度相近",
        ]


def test_higher_score_ranks_first_within_reciprocal_group(app):
    with app.app_context():
        current = _add_profile("alice", interests="旅行,电影,摄影")
        lower = _add_profile(
            "lower", native=("en",), learning={"zh": "ADVANCED"}, interests=""
        )
        higher = _add_profile(
            "higher",
            native=("en",),
            learning={"zh": "INTERMEDIATE"},
            interests="旅行,电影,摄影",
        )
        db.session.commit()

        result = search_partners(current.id)

        assert [item["profile"]["user_id"] for item in result["items"]][:2] == [
            higher.id,
            lower.id,
        ]


def test_reciprocal_match_remains_before_non_reciprocal(app):
    with app.app_context():
        current = _add_profile("alice", interests="旅行,电影,摄影")
        reciprocal = _add_profile(
            "zulu", native=("en",), learning={"zh": "ADVANCED"}, interests=""
        )
        one_way = _add_profile(
            "alpha",
            native=("en",),
            learning={"ja": "BEGINNER"},
            interests="旅行,电影,摄影",
        )
        db.session.commit()

        result = search_partners(current.id)

        assert result["items"][0]["profile"]["user_id"] == reciprocal.id
        assert result["items"][1]["profile"]["user_id"] == one_way.id


def test_partner_search_language_interest_and_combined_filters(app):
    with app.app_context():
        current = _add_profile("alice")
        match = _add_profile(
            "emma",
            native=("en",),
            learning={"zh": "BEGINNER"},
            interests="旅行,电影",
        )
        _add_profile(
            "haru", native=("ja",), learning={"zh": "BEGINNER"}, interests="旅行"
        )
        db.session.commit()

        assert [
            item["profile"]["user_id"]
            for item in search_partners(current.id, native_language="en")["items"]
        ] == [match.id]
        assert [
            item["profile"]["user_id"]
            for item in search_partners(current.id, learning_language="zh")["items"]
        ] == [match.id, match.id + 1]
        assert [
            item["profile"]["user_id"]
            for item in search_partners(current.id, interests="电影")["items"]
        ] == [match.id]
        combined = search_partners(
            current.id,
            native_language="en",
            learning_language="zh",
            interests="旅行,电影",
        )
        assert [item["profile"]["user_id"] for item in combined["items"]] == [match.id]


def test_incomplete_profiles_are_excluded(app):
    with app.app_context():
        current = _add_profile("alice")
        incomplete = User(
            username="empty",
            email="empty@example.com",
            password_hash="unused",
            display_name="Empty",
            bio="",
            interests="旅行",
        )
        db.session.add(incomplete)
        db.session.commit()

        result = search_partners(current.id)

        assert all(item["profile"]["user_id"] != incomplete.id for item in result["items"])


def test_partner_search_pagination_and_filters_are_stable(app):
    with app.app_context():
        current = _add_profile("alice")
        for index in range(5):
            _add_profile(
                f"candidate{index}",
                native=("en",),
                learning={"zh": "BEGINNER"},
                interests="旅行",
                display_name=f"Candidate {index}",
            )
        db.session.commit()

        first = search_partners(current.id, interests="旅行", page=1, per_page=2)
        second = search_partners(current.id, interests="旅行", page=2, per_page=2)

        assert first["filters"]["interests"] == ["旅行"]
        assert first["pagination"]["pages"] == 3
        assert {item["profile"]["user_id"] for item in first["items"]}.isdisjoint(
            {item["profile"]["user_id"] for item in second["items"]}
        )


def test_tied_partner_scores_have_stable_display_name_order(app):
    with app.app_context():
        current = _add_profile("alice")
        bravo = _add_profile(
            "bravo", native=("en",), learning={"zh": "BEGINNER"}, display_name="Bravo"
        )
        alpha = _add_profile(
            "alpha", native=("en",), learning={"zh": "BEGINNER"}, display_name="Alpha"
        )
        db.session.commit()

        result = search_partners(current.id)

        assert [item["profile"]["user_id"] for item in result["items"]] == [
            alpha.id,
            bravo.id,
        ]


def test_public_partner_profile_contains_only_allowed_fields_and_levels(app):
    with app.app_context():
        user = _add_profile(
            "alice",
            learning={"en": "ADVANCED"},
            interests="旅行,电影",
        )
        db.session.commit()

        result = get_public_partner_profile(user.id)

        assert set(result) == {
            "user_id",
            "username",
            "display_name",
            "bio",
            "interests",
            "native_languages",
            "learning_languages",
            "learning_levels",
        }
        assert result["learning_levels"] == {"en": "ADVANCED"}
        assert result["learning_languages"][0]["level_label"] == "高级"
        assert "email" not in result
        assert "password_hash" not in result
