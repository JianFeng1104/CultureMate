"""Partner discovery and safe public-profile services."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import select

from ..extensions import db
from ..models import Language, PartnerRequest, User
from .matching import _calculate_match_score


LEVEL_LABELS = {
    "BEGINNER": "初级",
    "INTERMEDIATE": "中级",
    "ADVANCED": "高级",
}


def search_partners(
    current_user_id: int,
    native_language: str | None = None,
    learning_language: str | None = None,
    interests: str | Iterable[str] | None = None,
    page: int = 1,
    per_page: int = 12,
) -> dict[str, Any]:
    """Search complete public profiles and rank them deterministically.

    Reciprocal language matches rank before one-way/non-matches. Within the
    same reciprocal group, total score descends; display name and user id make
    ties stable. Returned candidates are safe DTOs, never ORM entities.
    """

    current_user = db.session.get(User, current_user_id)
    if current_user is None:
        raise LookupError(f"User {current_user_id} does not exist.")
    if not current_user.has_complete_language_profile:
        raise ValueError("Current user must have a complete language profile.")

    valid_codes = set(db.session.scalars(select(Language.code)).all())
    native_language = _optional_text(native_language)
    learning_language = _optional_text(learning_language)
    if native_language and native_language not in valid_codes:
        raise ValueError("native_language is not in the language catalog")
    if learning_language and learning_language not in valid_codes:
        raise ValueError("learning_language is not in the language catalog")
    interest_filters = _normalize_interest_filters(interests)
    page = max(_positive_int(page, "page"), 1)
    per_page = _positive_int(per_page, "per_page")
    if per_page > 100:
        raise ValueError("per_page cannot exceed 100")

    candidates = db.session.scalars(
        select(User).where(User.id != current_user.id).order_by(User.created_at.desc())
    ).all()
    cards: list[dict[str, Any]] = []
    for candidate in candidates:
        if not candidate.has_complete_language_profile:
            continue
        native_codes = {entry.language.code for entry in candidate.native_entries}
        learning_codes = {entry.language.code for entry in candidate.learning_entries}
        candidate_interest_keys = {tag.casefold() for tag in candidate.interest_tags}
        if native_language and native_language not in native_codes:
            continue
        if learning_language and learning_language not in learning_codes:
            continue
        if interest_filters and not set(interest_filters).issubset(candidate_interest_keys):
            continue

        match = _calculate_match_score(current_user, candidate)
        relationship = _pair_request(current_user.id, candidate.id)
        cards.append(
            {
                "profile": _serialize_user(candidate),
                "match": match,
                "relationship": relationship.status if relationship else None,
            }
        )

    cards.sort(
        key=lambda card: (
            not card["match"]["reciprocal_match"],
            -card["match"]["score"],
            card["profile"]["display_name"].casefold(),
            card["profile"]["user_id"],
        )
    )
    total = len(cards)
    pages = (total + per_page - 1) // per_page
    current_page = min(page, pages) if pages else 1
    start = (current_page - 1) * per_page
    return {
        "filters": {
            "native_language": native_language,
            "learning_language": learning_language,
            "interests": interest_filters,
        },
        "items": cards[start : start + per_page],
        "pagination": {
            "page": current_page,
            "per_page": per_page,
            "total": total,
            "pages": pages,
            "has_prev": current_page > 1,
            "has_next": current_page < pages,
            "prev_num": current_page - 1 if current_page > 1 else None,
            "next_num": current_page + 1 if current_page < pages else None,
        },
    }


def get_public_partner_profile(user_id: int) -> dict[str, Any]:
    """Return only fields that CultureMate already exposes publicly."""

    user = db.session.get(User, user_id)
    if user is None:
        raise LookupError(f"User {user_id} does not exist.")
    return _serialize_user(user)


def _serialize_user(user: User) -> dict[str, Any]:
    native_languages = [
        {
            "code": entry.language.code,
            "name_zh": entry.language.name_zh,
            "name_en": entry.language.name_en,
        }
        for entry in user.native_entries
    ]
    learning_languages = [
        {
            "code": entry.language.code,
            "name_zh": entry.language.name_zh,
            "name_en": entry.language.name_en,
            "level": entry.level,
            "level_label": LEVEL_LABELS.get(entry.level),
        }
        for entry in user.learning_entries
    ]
    return {
        "user_id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "bio": user.bio,
        "interests": list(user.interest_tags),
        "native_languages": native_languages,
        "learning_languages": learning_languages,
        "learning_levels": {
            entry["code"]: entry["level"] for entry in learning_languages
        },
    }


def _pair_request(first_id: int, second_id: int) -> PartnerRequest | None:
    low_id, high_id = PartnerRequest.pair_ids(first_id, second_id)
    return db.session.scalar(
        select(PartnerRequest).where(
            PartnerRequest.pair_low_id == low_id,
            PartnerRequest.pair_high_id == high_id,
        )
    )


def _normalize_interest_filters(interests: str | Iterable[str] | None) -> list[str]:
    if interests is None:
        return []
    raw_values = interests.split(",") if isinstance(interests, str) else interests
    normalized: list[str] = []
    for value in raw_values:
        cleaned = _optional_text(value)
        key = cleaned.casefold() if cleaned else ""
        if key and key not in normalized:
            normalized.append(key)
    return normalized


def _optional_text(value: Any) -> str | None:
    cleaned = " ".join(str(value).split()) if value is not None else ""
    return cleaned or None


def _positive_int(value: Any, field_name: str) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field_name} must be an integer") from error
    return max(result, 1)
