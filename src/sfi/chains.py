"""Chains of document revisions with exact provenance tracking.

A single A→B pair cannot ask the question that matters most: **does error
accumulate**. An address can survive every individual edit and still drift away
over ten revisions.

Every edit operation returns not only the new revision but also a map
"position before → position after, or None". Composing those maps along the
chain gives exact ground truth for any pair of revisions — no heuristics, no
surrogate reference.

The distribution of edit classes (``EDIT_WEIGHTS``) is stated explicitly rather
than hidden in the code, so the experiment can be recomputed under a different
distribution. It is an assumption; ``llm_chains`` exists to test it against an
independently authored one.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .template_corpus import OPTIONAL, build_contract

#: Weights of edit classes at one step of a chain; normalised on use.
#: The overwhelming majority of edits reword individual paragraphs.
EDIT_WEIGHTS = {
    "edit": 46,       # reword a paragraph / change a figure
    "insert": 18,     # add a clause
    "delete": 12,     # drop a clause
    "split": 7,       # split a clause in two
    "merge": 7,       # merge two clauses
    "move": 5,        # move a clause to another section
    "reformat": 5,    # reformat the whole document
}

#: Substitutions used to reword a paragraph. Part of the dataset: the corpus
#: is Russian legal boilerplate.
REPLACEMENTS = (
    ("календарных", "рабочих"),
    ("банковских дней", "рабочих дней"),
    ("Поставщик", "Продавец"),
    ("десяти процентов", "пятнадцати процентов"),
    ("пеню", "неустойку"),
)


@dataclass
class Step:
    """One edit: the new revision, and where each fragment went."""

    kind: str
    objects: list[str]
    #: position in the previous revision → position in the new one, or None if gone
    mapping: dict[int, int | None]


@dataclass
class Chain:
    """A chain of revisions of one document."""

    versions: list[list[str]]
    steps: list[Step] = field(default_factory=list)

    def trace(self, position: int, from_version: int, to_version: int) -> int | None:
        """Where a fragment went between two revisions — true by construction."""
        current: int | None = position
        for step in self.steps[from_version:to_version]:
            if current is None:
                return None
            current = step.mapping.get(current)
        return current


# -- edit operations at a given position ------------------------------------
#
# All the "position before → position after" logic lives here. It *is* the
# ground truth of the experiment, so it exists in exactly one copy: both the
# random operations below and the external edit scripts in ``llm_chains`` call
# these same functions.


def edit_at(items: list[str], position: int, text: str) -> Step:
    updated = list(items)
    updated[position] = text
    return Step("edit", updated, {index: index for index in range(len(items))})


def insert_at(items: list[str], position: int, text: str) -> Step:
    updated = items[:position] + [text] + items[position:]
    mapping = {
        index: index if index < position else index + 1 for index in range(len(items))
    }
    return Step("insert", updated, mapping)


def delete_at(items: list[str], position: int) -> Step:
    updated = items[:position] + items[position + 1 :]
    mapping: dict[int, int | None] = {}
    for index in range(len(items)):
        if index == position:
            mapping[index] = None
        else:
            mapping[index] = index if index < position else index - 1
    return Step("delete", updated, mapping)


def split_at(items: list[str], position: int) -> Step:
    words = items[position].split()
    middle = len(words) // 2
    updated = (
        items[:position]
        + [" ".join(words[:middle]), " ".join(words[middle:])]
        + items[position + 1 :]
    )
    # the first half counts as the successor of a split fragment
    mapping = {
        index: index if index <= position else index + 1 for index in range(len(items))
    }
    return Step("split", updated, mapping)


def merge_at(items: list[str], position: int) -> Step:
    updated = (
        items[:position] + [items[position] + " " + items[position + 1]] + items[position + 2 :]
    )
    mapping: dict[int, int | None] = {}
    for index in range(len(items)):
        if index <= position:
            mapping[index] = index
        elif index == position + 1:
            mapping[index] = position  # both fragments are now one
        else:
            mapping[index] = index - 1
    return Step("merge", updated, mapping)


def move_at(items: list[str], source: int, target: int) -> Step:
    rest = items[:source] + items[source + 1 :]
    updated = rest[:target] + [items[source]] + rest[target:]

    mapping: dict[int, int | None] = {}
    for index in range(len(items)):
        if index == source:
            mapping[index] = target
            continue
        shifted = index if index < source else index - 1
        mapping[index] = shifted if shifted < target else shifted + 1
    return Step("move", updated, mapping)


# -- random choice of position ----------------------------------------------


def _edit(items: list[str], rng: random.Random) -> Step:
    position = rng.randrange(len(items))
    text = items[position]
    for old, new in REPLACEMENTS:
        if old in text:
            return edit_at(items, position, text.replace(old, new, 1))
    return edit_at(items, position, text + " Уточнено дополнительным соглашением.")


def _insert(items: list[str], rng: random.Random) -> Step:
    position = rng.randrange(len(items) + 1)
    addition = rng.choice(
        (
            OPTIONAL["quality"],
            OPTIONAL["arbitration"],
            "Стороны подтверждают наличие полномочий у подписантов настоящего договора.",
            "Настоящий пункт включён по соглашению сторон.",
        )
    )
    return insert_at(items, position, addition)


def _delete(items: list[str], rng: random.Random) -> Step:
    if len(items) <= 4:
        return _insert(items, rng)
    return delete_at(items, rng.randrange(len(items)))


def _split(items: list[str], rng: random.Random) -> Step:
    candidates = [index for index, item in enumerate(items) if len(item.split()) >= 8]
    if not candidates:
        return _edit(items, rng)
    return split_at(items, rng.choice(candidates))


def _merge(items: list[str], rng: random.Random) -> Step:
    if len(items) <= 4:
        return _edit(items, rng)
    return merge_at(items, rng.randrange(len(items) - 1))


def _move(items: list[str], rng: random.Random) -> Step:
    if len(items) <= 4:
        return _edit(items, rng)
    source = rng.randrange(len(items))
    return move_at(items, source, rng.randrange(len(items)))


def _reformat(items: list[str], rng: random.Random) -> Step:
    updated = [item.replace("\n", "\r\n") + "  " for item in items]
    return Step("reformat", updated, {index: index for index in range(len(items))})


OPERATIONS = {
    "edit": _edit,
    "insert": _insert,
    "delete": _delete,
    "split": _split,
    "merge": _merge,
    "move": _move,
    "reformat": _reformat,
}


# -- building a chain -------------------------------------------------------


def build_chain(
    contract: list[str], length: int, rng: random.Random, edits_per_step: tuple[int, int] = (1, 3)
) -> Chain:
    """One chain: ``length`` edits applied on top of the source document."""
    kinds = list(EDIT_WEIGHTS)
    weights = [EDIT_WEIGHTS[kind] for kind in kinds]

    chain = Chain(versions=[list(contract)])
    for _ in range(length):
        current = chain.versions[-1]
        combined: dict[int, int | None] = {index: index for index in range(len(current))}
        working = list(current)
        kinds_applied = []

        for _ in range(rng.randint(*edits_per_step)):
            kind = rng.choices(kinds, weights=weights, k=1)[0]
            step = OPERATIONS[kind](working, rng)
            kinds_applied.append(step.kind)
            # compose the maps produced within a single step
            combined = {
                index: (None if target is None else step.mapping.get(target))
                for index, target in combined.items()
            }
            working = step.objects

        chain.versions.append(working)
        chain.steps.append(Step("+".join(kinds_applied), working, combined))
    return chain


def build_chains(
    count: int = 20, length: int = 12, seed: int = 20260812
) -> list[Chain]:
    rng = random.Random(seed)
    chains = []
    for number in range(count):
        contract = list(build_contract(number + 1, rng).objects)
        chains.append(build_chain(contract, length, rng))
    return chains


def edit_distribution(chains: list[Chain]) -> dict[str, int]:
    """Which edits were actually applied — for the report."""
    counts: dict[str, int] = {}
    for chain in chains:
        for step in chain.steps:
            for kind in step.kind.split("+"):
                counts[kind] = counts.get(kind, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: -pair[1]))
