#!/usr/bin/env python3
"""Preflight for local demo: .env, database, optional OpenRouter ping.

Exit code 0 if ready; non-zero if something is missing.
"""

from __future__ import annotations

import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _SRC)

from cre_automation.env_support import (  # noqa: E402
    ensure_database_parent_dir,
    load_dotenv_from_project_root,
    project_root,
)
from cre_automation.communications import (  # noqa: E402
    DEFAULT_AI_MODEL,
    OPENROUTER_BASE_URL,
    _build_openrouter_default_headers,
    get_llm_api_key,
)
from cre_automation.models import Contact, init_db  # noqa: E402

load_dotenv_from_project_root()


def main() -> int:
    root = project_root()
    env_file = root / ".env"
    if not env_file.is_file():
        print("WARN: No .env at repo root — copy .env.example (scripts still load env from shell if set)")
    else:
        print("OK: .env present")

    key = get_llm_api_key()
    if not key:
        print("WARN: OPENROUTER_API_KEY unset — generate_draft will use template fallback only")

    db_path = os.path.abspath(
        os.environ.get("CRE_DB_PATH", os.path.join(_ROOT, "data", "cre_automation.db"))
    )
    ensure_database_parent_dir(db_path)
    if not os.path.isfile(db_path):
        print("FAIL: Database missing — run: python scripts/seed_demo.py")
        return 1

    session = init_db(db_path)
    try:
        n = session.query(Contact).count()
        if n < 1:
            print("FAIL: No contacts — run: python scripts/seed_demo.py")
            return 1
        print(f"OK: Database has {n} contact(s) at {db_path}")
    finally:
        session.close()

    if key:
        try:
            from openai import OpenAI

            client = OpenAI(
                base_url=OPENROUTER_BASE_URL,
                api_key=key,
                default_headers=_build_openrouter_default_headers() or None,
            )
            resp = client.chat.completions.create(
                model=DEFAULT_AI_MODEL,
                messages=[{"role": "user", "content": "Reply with exactly: OK"}],
                max_tokens=16,
                temperature=0,
            )
            text = (resp.choices[0].message.content or "").strip()
            if "OK" not in text.upper():
                print("FAIL: OpenRouter returned unexpected text")
                return 1
            print("OK: OpenRouter chat completion")
        except Exception as e:
            print(f"FAIL: OpenRouter request: {e}")
            return 1

    print("")
    print("Ready for demo. Suggested order:")
    print("  python scripts/demo_check.py")
    print("  python scripts/daily_followups.py")
    print("  python scripts/weekly_report.py")
    print('  $env:CONTACT_ID="1"; python scripts/generate_draft.py')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
