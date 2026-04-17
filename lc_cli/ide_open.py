"""Open statement.md and solution in Cursor/VS Code (or $EDITOR for solution only)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import typer
from rich import print as rprint


def _resolve_ide_bin() -> str | None:
    """Pick Cursor/VS Code binary from LC_IDE or PATH."""
    mode = (os.environ.get("LC_IDE") or "auto").strip().lower()
    if mode == "editor":
        return None
    if mode == "cursor":
        return shutil.which("cursor") or shutil.which("code")
    if mode == "code":
        return shutil.which("code") or shutil.which("cursor")
    for name in ("cursor", "code"):
        p = shutil.which(name)
        if p:
            return p
    return None


def open_lc_session(
    *,
    statement_md: Path,
    solution: Path,
    editor_only: bool,
) -> None:
    # TODO: Windows / WSL: resolve `cursor`/`code` paths; optional `BROWSER` open for statement only.
    """
    Open ``statement.md`` and ``solution`` in Cursor/VS Code (reuse window).
    Put ``statement`` first and ``solution`` last so the solution tab usually gets focus;
    drag tabs to split side by side in the editor.

    ``LC_IDE=editor`` or ``--editor``: only ``$EDITOR`` on the solution file.
    """
    solution = solution.resolve()
    statement_md = statement_md.resolve()
    ide = _resolve_ide_bin()

    if editor_only or ide is None:
        editor = os.environ.get("EDITOR") or os.environ.get("VISUAL")
        if not editor:
            raise typer.BadParameter(
                "No Cursor/VS Code on PATH and EDITOR/VISUAL is unset. "
                "Install the Cursor CLI, or set EDITOR."
            )
        subprocess.run([editor, str(solution)], check=False)
        rprint(
            "[dim]Tip:[/dim] put [bold]cursor[/bold] or [bold]code[/bold] on PATH "
            "to open both statement and solution in the GUI."
        )
        return

    subprocess.Popen(
        [ide, "-r", str(statement_md), str(solution)],
        start_new_session=True,
    )
    rprint(
        f"[green]Opened[/green] {statement_md.name} and {solution.name} in [bold]{os.path.basename(ide)}[/bold]. "
        f"[dim]Split: drag a tab to the side. Preview: Markdown: Open Preview to the Side on the .md tab (e.g. Cmd+K V).[/dim]"
    )
