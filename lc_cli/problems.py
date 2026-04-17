"""Resolve frontend question id -> slug and cache the all-problems index."""

from __future__ import annotations

import json
import random
import time
from pathlib import Path

import httpx

from lc_cli.config import PROBLEMS_ALL_URL

_CACHE_TTL_SEC = 24 * 3600  # TODO: Env `LC_PROBLEMS_CACHE_TTL` or invalidate on demand.


def _cache_file() -> Path:
    # TODO: Allow override (e.g. XDG_CACHE_HOME) for cache location.
    return Path.home() / ".cache" / "lc" / "problems_all.json"


def load_problems_index(client: httpx.Client) -> dict:
    """Return API /problems/all/ JSON (with stat_status_pairs)."""
    cache = _cache_file()
    now = time.time()
    if cache.is_file():
        try:
            raw = json.loads(cache.read_text(encoding="utf-8"))
            if now - raw.get("_fetched_at", 0) < _CACHE_TTL_SEC:
                return raw["payload"]
        except (json.JSONDecodeError, KeyError, OSError):
            pass
    r = client.get(PROBLEMS_ALL_URL, timeout=60.0)
    r.raise_for_status()  # TODO: Friendly error if LeetCode blocks or JSON shape changes.
    payload = r.json()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(
        json.dumps({"_fetched_at": now, "payload": payload}, indent=0),
        encoding="utf-8",
    )
    return payload


def resolve_by_frontend_id(client: httpx.Client, frontend_id: int) -> dict:
    data = load_problems_index(client)
    for pair in data.get("stat_status_pairs", []):
        stat = pair.get("stat") or {}
        if int(stat.get("frontend_question_id", -1)) == frontend_id:
            return {
                "question_id": str(stat["question_id"]),
                "title_slug": stat.get("question__title_slug") or "",
                "paid_only": bool(pair.get("paid_only")),
            }
    raise LookupError(f"No problem with frontend id {frontend_id}")


def random_frontend_id_in_range(
    client: httpx.Client,
    lo: int,
    hi: int,
    *,
    exclude_paid_only: bool = True,
) -> int:
    """Pick a random problem number (frontend id) in [lo, hi] inclusive.

    By default skips LeetCode Premium–only problems (often inaccessible or odd templates).
    """
    if lo > hi:
        raise ValueError("range_start must be less than or equal to range_end")
    data = load_problems_index(client)
    candidates: list[int] = []
    for pair in data.get("stat_status_pairs", []):
        if exclude_paid_only and pair.get("paid_only"):
            continue
        stat = pair.get("stat") or {}
        fid = int(stat.get("frontend_question_id", -1))
        if lo <= fid <= hi:
            candidates.append(fid)
    if not candidates:
        hint = (
            " (no non-Premium problems in this range; try a different range or use --include-premium)"
            if exclude_paid_only
            else ""
        )
        raise LookupError(f"No problems with frontend id in [{lo}, {hi}]{hint}")
    # TODO: Optional `random_frontend_filtered` — by tag, difficulty, excluding attempted (needs progress API).
    return random.choice(candidates)
