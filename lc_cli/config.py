import json
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:  # pragma: no cover
        return False


# Load `.env` from the current working directory or any parent (typical: repo root).
load_dotenv()

BASE_URL = "https://leetcode.com"
GRAPHQL_URL = f"{BASE_URL}/graphql"
PROBLEMS_ALL_URL = f"{BASE_URL}/api/problems/all/"


def state_path() -> Path:
    return Path.cwd() / ".lc" / "state.json"


def load_state() -> dict:
    p = state_path()
    if not p.is_file():
        raise FileNotFoundError(
            "No active problem in this directory. Run `lc open <id>` first."
        )
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(data: dict) -> None:
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_session() -> tuple[str, str]:
    """Return (leetcode_session, csrftoken) from the environment.

    Values are read from the process environment. Put them in a ``.env`` file in the
    project root (see ``.env.example``); that file is loaded automatically on startup.
    You can also export ``LEETCODE_SESSION`` and ``LEETCODE_CSRF`` in the shell.
    """
    # TODO: Optional `cf_clearance` / full Cookie header for stubborn Cloudflare 403 (advanced, fragile).
    s = os.environ.get("LEETCODE_SESSION", "").strip()
    c = os.environ.get("LEETCODE_CSRF", os.environ.get("CSRFTOKEN", "")).strip()
    if s and c:
        return s, c
    raise RuntimeError(
        "Missing LeetCode cookies. Create a `.env` file in the project root (copy from "
        "`.env.example`) and set LEETCODE_SESSION and LEETCODE_CSRF, or export them in "
        "your shell. Copy both values from your browser while logged into "
        "https://leetcode.com (Application → Cookies)."
    )
