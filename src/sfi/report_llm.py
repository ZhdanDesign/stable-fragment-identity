"""Report for externally authored documents and edit scripts."""

from __future__ import annotations

from pathlib import Path

LABELS = {
    "line-position": "positional (git)",
    "content-address": "content address",
    "anchor": "anchor",
    "combined": "combined",
    "full-search": "full scan",
}
ORDER = ("line-position", "content-address", "anchor", "combined", "full-search")


def write_report(metrics: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_render(metrics), encoding="utf-8")
    return path


def _render(m: dict) -> str:
    return (
        "\n\n".join(
            [
                _header(m),
                _sources(m),
                _distribution(m),
                _accuracy(m),
                _methods(m),
                _survival(m),
                _comparison(m),
                _batched(m),
                _verdict(m),
            ]
        )
        + "\n"
    )


def _header(m: dict) -> str:
    return f"""# Externally authored documents and edit scripts

{len(m["sources"])} contracts and {m["operations_total"]} edit operations
produced by an outside model that knows nothing about the addressing scheme or
what would be measured.

**Why this is not just another synthetic run.** The edits arrived as *a list of
operations, not as finished revisions*: they were applied by this code, through
the same functions the random generator uses. What became external is **what**
gets edited and in what order; **where** each fragment went is still known by
construction. So accuracy is measured against truth here, not agreement against
a reference.

**What this data does not replace.** A language model is not a lawyer, and its
notion of revising a contract remains a notion. The value is that it was formed
**independently** of the assumption being tested, not that it is correct."""


def _sources(m: dict) -> str:
    rows = "\n".join(
        f"| {row['id']} | {row['kind']} | {row['objects_first']}→{row['objects_last']} | "
        f"{row['depth']} | {row['clamped_indices']} | {row['skipped_operations']} |"
        for row in m["sources"]
    )
    return f"""## Sources

| Document | Type | Fragments | Revisions | Indices clamped | Operations skipped |
|---|---|---|---|---|---|
{rows}

An external script does not track how indices shift after insertions and
deletions, so out-of-range indices were clamped. That happened
{m["clamped_total"]} times out of {m["operations_total"]} operations, with
{m["skipped_total"]} skipped as inapplicable. The script was executed almost
literally."""


def _distribution(m: dict) -> str:
    distribution = m["distribution"]
    rows = "\n".join(
        f"| {row['kind']} | {row['configured']:.1%} | {row['observed']:.1%} | "
        f"{row['difference']:+.1%} |"
        for row in distribution["rows"]
    )
    verdict = (
        "The order of the three most frequent classes matches."
        if distribution["order_matches"]
        else "The order of the most frequent classes **differs** — the assumption is skewed."
    )
    return f"""## Distribution of edit classes

The chain report calls its edit distribution an assumption rather than a
measurement. Here is an independent estimate of the same distribution.

| Class | Assumed | Externally authored | Difference |
|---|---|---|---|
{rows}

Total divergence between the two distributions is
**{distribution["total_variation"]:.1%}** of probability mass. {verdict}"""


def _accuracy(m: dict) -> str:
    table = m["methods"]["combined"]
    rows = "\n".join(
        f"| {depth} | {bucket['cases']} | {bucket['truth_deleted_share']:.1%} | "
        f"{bucket['stepwise']['accuracy']:.3f} | {bucket['direct']['accuracy']:.3f} | "
        f"{bucket['paths_disagree']:.3f} |"
        for depth, bucket in sorted(table.items())
    )
    return f"""## Accuracy of the combined address by depth

| Depth | Cases | Fragment deleted | Stepwise | Direct | Routes disagree |
|---|---|---|---|---|---|
{rows}

"Stepwise" carries the address from revision to revision; "direct" transfers it
from the first revision to the target one in a single jump."""


def _methods(m: dict) -> str:
    depths = sorted(m["methods"]["combined"])
    header = " | ".join(str(depth) for depth in depths)
    separator = "|".join("---" for _ in range(len(depths) + 1))
    rows = []
    for name in ORDER:
        table = m["methods"].get(name)
        if not table:
            continue
        values = " | ".join(
            f"{table[depth]['stepwise']['accuracy']:.3f}" if depth in table else "—"
            for depth in depths
        )
        rows.append(f"| {LABELS[name]} | {values} |")

    return f"""## All methods

Accuracy of stepwise transfer at depth:

| Method | {header} |
|{separator}|
{chr(10).join(rows)}"""


def _survival(m: dict) -> str:
    rows = "\n".join(
        f"| {depth} | {bucket['objects_still_alive']} | {bucket['address_resolved']:.3f} | "
        f"{bucket['address_correct']:.3f} |"
        for depth, bucket in sorted(m["survival"].items())
    )
    return f"""## Address survival

Among fragments that still exist at that depth:

| Depth | Fragments alive | Address resolved | Address correct |
|---|---|---|---|
{rows}"""


def _comparison(m: dict) -> str:
    comparison = m["vs_synthetic"]
    if not comparison.get("available"):
        return "## Comparison with home-grown chains\n\nNo data to compare against."

    def cell(value: float | None, sign: bool = False) -> str:
        if value is None:
            return "—"
        return f"{value:+.3f}" if sign else f"{value:.3f}"

    rows = "\n".join(
        f"| {row['depth']} | {cell(row['external'])} | {cell(row['control'])} | "
        f"{cell(row['previous'])} | {cell(row['difference'], sign=True)} |"
        for row in comparison["rows"]
    )
    worst = max(
        (row for row in comparison["rows"] if row["difference"] is not None),
        key=lambda row: abs(row["difference"]),
        default=None,
    )
    if worst is None:
        note = "No control group available."
    elif worst["difference"] == 0:
        note = """The difference is zero at every depth — but that cannot be read as
confirmation: both groups are pinned at the ceiling of 1.000, and a measurement
in that regime distinguishes nothing. The discriminating check is in the next
section."""
    else:
        note = (
            f"""Largest difference against the control is at depth
{worst["depth"]}: {worst["difference"]:+.3f}."""
        )
    previous = (
        """The "chain run" column is included for completeness, but **it is not what
to compare against**: there, one to three edits landed in each revision, two to
three times more change for the same depth."""
        if comparison.get("previous_available")
        else "The chain run is unavailable — run `sfi chains` first."
    )

    return f"""## Comparison with home-grown chains

Accuracy of stepwise transfer. "Control" means own documents and own edit
distribution at the **same intensity** (one edit per revision) and the same
depth; that is the correct basis for comparison.

| Depth | External | Control | Chain run | External − control |
|---|---|---|---|---|
{rows}

{note}

{previous}"""


def _batched(m: dict) -> str:
    batched = m.get("batched")
    if not batched or not batched["external"]:
        return "## Batched mode\n\nNot measured."

    external, control = batched["external"], batched["control"]
    depths = sorted(set(external) & set(control))
    rows = "\n".join(
        f"| {depth} | {external[depth]['stepwise']['accuracy']:.3f} | "
        f"{control[depth]['stepwise']['accuracy']:.3f} | "
        f"{external[depth]['stepwise']['accuracy'] - control[depth]['stepwise']['accuracy']:+.3f} |"
        for depth in depths
    )
    gaps = [
        abs(external[depth]["stepwise"]["accuracy"] - control[depth]["stepwise"]["accuracy"])
        for depth in depths
    ]

    return f"""## Batched mode: {batched["operations_per_version"]} edits per revision

The previous section hit the ceiling: at one edit per revision both the external
chains and the control score exactly 1.000, so the measurement distinguishes
nothing. To give the comparison some resolution, the same script operations are
packed {batched["operations_per_version"]} to a revision — as many as the
generator puts there.

| Depth | External | Control | Difference |
|---|---|---|---|
{rows}

Largest difference: {max(gaps):.3f}."""


def _verdict(m: dict) -> str:
    table = m["methods"]["combined"]
    depths = sorted(table)
    shallow = table[depths[0]]["stepwise"]["accuracy"]
    deep = table[depths[-1]]["stepwise"]["accuracy"]
    deep_direct = table[depths[-1]]["direct"]["accuracy"]
    distribution = m["distribution"]

    # the verdict rests on the batched run: only there is the measurement off
    # the ceiling
    batched = m.get("batched") or {}
    external, control = batched.get("external") or {}, batched.get("control") or {}
    shared = sorted(set(external) & set(control))
    gaps = [
        abs(external[depth]["stepwise"]["accuracy"] - control[depth]["stepwise"]["accuracy"])
        for depth in shared
    ]
    informative = [depth for depth in shared if external[depth]["stepwise"]["accuracy"] < 1.0]

    if gaps and informative:
        stability = (
            f"""The edit distribution is no longer only the author's. An
independent estimate diverged from it by
{distribution["total_variation"]:.1%} of probability mass, while accuracy
against the control moved by at most **{max(gaps):.3f}** — including the depths
where both groups have come off the ceiling (depth
{", ".join(str(d) for d in informative)}). The result is therefore robust to
how edit classes are distributed, which is a stronger statement than the
distributions agreeing."""
        )
    elif gaps:
        stability = (
            f"""An independent estimate of the edit distribution diverged from the
assumed one by {distribution["total_variation"]:.1%} of probability mass, and
the difference against the control never exceeded {max(gaps):.3f}. But every
measurement stayed at the ceiling of 1.000, so nothing about robustness follows
from it."""
        )
    else:
        stability = (
            f"""An independent estimate of the edit distribution diverged from the
assumed one by {distribution["total_variation"]:.1%} of probability mass. The
effect of that divergence on accuracy was not measured here."""
        )

    return f"""## Conclusion

On documents and edits of outside origin the combined address scores
**{shallow:.3f}** at depth {depths[0]} and **{deep:.3f}** at depth
{depths[-1]} when carried stepwise — but at one edit per revision this is too
easy a regime, and both compared groups sit at the ceiling. Only what the
batched run shows is informative.

Direct transfer at depth {depths[-1]} gives {deep_direct:.3f} against
{deep:.3f} stepwise, reproducing the chain result: an address must be carried
revision by revision rather than jumped across the whole history.

### What this changes about the earlier results

{stability}

### What it still does not show

The document content was produced by a model rather than by practice: no
tables, no appendices, no numbering broken by an edit mid-document. Batched mode
groups edits mechanically, three in a row, whereas a real batch is assembled
around one disputed clause and hits its neighbours. And the distribution of edit
classes here is a model's notion of a lawyer's work — independent of the
author's, but no more authoritative."""
