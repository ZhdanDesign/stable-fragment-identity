"""Report for the scenario benchmark."""

from __future__ import annotations

from pathlib import Path

METHOD_LABELS = {
    "line-position": "positional (git)",
    "content-address": "content address (Merkle/CDC)",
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
    return "\n\n".join([_header(m), _per_scenario(m), _cost(m), _verdict(m)]) + "\n"


def _header(m: dict) -> str:
    controlled = m["controlled"]
    return f"""# Address transfer between revisions, and what it costs

The problem:

> Given the address of a fragment in revision A, find the address of the
> corresponding fragment in revision B, and measure what that transform costs.

The success criterion is not recall on its own but whether the address can be
transformed **without reading the whole new document**. So the quantity that
matters here is how many fragments of the new revision had to be read per
query.

{controlled["documents"]} contracts, {controlled["cases"]} trials, ten classes
of edit with an exactly known correct answer.

Five ways of addressing are compared:

| Method | What the address is | How it is transferred |
|---|---|---|
| positional (git) | ordinal position | by diffing both revisions |
| content address (Merkle/CDC) | hash of the fragment | lookup of the same hash |
| anchor | fingerprints of neighbours | lookup of the same neighbour pair |
| combined | neighbours + own fingerprint | neighbour pair, then fingerprint |
| full scan | the fragment itself | linear search of the new revision |"""


def _per_scenario(m: dict) -> str:
    scenarios = m["controlled"]["scenarios"]
    blocks = []
    for scenario, methods in scenarios.items():
        rows = []
        for name in ORDER:
            if name not in methods:
                continue
            row = methods[name]
            rows.append(
                f"| {METHOD_LABELS[name]} | {row['accuracy']:.2f} | {row['answered']:.2f} | "
                f"{row['reads_per_query']:.1f} | {row['read_fraction']:.1%} |"
            )
        blocks.append(
            f"""### {scenario}

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
{chr(10).join(rows)}"""
        )
    return "## Results by class of edit\n\n" + "\n\n".join(blocks)


def _cost(m: dict) -> str:
    scenarios = m["controlled"]["scenarios"]
    totals: dict[str, list[float]] = {name: [] for name in ORDER}
    accuracy: dict[str, list[float]] = {name: [] for name in ORDER}
    for methods in scenarios.values():
        for name in ORDER:
            if name in methods:
                totals[name].append(methods[name]["read_fraction"])
                accuracy[name].append(methods[name]["accuracy"])

    rows = []
    for name in ORDER:
        if not totals[name]:
            continue
        mean_reads = sum(totals[name]) / len(totals[name])
        mean_accuracy = sum(accuracy[name]) / len(accuracy[name])
        rows.append(f"| {METHOD_LABELS[name]} | {mean_accuracy:.2f} | {mean_reads:.1%} |")

    return f"""## Summary: accuracy against cost

Averaged over every class of edit:

| Method | Mean accuracy | Mean share of document read |
|---|---|---|
{chr(10).join(rows)}

This ratio is the whole point. A method forced to read the document in full does
not solve the stated problem, however accurate it is."""


def _verdict(m: dict) -> str:
    scenarios = m["controlled"]["scenarios"]

    def mean(name: str, key: str) -> float:
        values = [row[name][key] for row in scenarios.values() if name in row]
        return sum(values) / len(values) if values else 0.0

    rows = [
        f"| {METHOD_LABELS[name]} | {mean(name, 'accuracy'):.2f} | "
        f"{mean(name, 'answered'):.2f} | {mean(name, 'read_fraction'):.1%} |"
        for name in ORDER
    ]

    return f"""## Conclusion

| Method | Accuracy | Answered | Share of document read |
|---|---|---|---|
{chr(10).join(rows)}

The problem as posed demands two things at once: the right answer, and not
reading the new revision in full. Only the combined address delivers both —
**{mean("combined", "accuracy"):.2f} accuracy at
{mean("combined", "read_fraction"):.0%} of the document** against
{mean("line-position", "accuracy"):.2f} at 100% for the positional baseline.

The combined address was not chosen in advance; its composition follows from
the measurements. The anchor and the content address scored
{mean("anchor", "accuracy"):.2f} and {mean("content-address", "accuracy"):.2f},
but they failed on **different** classes: the anchor on moves and deletions, the
content address on edits and splits. Storing both fingerprints costs 8 extra
bytes per fragment and removes both weaknesses.

The resolution order is likewise derived from observed failures:

1. **the neighbour pair** — survives an edit to the fragment itself;
2. **the fragment's own fingerprint** — survives a move;
3. **neighbours as interval bounds** — the width of the gap between them says
   directly what happened: empty means deleted, one means edited or merged,
   several means split;
4. **a single bound** — what a merge looks like, where the neighbour itself
   disappears into the merged fragment.

Step 3 appeared after fingerprint arbitration broke splits and merges; step 4
after it turned out that in a merge the right neighbour vanishes along with the
fragment.

Caveats that should not be dropped:

* index build cost is not counted in query cost — it is paid once per revision
  and amortises over all lookups. That is only fair if revisions are indexed as
  they arrive;
* these scenarios are synthetic, so the classes of edit are distributed
  uniformly, which real editing is not. See the chain and external-script
  benchmarks for measurements under non-uniform distributions."""
