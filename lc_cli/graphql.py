from __future__ import annotations

import httpx

from lc_cli.config import BASE_URL, GRAPHQL_URL

# TODO: Add queries for daily challenge, problem search/list, submission history (authenticated).
# TODO: Align public GraphQL headers with `client._auth_headers` if 403 appears on unauthenticated fetch.

QUESTION_BUNDLE = """
query LcCliQuestion($titleSlug: String!) {
    question(titleSlug: $titleSlug) {
    questionId
    questionFrontendId
    title
    titleSlug
    isPaidOnly
    content
    exampleTestcaseList
    codeSnippets {
      lang
      langSlug
      code
    }
  }
}
"""


def graphql_post(client: httpx.Client, query: str, variables: dict) -> dict:
    # TODO: Use `_fail_response` or shared helper instead of raw `raise_for_status` for consistent messages.
    r = client.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers={
            "Content-Type": "application/json",
            "Referer": BASE_URL + "/",
        },
        timeout=60.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(str(body["errors"]))
    return body.get("data") or {}


def fetch_question_bundle(client: httpx.Client, title_slug: str) -> dict:
    data = graphql_post(client, QUESTION_BUNDLE, {"titleSlug": title_slug})
    q = data.get("question")
    if not q:
        raise RuntimeError("Problem not found or GraphQL returned no question.")
    return q
