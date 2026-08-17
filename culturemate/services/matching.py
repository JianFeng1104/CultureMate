"""Deterministic CultureMate language, interest and level matching."""

from typing import Any

from ..extensions import db
from ..models import User


LEVEL_VALUES = {
    "BEGINNER": 1,
    "INTERMEDIATE": 2,
    "ADVANCED": 3,
}


def calculate_match_score(current_user_id: int, candidate_user_id: int) -> dict[str, Any]:
    """Calculate a JSON-compatible rule-based score for two persisted users."""

    current_user = db.session.get(User, current_user_id)
    candidate = db.session.get(User, candidate_user_id)
    if current_user is None:
        raise LookupError(f"User {current_user_id} does not exist.")
    if candidate is None:
        raise LookupError(f"User {candidate_user_id} does not exist.")
    if current_user.id == candidate.id:
        raise ValueError("A user cannot be matched with themselves.")
    return _calculate_match_score(current_user, candidate)


def get_common_interests(current_user_id: int, candidate_user_id: int) -> list[str]:
    """Return exact, case-insensitive common interest tags using public labels."""

    current_user = db.session.get(User, current_user_id)
    candidate = db.session.get(User, candidate_user_id)
    if current_user is None or candidate is None:
        raise LookupError("Both users must exist.")
    return _common_interests(current_user, candidate)


def _calculate_match_score(current_user: User, candidate: User) -> dict[str, Any]:
    current_native = {entry.language_id for entry in current_user.native_entries}
    current_learning = {entry.language_id for entry in current_user.learning_entries}
    candidate_native = {entry.language_id for entry in candidate.native_entries}
    candidate_learning = {entry.language_id for entry in candidate.learning_entries}

    candidate_offers = candidate_native & current_learning
    candidate_needs = candidate_learning & current_native
    reciprocal_match = bool(candidate_offers and candidate_needs)
    one_way_match = bool(candidate_offers or candidate_needs)
    language_score = 60 if reciprocal_match else 30 if one_way_match else 0
    reasons: list[str] = []

    offered_names = _language_names(candidate.native_entries, candidate_offers)
    needed_names = _language_names(candidate.learning_entries, candidate_needs)
    if reciprocal_match:
        reasons.append(
            f"TA 会说{'、'.join(offered_names)}，并正在学习你会的{'、'.join(needed_names)}"
        )
    elif offered_names:
        reasons.append(f"TA 会说你正在学习的{'、'.join(offered_names)}")
    elif needed_names:
        reasons.append(f"TA 正在学习你会的{'、'.join(needed_names)}")

    common_interests = _common_interests(current_user, candidate)
    interest_score = min(len(common_interests) * 10, 30)
    if common_interests:
        reasons.append(f"共同兴趣：{'、'.join(common_interests[:3])}")

    current_levels = [
        LEVEL_VALUES[entry.level]
        for entry in current_user.learning_entries
        if entry.language_id in candidate_offers and entry.level in LEVEL_VALUES
    ]
    candidate_levels = [
        LEVEL_VALUES[entry.level]
        for entry in candidate.learning_entries
        if entry.language_id in candidate_needs and entry.level in LEVEL_VALUES
    ]
    levels_comparable = bool(current_levels and candidate_levels)
    level_compatible = levels_comparable and min(
        abs(current_level - candidate_level)
        for current_level in current_levels
        for candidate_level in candidate_levels
    ) <= 1
    level_score = 10 if level_compatible else 0
    if level_compatible:
        reasons.append("双方相关学习语言的熟练程度相近")

    score = min(language_score + interest_score + level_score, 100)
    return {
        "score": score,
        "language_score": language_score,
        "interest_score": interest_score,
        "level_score": level_score,
        "reciprocal_match": reciprocal_match,
        "one_way_match": one_way_match,
        "common_interests": common_interests,
        "levels_comparable": levels_comparable,
        "level_compatible": bool(level_compatible),
        "language_matches": {
            "candidate_native_for_current_learning": offered_names,
            "candidate_learning_for_current_native": needed_names,
        },
        "reasons": reasons,
    }


def _common_interests(current_user: User, candidate: User) -> list[str]:
    candidate_tags = {tag.casefold() for tag in candidate.interest_tags}
    return [tag for tag in current_user.interest_tags if tag.casefold() in candidate_tags]


def _language_names(entries, language_ids: set[int]) -> list[str]:
    return [entry.language.name_zh for entry in entries if entry.language_id in language_ids]
