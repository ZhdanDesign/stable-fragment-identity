"""Ten classes of edit with exactly known ground truth.

Each scenario takes a document, picks a fragment to address, and produces a new
revision such that the correct answer is known **by construction** rather than
inferred by a heuristic. That is the point: a reference obtained by agreement
between methods can only measure consensus, not correctness.

The corpus itself is in Russian; the inserted filler text is part of the data,
not of the code.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

FILLER = "Стороны подтверждают, что настоящее положение согласовано."


@dataclass(frozen=True)
class Case:
    """One trial: document before, document after, what we address, where it went."""

    scenario: str
    before: list[str]
    after: list[str]
    target: int
    #: correct index in the new revision, or None if the fragment should be gone
    expected: int | None


def objects_of(text: str) -> list[str]:
    return [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]


# -- scenarios --------------------------------------------------------------


def text_edit(items: list[str], target: int, rng: random.Random) -> Case:
    """The addressed fragment itself is reworded."""
    after = list(items)
    after[target] = after[target].replace("процента", "процентов", 1)
    if after[target] == items[target]:
        after[target] = after[target] + " Изменено."
    return Case("edit the fragment", items, after, target, target)


def insert_before(items: list[str], target: int, rng: random.Random) -> Case:
    after = items[:target] + [FILLER] + items[target:]
    return Case("insert before", items, after, target, target + 1)


def delete_before(items: list[str], target: int, rng: random.Random) -> Case:
    if target == 0:
        return insert_before(items, target, rng)
    after = items[: target - 1] + items[target:]
    return Case("delete before", items, after, target, target - 1)


def move_object(items: list[str], target: int, rng: random.Random) -> Case:
    """The addressed fragment is moved elsewhere in the document."""
    rest = items[:target] + items[target + 1 :]
    destination = rng.randrange(len(rest))
    after = rest[:destination] + [items[target]] + rest[destination:]
    return Case("move the fragment", items, after, target, destination)


def reformat(items: list[str], target: int, rng: random.Random) -> Case:
    """Formatting churn: trailing spaces, doubled indentation, CRLF."""
    after = [line + "  " for line in items]
    after = [item.replace("\n", "\r\n") for item in after]
    return Case("reformat", items, after, target, target)


def neighbor_edit(items: list[str], target: int, rng: random.Random) -> Case:
    """A neighbour changes; the fragment itself is untouched."""
    after = list(items)
    neighbour = target + 1 if target + 1 < len(items) else target - 1
    after[neighbour] = after[neighbour] + " Дополнено."
    return Case("edit a neighbour", items, after, target, target)


def multiple_edits(items: list[str], target: int, rng: random.Random) -> Case:
    """Several simultaneous changes in different places."""
    after = list(items)
    positions = rng.sample(range(len(items)), min(4, len(items)))
    for position in positions:
        if position == target:
            continue
        after[position] = after[position] + " Уточнено."
    inserted = rng.randrange(len(after))
    after = after[:inserted] + [FILLER] + after[inserted:]
    expected = target + (1 if inserted <= target else 0)
    return Case("several edits at once", items, after, target, expected)


def delete_object(items: list[str], target: int, rng: random.Random) -> Case:
    """The addressed fragment is deleted — the correct answer is "it is gone"."""
    after = items[:target] + items[target + 1 :]
    return Case("delete the fragment", items, after, target, None)


def split_object(items: list[str], target: int, rng: random.Random) -> Case:
    """The fragment is split in two. The first half counts as the successor."""
    text = items[target]
    words = text.split()
    if len(words) < 6:
        return text_edit(items, target, rng)
    middle = len(words) // 2
    first, second = " ".join(words[:middle]), " ".join(words[middle:])
    after = items[:target] + [first, second] + items[target + 1 :]
    return Case("split the fragment", items, after, target, target)


def merge_objects(items: list[str], target: int, rng: random.Random) -> Case:
    """The fragment is merged with the one after it."""
    if target + 1 >= len(items):
        return split_object(items, target, rng)
    merged = items[target] + " " + items[target + 1]
    after = items[:target] + [merged] + items[target + 2 :]
    return Case("merge fragments", items, after, target, target)


SCENARIOS = (
    text_edit,
    insert_before,
    delete_before,
    move_object,
    reformat,
    neighbor_edit,
    multiple_edits,
    delete_object,
    split_object,
    merge_objects,
)
