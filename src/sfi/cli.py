"""Command line entry points for the benchmarks.

Every command writes a Markdown report and a JSON metrics file into
``results/`` (override with the ``SFI_RESULTS`` environment variable).
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer(
    add_completion=False,
    help="Stable fragment identity across document revisions.",
)


def _echo(paths: dict[str, Path]) -> None:
    typer.echo(f"\nReport:  {paths['report']}")
    typer.echo(f"Metrics: {paths['metrics']}")


@app.command("scenarios")
def scenarios() -> None:
    """Ten classes of edit, exact ground truth, all five methods."""
    from .benchmark import run_benchmark

    _echo(run_benchmark())


@app.command("chains")
def chains(
    count: Annotated[int, typer.Option(help="How many revision chains to build.")] = 20,
    length: Annotated[int, typer.Option(help="Revisions per chain.")] = 12,
) -> None:
    """Carry an address along a chain of revisions and watch it drift.

    Compares carrying the address revision by revision against transferring it
    across the whole history in one jump.
    """
    from .chain_benchmark import run

    _echo(run(chains_count=count, length=length))


@app.command("external")
def external(
    scripts: Annotated[
        str, typer.Option(help="Directory of edit scripts (default: data/edit_scripts).")
    ] = "",
) -> None:
    """Contracts and edit scripts written by an outside model.

    The scripts contain operations rather than finished revisions, so they are
    applied by this code and ground truth stays exact.
    """
    from .llm_benchmark import run

    try:
        _echo(run(scripts_dir=Path(scripts) if scripts else None))
    except RuntimeError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error


@app.command("sizing")
def sizing() -> None:
    """How small the fingerprint can get, and what canonicalisation costs."""
    from .sizing import run

    _echo(run())


@app.command("stress")
def stress() -> None:
    """Distinguishability on a corpus where most paragraphs are shared."""
    from .stress import run

    _echo(run())


if __name__ == "__main__":  # pragma: no cover
    app()
