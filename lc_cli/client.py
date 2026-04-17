from __future__ import annotations

import time
from typing import Any

import httpx

from lc_cli.config import BASE_URL, load_session

# TODO: Reuse session from `make_client()` for posts instead of calling `load_session()` on every request.
# TODO: Exponential backoff + jitter on poll_check when state is pending; distinguish timeout vs failure.

# LeetCode / Cloudflare often return 403 for non-browser User-Agents.
_CHROME_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _auth_headers(session: str, csrf: str, referer: str) -> dict[str, str]:
    return {
        "Cookie": f"LEETCODE_SESSION={session}; csrftoken={csrf}",
        "X-CSRFToken": csrf,
        "Referer": referer,
        "Origin": BASE_URL,
        "User-Agent": _CHROME_UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    }


def _fail_response(r: httpx.Response, action: str) -> None:
    # TODO: Move to shared `lc_cli.errors` with GraphQL errors; handle 429 rate limit explicitly.
    if r.is_success:
        return
    if r.status_code == 403:
        raise RuntimeError(
            "LeetCode returned HTTP 403 Forbidden (common with bot protection). "
            "Fix: copy fresh `LEETCODE_SESSION` and `LEETCODE_CSRF` from your browser "
            "(DevTools → Application → Cookies → leetcode.com) into `.env`, save, then run again. "
            "Use values from a session where you are logged in; expired cookies also cause 403.\n"
            f"  ({action})"
        )
    body = (r.text or "")[:800]
    raise RuntimeError(f"LeetCode HTTP {r.status_code} {action}. Body (truncated): {body}")


def make_client() -> httpx.Client:
    session, csrf = load_session()
    return httpx.Client(
        headers=_auth_headers(session, csrf, BASE_URL + "/"),
        follow_redirects=True,
        timeout=60.0,
    )


def interpret_solution(
    client: httpx.Client,
    *,
    slug: str,
    question_id: str,
    lang: str,
    typed_code: str,
    data_input: str,
) -> dict[str, Any]:
    url = f"{BASE_URL}/problems/{slug}/interpret_solution/"
    session, csrf = load_session()
    r = client.post(
        url,
        json={
            "lang": lang,
            "question_id": int(question_id)
            if str(question_id).isdigit()
            else question_id,
            "typed_code": typed_code,
            "data_input": data_input,
            "test_mode": False,
        },
        headers=_auth_headers(session, csrf, f"{BASE_URL}/problems/{slug}/"),
    )
    _fail_response(r, f"POST interpret_solution {slug}")
    return r.json()


def submit_solution(
    client: httpx.Client,
    *,
    slug: str,
    question_id: str,
    lang: str,
    typed_code: str,
) -> dict[str, Any]:
    url = f"{BASE_URL}/problems/{slug}/submit/"
    session, csrf = load_session()
    r = client.post(
        url,
        json={
            "lang": lang,
            "question_id": int(question_id)
            if str(question_id).isdigit()
            else question_id,
            "typed_code": typed_code,
            "judge_type": "large",
        },
        headers=_auth_headers(session, csrf, f"{BASE_URL}/problems/{slug}/"),
    )
    _fail_response(r, f"POST submit {slug}")
    return r.json()


def poll_check(client: httpx.Client, submission_or_interpret_id: str | int) -> dict[str, Any]:
    """Poll /submissions/detail/<id>/check/ until state is SUCCESS or timeout."""
    sid = str(submission_or_interpret_id)
    url = f"{BASE_URL}/submissions/detail/{sid}/check/"
    session, csrf = load_session()
    deadline = time.time() + 120.0  # TODO: Configurable deadline (env / constant module).
    last: dict[str, Any] = {}
    while time.time() < deadline:
        r = client.get(
            url,
            headers=_auth_headers(session, csrf, f"{BASE_URL}/submissions/detail/{sid}/"),
        )
        _fail_response(r, f"GET submission check {sid}")
        last = r.json()
        if last.get("state") == "SUCCESS":
            return last
        if last.get("state") in ("FAILURE",):
            return last
        time.sleep(1.0)  # TODO: Adaptive interval when queue is busy (site-dependent).
    return last
