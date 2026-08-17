"""CultureMate read-only tool schemas and explicit service wrappers."""

import json
import logging
from collections.abc import Callable, Mapping
from typing import Any

from ..models import LANGUAGE_CATALOG
from ..services import (
    calculate_match_score,
    get_common_interests,
    get_public_partner_profile,
    search_partners,
)


LOGGER = logging.getLogger(__name__)


FORBIDDEN_OUTPUT_KEYS = {
    "api_key",
    "authorization",
    "authorization_header",
    "email",
    "password",
    "password_hash",
    "session",
    "secret_key",
    "csrf",
    "csrf_token",
    "_csrf_token",
}

LANGUAGE_CODES = tuple(code for code, _name_zh, _name_en in LANGUAGE_CATALOG)
LANGUAGE_CODE_GUIDE = "; ".join(
    f"{code} = {name_en} ({name_zh})" for code, name_zh, name_en in LANGUAGE_CATALOG
)


def _language_parameter(label: str) -> dict[str, Any]:
    return {
        "type": "string",
        "enum": list(LANGUAGE_CODES),
        "description": (
            f"Convert the user's natural-language {label} to a canonical CultureMate "
            f"language code. Available mappings: {LANGUAGE_CODE_GUIDE}."
        ),
    }

CULTURE_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_partners",
            "description": "Search real complete CultureMate profiles for the authenticated user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "native_language": _language_parameter("native language"),
                    "learning_language": _language_parameter("learning language"),
                    "interest": {
                        "type": "string",
                        "maxLength": 30,
                        "description": "One exact normalized CultureMate interest tag.",
                    },
                    "page": {"type": "integer", "minimum": 1},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_partner_profile",
            "description": "Get one candidate's safe public CultureMate profile.",
            "parameters": {
                "type": "object",
                "properties": {"candidate_user_id": {"type": "integer", "minimum": 1}},
                "required": ["candidate_user_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_match_score",
            "description": "Use CultureMate's deterministic Match Engine for one candidate.",
            "parameters": {
                "type": "object",
                "properties": {"candidate_user_id": {"type": "integer", "minimum": 1}},
                "required": ["candidate_user_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_common_interests",
            "description": "Get exact common interests with one candidate from real profiles.",
            "parameters": {
                "type": "object",
                "properties": {"candidate_user_id": {"type": "integer", "minimum": 1}},
                "required": ["candidate_user_id"],
                "additionalProperties": False,
            },
        },
    },
]


def _search_partners(arguments: dict[str, Any], trusted_context: Mapping[str, Any]) -> Any:
    _reject_unknown_arguments(arguments, {"native_language", "learning_language", "interest", "page"})
    _validate_optional_enum(arguments, "native_language", LANGUAGE_CODES)
    _validate_optional_enum(arguments, "learning_language", LANGUAGE_CODES)
    _validate_optional_strings(arguments, {"interest"}, maximum=30)
    _validate_optional_int(arguments, "page", minimum=1)
    current_user_id = _trusted_current_user_id(trusted_context)
    return search_partners(
        current_user_id=current_user_id,
        native_language=arguments.get("native_language"),
        learning_language=arguments.get("learning_language"),
        interests=arguments.get("interest"),
        page=arguments.get("page", 1),
        per_page=6,
    )


def _get_partner_profile(arguments: dict[str, Any], trusted_context: Mapping[str, Any]) -> Any:
    _reject_unknown_arguments(arguments, {"candidate_user_id"})
    candidate_user_id = _required_int(arguments, "candidate_user_id", minimum=1)
    return get_public_partner_profile(candidate_user_id)


def _calculate_score(arguments: dict[str, Any], trusted_context: Mapping[str, Any]) -> Any:
    _reject_unknown_arguments(arguments, {"candidate_user_id"})
    candidate_user_id = _required_int(arguments, "candidate_user_id", minimum=1)
    return calculate_match_score(_trusted_current_user_id(trusted_context), candidate_user_id)


def _get_interests(arguments: dict[str, Any], trusted_context: Mapping[str, Any]) -> Any:
    _reject_unknown_arguments(arguments, {"candidate_user_id"})
    candidate_user_id = _required_int(arguments, "candidate_user_id", minimum=1)
    return get_common_interests(_trusted_current_user_id(trusted_context), candidate_user_id)


TOOL_HANDLERS: dict[str, Callable[[dict[str, Any], Mapping[str, Any]], Any]] = {
    "search_partners": _search_partners,
    "get_partner_profile": _get_partner_profile,
    "calculate_match_score": _calculate_score,
    "get_common_interests": _get_interests,
}


def execute_tool_call(
    tool_name: str,
    raw_arguments: str,
    trusted_context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and execute one allow-listed tool using trusted server context."""

    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        LOGGER.warning(
            "agent_tool service=CultureMate tool=%s success=false category=unknown",
            tool_name,
        )
        return _tool_error("unknown_tool", "This tool is not available.")
    try:
        arguments = json.loads(raw_arguments or "{}")
    except json.JSONDecodeError:
        LOGGER.warning(
            "agent_tool service=CultureMate tool=%s success=false category=invalid_json",
            tool_name,
        )
        return _tool_error("invalid_arguments", "Tool arguments must be valid JSON.")
    if not isinstance(arguments, dict):
        LOGGER.warning(
            "agent_tool service=CultureMate tool=%s success=false category=invalid_type",
            tool_name,
        )
        return _tool_error("invalid_arguments", "Tool arguments must be a JSON object.")
    try:
        result = handler(arguments, trusted_context or {})
        safe_result = _sanitize_output(result)
        json.dumps(safe_result, ensure_ascii=False)
        LOGGER.info("agent_tool service=CultureMate tool=%s success=true", tool_name)
        return {"ok": True, "data": safe_result}
    except (LookupError, TypeError, ValueError) as error:
        LOGGER.warning(
            "agent_tool service=CultureMate tool=%s success=false category=%s",
            tool_name,
            type(error).__name__,
        )
        return _tool_error("service_error", _safe_service_message(error))
    except Exception as error:
        LOGGER.error(
            "agent_tool service=CultureMate tool=%s success=false category=%s",
            tool_name,
            type(error).__name__,
        )
        return _tool_error("tool_failed", "The tool could not complete safely.")


def _trusted_current_user_id(trusted_context: Mapping[str, Any]) -> int:
    value = trusted_context.get("current_user_id")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("Trusted current user context is missing.")
    return value


def _sanitize_output(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _sanitize_output(item)
            for key, item in value.items()
            if str(key).casefold() not in FORBIDDEN_OUTPUT_KEYS
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize_output(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError("Tool result is not JSON-compatible")


def _reject_unknown_arguments(arguments: Mapping[str, Any], allowed: set[str]) -> None:
    if set(arguments) - allowed:
        raise ValueError("Unsupported tool arguments were provided.")


def _required_int(arguments: Mapping[str, Any], key: str, minimum: int) -> int:
    if key not in arguments or isinstance(arguments[key], bool) or not isinstance(arguments[key], int):
        raise ValueError(f"{key} must be an integer.")
    if arguments[key] < minimum:
        raise ValueError(f"{key} is outside the allowed range.")
    return arguments[key]


def _validate_optional_int(arguments: Mapping[str, Any], key: str, minimum: int) -> None:
    if key not in arguments:
        return
    value = arguments[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{key} must be an integer in the allowed range.")


def _validate_optional_strings(
    arguments: Mapping[str, Any], keys: set[str], maximum: int = 100
) -> None:
    for key in keys & set(arguments):
        value = arguments[key]
        if not isinstance(value, str) or len(value) > maximum:
            raise ValueError(f"{key} must be a short string.")


def _validate_optional_enum(
    arguments: Mapping[str, Any], key: str, allowed_values: tuple[str, ...]
) -> None:
    if key not in arguments:
        return
    value = arguments[key]
    if not isinstance(value, str) or value not in allowed_values:
        raise ValueError(f"{key} must use a canonical application value.")


def _tool_error(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def _safe_service_message(error: Exception) -> str:
    if isinstance(error, LookupError):
        return "The requested record was not found."
    return "The requested parameters or trusted context are invalid."
