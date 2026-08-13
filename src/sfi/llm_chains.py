"""Revision chains built from an externally authored edit script.

The chain experiment rested on one large assumption: the distribution of edit
classes (``chains.EDIT_WEIGHTS``) was chosen by the same author as the
generator that produced the documents being tested. Both ends belonged to one
head.

Here both the documents and the sequence of edits come from outside — from a
model that knows nothing about the addressing scheme or what will be measured.
But the edits arrive as **a list of operations, not as finished revisions**:
they are applied by this code, through the same functions the random generator
uses. Ground truth therefore stays exact by construction. What became external
is *what* gets edited and in what order, not where the fragments went.

Script format::

    {
      "contracts":    [{"id": "...", "type": "...", "paragraphs": ["..."]}],
      "edit_scripts": [{"contract_id": "...", "steps": [{"op": "edit", ...}]}]
    }

Indices in an external script need not be correct: the model does not track
the shift caused by insertions and deletions. Out-of-range indices are clamped
and inapplicable operations are skipped — both are counted and reported,
because that count measures how literally the script was executed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .chains import (
    Chain,
    Step,
    delete_at,
    edit_at,
    insert_at,
    merge_at,
    move_at,
    split_at,
)

#: Where the edit scripts shipped with this repository live.
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "data" / "edit_scripts"


@dataclass(frozen=True)
class Applied:
    """A chain built from an external script, plus how faithfully it ran."""

    identifier: str
    kind: str
    chain: Chain
    kinds: tuple[str, ...]
    clamped: int
    skipped: int

    @property
    def depth(self) -> int:
        return len(self.chain.steps)


def _clamp(value: int, low: int, high: int) -> tuple[int, bool]:
    bounded = max(low, min(value, high))
    return bounded, bounded != value


def apply_operation(items: list[str], operation: dict) -> tuple[Step | None, bool]:
    """Apply one operation of the script.

    Returns the step and whether an index had to be clamped. ``None`` instead
    of a step means the operation does not apply to this revision — a merge in
    a one-paragraph document, for instance.
    """
    kind = operation.get("op")
    size = len(items)
    if size == 0:
        return None, False

    if kind == "edit":
        position, clamped = _clamp(int(operation["target"]), 0, size - 1)
        return edit_at(items, position, str(operation["text"])), clamped

    if kind == "insert":
        position, clamped = _clamp(int(operation["position"]), 0, size)
        return insert_at(items, position, str(operation["text"])), clamped

    if kind == "delete":
        position, clamped = _clamp(int(operation["target"]), 0, size - 1)
        return delete_at(items, position), clamped

    if kind == "move":
        source, clamped_source = _clamp(int(operation["source"]), 0, size - 1)
        target, clamped_target = _clamp(int(operation["target"]), 0, size - 1)
        if source == target:
            return None, clamped_source or clamped_target
        return move_at(items, source, target), clamped_source or clamped_target

    if kind == "split":
        position, clamped = _clamp(int(operation["target"]), 0, size - 1)
        if len(items[position].split()) < 2:
            return None, clamped  # nothing to split
        return split_at(items, position), clamped

    if kind == "merge":
        if size < 2:
            return None, False
        position, clamped = _clamp(int(operation["target"]), 0, size - 2)
        return merge_at(items, position), clamped

    return None, False


def build_from_script(
    paragraphs: list[str], steps: list[dict], batch: int = 1
) -> tuple[Chain, list[str], int, int]:
    """Build a chain applying ``batch`` operations of the script per revision.

    ``batch=1`` means one operation per revision, as the script is written.
    Larger values are needed to compare against runs where several edits land
    in one revision: a lawyer revises a document in a batch for a negotiation
    round, not by saving after every comma.
    """
    chain = Chain(versions=[list(paragraphs)])
    kinds: list[str] = []
    clamped = skipped = 0

    for start in range(0, len(steps), batch):
        working = list(chain.versions[-1])
        combined: dict[int, int | None] = {index: index for index in range(len(working))}
        applied_kinds: list[str] = []

        for operation in steps[start : start + batch]:
            step, was_clamped = apply_operation(working, operation)
            clamped += was_clamped
            if step is None:
                skipped += 1
                continue
            applied_kinds.append(step.kind)
            # compose the maps produced within one revision
            combined = {
                index: (None if target is None else step.mapping.get(target))
                for index, target in combined.items()
            }
            working = step.objects

        if not applied_kinds:
            continue
        kinds.extend(applied_kinds)
        chain.versions.append(working)
        chain.steps.append(Step("+".join(applied_kinds), working, combined))

    return chain, kinds, clamped, skipped


def load_scripts(directory: Path | None = None, batch: int = 1) -> list[Applied]:
    """Read every script in the directory and apply it."""
    directory = directory or SCRIPTS_DIR
    if not directory.exists():
        return []

    applied: list[Applied] = []
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        contracts = {item["id"]: item for item in payload.get("contracts", [])}

        for script in payload.get("edit_scripts", []):
            contract = contracts.get(script["contract_id"])
            if contract is None:
                continue
            chain, kinds, clamped, skipped = build_from_script(
                list(contract["paragraphs"]), script.get("steps", []), batch
            )
            if not chain.steps:
                continue
            applied.append(
                Applied(
                    identifier=contract["id"],
                    kind=contract.get("type", "unknown"),
                    chain=chain,
                    kinds=tuple(kinds),
                    clamped=clamped,
                    skipped=skipped,
                )
            )
    return applied


def observed_distribution(applied: list[Applied]) -> dict[str, float]:
    """Which edit classes actually occurred in the external scripts."""
    counts: dict[str, int] = {}
    for item in applied:
        for kind in item.kinds:
            counts[kind] = counts.get(kind, 0) + 1
    total = sum(counts.values())
    if not total:
        return {}
    return {
        kind: value / total
        for kind, value in sorted(counts.items(), key=lambda pair: -pair[1])
    }
