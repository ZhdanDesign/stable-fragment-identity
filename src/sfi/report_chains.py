"""Report for the revision-chain benchmark."""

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
    return "\n\n".join([_header(m), _drift(m), _paths(m), _survival(m), _verdict(m)]) + "\n"


def _header(m: dict) -> str:
    applied = m["edit_distribution_applied"]
    total = sum(applied.values())
    rows = "\n".join(
        f"| {kind} | {count} | {count / total:.1%} |" for kind, count in applied.items()
    )
    return f"""# Address transfer along chains of revisions

Everything measured before this was a pair of revisions, A→B. A chain asks the
question a pair cannot: **does error accumulate**. An address can survive every
individual edit and still drift away over ten revisions.

{m["chains"]} chains of {m["versions_per_chain"]} revisions,
{m["objects_in_first_version"]} fragments in the source document. Ground truth
comes from construction: every edit recorded where each fragment went, so the
reference is exact rather than heuristic.

Edits actually applied:

| Class of edit | Count | Share |
|---|---|---|
{rows}

The distribution is fixed by the experiment (weights in
`chains.EDIT_WEIGHTS`): the overwhelming majority of edits reword individual
paragraphs. **This is an assumption, not a measurement** — under a different
distribution the numbers move, which is exactly why the weights are a named
constant. See the external-script benchmark for an independent estimate of the
same distribution."""


def _drift(m: dict) -> str:
    blocks = []
    for name in ORDER:
        table = m["methods"][name]
        rows = "\n".join(
            f"| {depth} | {row['direct']['accuracy']:.3f} | {row['stepwise']['accuracy']:.3f} | "
            f"{row['direct']['answered']:.3f} | {row['truth_deleted_share']:.3f} |"
            for depth, row in sorted(table.items(), key=lambda pair: int(pair[0]))
        )
        blocks.append(
            f"""### {LABELS[name]}

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
{rows}"""
        )
    return "## Drift with the depth of the chain\n\n" + "\n\n".join(blocks)


def _paths(m: dict) -> str:
    rows = []
    for name in ORDER:
        table = m["methods"][name]
        cells = [
            f"{table[depth]['paths_disagree']:.3f}" if depth in table else "—"
            for depth in map(str, m["depths"])
        ]
        rows.append(f"| {LABELS[name]} | " + " | ".join(cells) + " |")
    header = " | ".join(str(depth) for depth in m["depths"])
    return f"""## Stepwise transfer against direct

Share of cases where the two routes gave **different** answers. This is
accumulated error in its purest form: were the transfer exact, the routes would
always agree.

| Method | {header} |
|---|{"---|" * len(m["depths"])}
{chr(10).join(rows)}"""


def _survival(m: dict) -> str:
    rows = "\n".join(
        f"| {depth} | {row['objects_still_alive']} | {row['address_resolved']:.3f} | "
        f"{row['address_correct']:.3f} |"
        for depth, row in sorted(m["survival"].items(), key=lambda pair: int(pair[0]))
    )
    return f"""## Address survival (combined)

Only fragments that **still exist** at that depth — there is nothing to expect
from the address of a deleted fragment.

| Depth | Fragments alive | Address resolved | Address correct |
|---|---|---|---|
{rows}"""


def _verdict(m: dict) -> str:
    combined = m["methods"]["combined"]
    depths = sorted(combined, key=lambda key: int(key))
    last = combined[depths[-1]]
    survival = m["survival"]
    last_survival = survival[sorted(survival, key=lambda key: int(key))[-1]]

    rows = [
        f"| {LABELS[name]} | {m['methods'][name][depths[0]]['direct']['accuracy']:.3f} | "
        f"{m['methods'][name][depths[-1]]['direct']['accuracy']:.3f} | "
        f"{m['methods'][name][depths[-1]]['paths_disagree']:.3f} |"
        for name in ORDER
    ]

    gap = last["stepwise"]["accuracy"] - last["direct"]["accuracy"]

    return f"""## Conclusion

| Method | Accuracy at depth 1 | Accuracy at depth {depths[-1]} (direct) | Routes disagree |
|---|---|---|---|
{chr(10).join(rows)}

### The main result: an address must be carried forward, not jumped

This is what a pair of revisions could not show.

| Depth | Direct A→Z | Stepwise A→B→…→Z | Gap |
|---|---|---|---|
{chr(10).join(
    f"| {depth} | {combined[depth]['direct']['accuracy']:.3f} | "
    f"{combined[depth]['stepwise']['accuracy']:.3f} | "
    f"{combined[depth]['stepwise']['accuracy'] - combined[depth]['direct']['accuracy']:+.3f} |"
    for depth in depths
)}

Transferring directly across {depths[-1]} revisions gives
{last["direct"]["accuracy"]:.3f}; carrying the address revision by revision
gives {last["stepwise"]["accuracy"]:.3f}. The gap of {gap:+.2f} grows with
depth: at one step the routes coincide, by {depths[-1]} revisions they disagree
on {last["paths_disagree"]:.1%} of cases.

The reason follows from how the address is built. It rests on the neighbours
and on its own fingerprint, and across a dozen revisions both change several
times. Stepwise transfer sees each change separately — each one small — while
direct transfer sees only the cumulative result, in which nothing of the
original context may remain.

**Practical consequence: the address must be updated as each new revision
arrives, rather than jumped from an old revision to the current one.**

### Survival

Among fragments that reach the last revision, the address resolves in
{last_survival["address_resolved"]:.1%} of cases and is correct in
{last_survival["address_correct"]:.1%}. Carried stepwise, the address stays
usable along the whole chain, not only near its start.

### What this does not show

The edit distribution is fixed by construction rather than measured on real
documents; a different distribution moves the numbers. The chains were built
from one template, so "the fragment was deleted" occurs in
{last["truth_deleted_share"]:.0%} of cases by the last revision — on more
aggressively edited data that share will be higher, and with it the importance
of correct refusals."""
