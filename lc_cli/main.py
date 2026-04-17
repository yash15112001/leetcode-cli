from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import httpx
import typer
from bs4 import BeautifulSoup
from rich import print as rprint

from lc_cli import __version__
from lc_cli.client import interpret_solution, make_client, poll_check, submit_solution
from lc_cli.config import load_state, save_state, state_path
from lc_cli.graphql import fetch_question_bundle
from lc_cli.html_text import html_to_markdown
from lc_cli.ide_open import open_lc_session

from lc_cli.problems import random_frontend_id_in_range, resolve_by_frontend_id
from lc_cli.results import print_check_result

app = typer.Typer(no_args_is_help=True, add_completion=False)

# TODO: Add `lc open daily` / `lc problems --tag` / `lc submissions` (see GitHub issues).
# TODO: TypedDict or pydantic models for GraphQL/REST payloads instead of raw dicts.


def _pick_snippet(snippets: list[dict], lang: str) -> str:
    lang = lang.lower()
    for s in snippets or []:
        if (s.get("langSlug") or "").lower() == lang:
            return s.get("code") or ""
    for s in snippets or []:
        if (s.get("lang") or "").lower() == lang.replace("python3", "python"):
            return s.get("code") or ""
    raise typer.BadParameter(f"No code template for language {lang!r} on this problem.")


def _has_snippet_for_lang(snippets: list[dict], lang: str) -> bool:
    # TODO: Deduplicate with `_pick_snippet` (single helper: resolve snippet or None).
    """Whether LeetCode returned a starter template for this language (e.g. SQL-only has no python3)."""
    lang = lang.lower()
    for s in snippets or []:
        if (s.get("langSlug") or "").lower() == lang and (s.get("code") or "").strip():
            return True
    for s in snippets or []:
        if (s.get("lang") or "").lower() == lang.replace("python3", "python") and (
            s.get("code") or ""
        ).strip():
            return True
    return False


_RANDOM_OPEN_MAX_ATTEMPTS = 5  # TODO: Make configurable (env / lc.toml) if random keeps failing.


def _premium_statement_unusable(q: dict) -> bool:
    """True when GraphQL marks the problem Premium and the statement looks empty (no subscription / locked)."""
    if not q.get("isPaidOnly"):
        return False
    text = BeautifulSoup(q.get("content") or "", "html.parser").get_text(strip=True)
    # TODO: Tune threshold or use structured signals; magic `40` may mis-classify short statements.
    return len(text) < 40


def _default_lang() -> str:
    return os.environ.get("LC_LANG", "python3")


@app.command()
def version() -> None:
    """Print version."""
    typer.echo(__version__)


@app.command("open")
def open_problem(
    spec: str = typer.Argument(
        ...,
        help="Problem number (e.g. 1), or the word random with two bounds below.",
        metavar="ID|random",
    ),
    range_start: Optional[int] = typer.Argument(
        None,
        help="With random: inclusive lower bound (frontend problem #).",
    ),
    range_end: Optional[int] = typer.Argument(
        None,
        help="With random: inclusive upper bound (frontend problem #).",
    ),
    lang: str = typer.Option(
        None,
        "--lang",
        "-l",
        help="Language slug (python3, cpp, java, ...). Default: LC_LANG or python3.",
    ),
    editor: bool = typer.Option(
        False,
        "--editor",
        help="Open only the solution in $EDITOR (e.g. vim), like the old behavior.",
    ),
    include_premium: bool = typer.Option(
        False,
        "--include-premium",
        help="With random: allow Premium-only problems in the pool (default skips them).",
    ),
) -> None:
    """Fetch a problem by id (or random id in a range), write template + statement, open in Cursor/VS Code."""
    lang = (lang or _default_lang()).strip()
    with httpx.Client(follow_redirects=True, timeout=60.0) as pub:
        if spec.lower() == "random":
            if range_start is None or range_end is None:
                raise typer.BadParameter(
                    "Usage: lc open random <range_start> <range_end>  (e.g. lc open random 100 200)"
                )
            frontend_id: int | None = None
            meta: dict | None = None
            q: dict | None = None
            for _ in range(_RANDOM_OPEN_MAX_ATTEMPTS):
                try:
                    candidate = random_frontend_id_in_range(
                        pub,
                        range_start,
                        range_end,
                        exclude_paid_only=not include_premium,
                    )
                except ValueError as e:
                    raise typer.BadParameter(str(e)) from e
                except LookupError as e:
                    raise typer.BadParameter(str(e)) from e
                m = resolve_by_frontend_id(pub, candidate)
                try:
                    q_try = fetch_question_bundle(pub, m["title_slug"])
                except RuntimeError:
                    # TODO: Log GraphQL failure (debug) or count skip reasons for clearer UX.
                    continue
                if not include_premium and q_try.get("isPaidOnly"):
                    continue
                if _premium_statement_unusable(q_try):
                    continue
                if not _has_snippet_for_lang(q_try.get("codeSnippets") or [], lang):
                    continue
                frontend_id = candidate
                meta = m
                q = q_try
                break
            if frontend_id is None or meta is None or q is None:
                raise typer.BadParameter(
                    f"No usable problem in [{range_start}, {range_end}] after {_RANDOM_OPEN_MAX_ATTEMPTS} random tries "
                    f"(skips Premium you cannot access, missing {lang!r} template, or fetch errors). "
                    f"Try another range, `--lang`, or `--include-premium` if you have Premium."
                )
            rprint(
                f"[cyan]Random pick:[/cyan] problem #[bold]{frontend_id}[/bold] "
                f"(inclusive range {range_start}–{range_end})"
            )
        else:
            if range_start is not None or range_end is not None:
                raise typer.BadParameter(
                    "Unexpected extra numbers. Use: lc open random <start> <end> to pick at random."
                )
            try:
                frontend_id = int(spec)
            except ValueError:
                raise typer.BadParameter(
                    f"Expected a problem number or 'random', got {spec!r}"
                ) from None
            meta = resolve_by_frontend_id(pub, frontend_id)
            if meta.get("paid_only"):
                rprint(
                    "[yellow]This problem is LeetCode Premium-only in the index; fetch may fail without access.[/yellow]"
                )
            q = fetch_question_bundle(pub, meta["title_slug"])

    assert meta is not None and q is not None
    body_md = html_to_markdown(q.get("content") or "")
    snippet = _pick_snippet(q.get("codeSnippets") or [], lang)
    examples = q.get("exampleTestcaseList") or []
    data_input = "\n".join(examples)

    root = Path.cwd() / ".lc"
    root.mkdir(parents=True, exist_ok=True)
    legacy_txt = root / "statement.txt"
    if legacy_txt.is_file():
        legacy_txt.unlink()
    legacy_html = root / "statement.preview.html"
    if legacy_html.is_file():
        legacy_html.unlink()
    stmt = root / "statement.md"
    slug = str(q.get("titleSlug") or "")
    title = str(q.get("title") or "")
    sol = root / f"solution.{_ext_for_lang(lang)}"
    statement_source = (
        f"# {title}\n\n"
        f"- **Slug:** `{slug}`\n"
        f"- **URL:** https://leetcode.com/problems/{slug}/\n\n"
        f"---\n\n"
        f"{body_md}\n"
    )
    stmt.write_text(statement_source, encoding="utf-8")
    sol.write_text(snippet.rstrip() + "\n", encoding="utf-8")

    save_state(
        {
            "question_id": str(q.get("questionId") or meta["question_id"]),
            "title_slug": str(q.get("titleSlug") or meta["title_slug"]),
            "lang": lang,
            "solution_file": str(sol.resolve()),
            # TODO: Persist optional `custom_data_input` path or override for `lc test --custom`.
            "sample_data_input": data_input,
        }
    )
    rprint(f"[green]Wrote[/green] {stmt} and {sol}. State: {state_path()}")
    open_lc_session(statement_md=stmt, solution=sol, editor_only=editor)
    rprint("Next: [bold]lc test[/bold] (sample cases) or [bold]lc submit[/bold] (full judge).")


def _ext_for_lang(lang: str) -> str:
    m = {
        "python3": "py",
        "python": "py",
        "cpp": "cpp",
        "java": "java",
        "javascript": "js",
        "typescript": "ts",
        "rust": "rs",
        "go": "go",
        "kotlin": "kt",
        "swift": "swift",
        "csharp": "cs",
        "ruby": "rb",
        "php": "php",
        "scala": "scala",
    }
    return m.get(lang.lower(), "txt")


@app.command("test")
def test_cmd() -> None:
    """Run your code against official sample testcases (same as \"Run\" on the site)."""
    # TODO: Flags `--stdin`, `--file`, or `.lc/custom_input.txt` for custom testcase data (LeetCode "Custom testcase").
    try:
        st = load_state()
    except FileNotFoundError as e:
        raise typer.BadParameter(str(e)) from e
    path = Path(st["solution_file"])
    lang = st["lang"]
    slug = st["title_slug"]
    qid = st["question_id"]
    code = path.read_text(encoding="utf-8")
    data_input = st.get("sample_data_input") or ""

    try:
        with make_client() as client:
            body = interpret_solution(
                client,
                slug=slug,
                question_id=qid,
                lang=lang,
                typed_code=code,
                data_input=data_input,
            )
            if body.get("error"):
                raise typer.BadParameter(str(body["error"]))
            iid = body.get("interpret_id")
            if not iid:
                raise RuntimeError(f"Unexpected interpret response: {body}")
            result = poll_check(client, iid)
    except RuntimeError as e:
        raise typer.BadParameter(str(e)) from e
    # TODO: Surface `interpret_expected_id` if we need side-by-side expected vs actual like the site.
    print_check_result(result, title="Sample tests")


@app.command()
def submit() -> None:
    """Submit the solution and print judge feedback."""
    try:
        st = load_state()
    except FileNotFoundError as e:
        raise typer.BadParameter(str(e)) from e
    path = Path(st["solution_file"])
    lang = st["lang"]
    slug = st["title_slug"]
    qid = st["question_id"]
    code = path.read_text(encoding="utf-8")

    try:
        with make_client() as client:
            body = submit_solution(
                client, slug=slug, question_id=qid, lang=lang, typed_code=code
            )
            if body.get("error"):
                raise typer.BadParameter(str(body["error"]))
            sid = body.get("submission_id")
            if not sid:
                raise RuntimeError(f"Unexpected submit response: {body}")
            result = poll_check(client, sid)
    except RuntimeError as e:
        raise typer.BadParameter(str(e)) from e
    print_check_result(result, title="Submission result")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
