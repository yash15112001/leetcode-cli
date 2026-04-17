from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def _status_name(status_code: Any) -> str:
    # TODO: Complete status_code map from LeetCode docs / observed payloads.
    # LeetCode status codes (common)
    m = {
        10: "Accepted",
        11: "Wrong Answer",
        12: "Memory Limit Exceeded",
        13: "Output Limit Exceeded",
        14: "Time Limit Exceeded",
        15: "Runtime Error",
        20: "Compile Error",
    }
    try:
        return m.get(int(status_code), str(status_code))
    except (TypeError, ValueError):
        return str(status_code)


def print_check_result(result: dict[str, Any], *, title: str) -> None:
    # TODO: When `state` is missing or stuck PENDING, show hint to retry or open submission URL.
    state = result.get("state")
    status_msg = result.get("status_msg") or _status_name(result.get("status_code"))
    tbl = Table(title=title, show_header=False)
    tbl.add_column("Field", style="cyan")
    tbl.add_column("Value")
    tbl.add_row("State", str(state))
    tbl.add_row("Status", str(status_msg))
    if result.get("status_runtime"):
        tbl.add_row("Runtime", str(result["status_runtime"]))
    if result.get("status_memory"):
        tbl.add_row("Memory", str(result["status_memory"]))
    passed = result.get("total_correct")
    total = result.get("total_testcases")
    if passed is not None and total is not None:
        tbl.add_row("Tests", f"{passed} / {total}")
    for key in (
        "compile_error",
        "full_compile_error",
        "runtime_error",
        "full_runtime_error",
    ):
        val = result.get(key)
        if val:
            tbl.add_row(key, str(val)[:4000])
    if result.get("last_testcase"):
        tbl.add_row("Last testcase", str(result["last_testcase"])[:2000])
    if result.get("expected_output") is not None:
        tbl.add_row("Expected", str(result["expected_output"])[:2000])
    if result.get("code_output") is not None:
        co = result["code_output"]
        if isinstance(co, list):
            co = "\n".join(str(x) for x in co)
        tbl.add_row("Your output", str(co)[:2000])
    console.print(tbl)

    sid = result.get("submission_id")
    if sid:
        url = f"https://leetcode.com/submissions/detail/{sid}/"
        console.print(Panel.fit(f"[link={url}]{url}[/link]", title="Submission"))
