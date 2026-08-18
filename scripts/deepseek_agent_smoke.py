r"""Manually exercise the real CultureMate DeepSeek agent.

Run from the project root with an existing complete-profile user id:
    .\.venv\Scripts\python.exe scripts\deepseek_agent_smoke.py --user-id 1
"""

import argparse
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from culturemate.environment import load_local_environment  # noqa: E402


load_local_environment()

from culturemate import create_app  # noqa: E402
from culturemate.agent import AgentRunner, DeepSeekClient  # noqa: E402
from culturemate.agent.exceptions import AgentError  # noqa: E402
from culturemate.services import get_public_partner_profile, search_partners  # noqa: E402


PROJECT_NAME = "CultureMate"
PROVIDER_NAME = "DeepSeek"
TEST_PROMPT = "帮我找英语母语、正在学习中文的语言伙伴，并根据真实资料解释匹配原因。"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a manual CultureMate DeepSeek smoke test.")
    parser.add_argument(
        "--user-id",
        type=int,
        required=True,
        help="Existing authenticated-user equivalent whose profile is used for matching.",
    )
    args = parser.parse_args()
    if args.user_id < 1:
        parser.error("--user-id must be a positive integer")
    configured_model = os.environ.get("DEEPSEEK_MODEL") or "deepseek-v4-flash"
    print(f"Project: {PROJECT_NAME}")
    print(f"Provider: {PROVIDER_NAME}")
    print(f"Model: {configured_model}")
    print(f"Test prompt: {TEST_PROMPT}")
    if not os.environ.get("DEEPSEEK_API_KEY", "").strip():
        print("Status: FAILURE")
        print("Reason: DEEPSEEK_API_KEY is not configured; no API request was made.")
        return 2

    app = create_app()
    try:
        with app.app_context():
            profile = get_public_partner_profile(args.user_id)
            if not profile["native_languages"] or not profile["learning_languages"]:
                raise ValueError(
                    "The selected user does not have a complete language profile; "
                    "no API request was made."
                )
            candidates = search_partners(
                current_user_id=args.user_id,
                native_language="en",
                learning_language="zh",
                page=1,
                per_page=1,
            )
            if not candidates["items"]:
                raise ValueError(
                    "No matching demo candidate is available; no API request was made."
                )
            client = DeepSeekClient.from_config(app.config)
            answer = AgentRunner(client).run(
                TEST_PROMPT,
                current_user_id=args.user_id,
            )
    except AgentError as error:
        print("Status: FAILURE")
        print(f"Reason: {type(error).__name__}")
        return 1
    except (LookupError, ValueError) as error:
        print("Status: FAILURE")
        print(f"Reason: {error}")
        return 1

    print("Final assistant response:")
    print(answer)
    print("Status: SUCCESS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
