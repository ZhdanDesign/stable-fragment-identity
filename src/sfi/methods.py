"""Five ways to address a fragment and carry that address into a new revision.

The problem, stated precisely:

    given the address of a fragment in revision A, and revision B of the same
    document, find the address of the corresponding fragment in B — and
    **measure what that transform costs**.

The success criterion is not recall on its own. It is whether the address can
be transformed **without reading the whole new document**. So every method
shares one interface and one counter: how many fragments of revision B had to
be read in order to answer.

Cost accounting is deliberately uniform:

* building the index of revision B is counted separately (``reads_to_build``)
  — it happens once per revision and amortises over all queries;
* query cost (``reads``) is what each individual address transform spends.

A method that needs the entire document in order to answer will show that in
``reads``, and no phrasing of the result can hide it.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Protocol

from .canonical import canonical_text

START, END = "\x00START", "\x00END"


def digest(text: str, normalize: bool = True) -> str:
    key = canonical_text(text) if normalize else text
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


@dataclass
class Answer:
    """The result of transforming one address."""

    #: index of the fragment in revision B, or None meaning "I don't know"
    position: int | None
    #: how many fragments of revision B were read to produce this answer
    reads: int
    #: how sure the method is: exact | probable | refused
    confidence: str = "exact"


@dataclass
class Index:
    """A precomputed representation of revision B."""

    reads_to_build: int
    payload: object
    bytes_stored: int = 0


class Method(Protocol):
    name: str

    def build(self, objects: list[str]) -> Index: ...
    def coordinate(self, objects: list[str], position: int) -> object: ...
    def transform(self, coordinate: object, index: Index) -> Answer: ...


# -- 1. Positional address (git / line position) ----------------------------


@dataclass
class LinePosition:
    """Address = ordinal position; the transform goes through a diff.

    This is the "what git does" baseline: to learn where a line moved you must
    build a diff, and to build a diff you must read both revisions in full.
    Query cost therefore equals the size of the new revision — that is a
    property of the approach, not a flaw in this implementation.
    """

    name: str = "line-position"

    def build(self, objects: list[str]) -> Index:
        # git keeps no persistent index — the revision simply sits on disk
        return Index(reads_to_build=0, payload=objects, bytes_stored=0)

    def coordinate(self, objects: list[str], position: int) -> object:
        return {"position": position, "source": objects}

    def transform(self, coordinate: object, index: Index) -> Answer:
        after: list[str] = index.payload  # type: ignore[assignment]
        before: list[str] = coordinate["source"]  # type: ignore[index]
        position: int = coordinate["position"]  # type: ignore[index]

        matcher = SequenceMatcher(a=before, b=after, autojunk=False)
        # reading the whole new revision: a diff cannot be built otherwise
        reads = len(after)

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if i1 <= position < i2:
                if tag == "equal":
                    return Answer(j1 + (position - i1), reads, "exact")
                if tag == "replace":
                    offset = position - i1
                    if j1 + offset < j2:
                        return Answer(j1 + offset, reads, "probable")
                    return Answer(None, reads, "refused")
                return Answer(None, reads, "refused")  # delete
        return Answer(None, reads, "refused")


# -- 2. Content address (Merkle / CDC) --------------------------------------


@dataclass
class ContentAddress:
    """Address = hash of the fragment; the transform is a lookup of that hash.

    This is how Merkle trees and content-defined chunking address data. Queries
    are cheap — a single lookup — but the approach cannot answer once the
    fragment's content changes: new content has a new address.
    """

    name: str = "content-address"
    normalize: bool = True

    def build(self, objects: list[str]) -> Index:
        table: dict[str, list[int]] = defaultdict(list)
        for position, item in enumerate(objects):
            table[digest(item, self.normalize)].append(position)
        return Index(
            reads_to_build=len(objects),
            payload=table,
            bytes_stored=len(objects) * 12,
        )

    def coordinate(self, objects: list[str], position: int) -> object:
        return digest(objects[position], self.normalize)

    def transform(self, coordinate: object, index: Index) -> Answer:
        table: dict[str, list[int]] = index.payload  # type: ignore[assignment]
        hits = table.get(coordinate, [])  # type: ignore[arg-type]
        if len(hits) == 1:
            return Answer(hits[0], 1, "exact")
        if len(hits) > 1:
            return Answer(None, 1, "refused")  # ambiguous
        return Answer(None, 1, "refused")  # content changed


# -- 3. Anchor address ------------------------------------------------------


@dataclass
class Anchor:
    """Address = fingerprints of the neighbours: (left, right).

    It addresses the surroundings rather than the fragment itself, so it
    survives an edit to the fragment. When the two-sided pair fails it falls
    back to one-sided lookups, at reduced confidence.

    This is essentially the classic quote-with-context anchor used by text
    annotation systems, with whole-fragment hashes standing in for prefix and
    suffix text.
    """

    name: str = "anchor"
    normalize: bool = True
    use_fallback: bool = True

    def _keys(self, objects: list[str]) -> list[str]:
        return [digest(item, self.normalize) for item in objects]

    def build(self, objects: list[str]) -> Index:
        keys = self._keys(objects)
        padded = [START, *keys, END]
        both: dict[tuple[str, str], list[int]] = defaultdict(list)
        left: dict[str, list[int]] = defaultdict(list)
        right: dict[str, list[int]] = defaultdict(list)
        for position in range(len(objects)):
            both[(padded[position], padded[position + 2])].append(position)
            left[padded[position]].append(position)
            right[padded[position + 2]].append(position)
        return Index(
            reads_to_build=len(objects),
            payload=(both, left, right),
            bytes_stored=len(objects) * 24,
        )

    def coordinate(self, objects: list[str], position: int) -> object:
        keys = self._keys(objects)
        padded = [START, *keys, END]
        return (padded[position], padded[position + 2])

    def transform(self, coordinate: object, index: Index) -> Answer:
        both, left, right = index.payload  # type: ignore[misc]
        left_key, right_key = coordinate  # type: ignore[misc]

        hits = both.get((left_key, right_key), [])
        if len(hits) == 1:
            return Answer(hits[0], 1, "exact")
        if len(hits) > 1:
            return Answer(None, 1, "refused")

        if not self.use_fallback:
            return Answer(None, 1, "refused")

        for table, key in ((left, left_key), (right, right_key)):
            side = table.get(key, [])
            if len(side) == 1:
                return Answer(side[0], 2, "probable")
        return Answer(None, 3, "refused")


# -- 4. Cost floor: full search ---------------------------------------------


@dataclass
class FullSearch:
    """Naive baseline: scan for the most similar fragment.

    Present as a reference point for cost — it always reads the whole document.
    """

    name: str = "full-search"

    def build(self, objects: list[str]) -> Index:
        return Index(reads_to_build=0, payload=objects, bytes_stored=0)

    def coordinate(self, objects: list[str], position: int) -> object:
        return objects[position]

    def transform(self, coordinate: object, index: Index) -> Answer:
        after: list[str] = index.payload  # type: ignore[assignment]
        target = canonical_text(coordinate)  # type: ignore[arg-type]
        best, best_score = None, 0.0
        for position, item in enumerate(after):
            score = SequenceMatcher(a=target, b=canonical_text(item)).quick_ratio()
            if score > best_score:
                best, best_score = position, score
        confidence = "exact" if best_score > 0.99 else "probable"
        if best_score < 0.5:
            return Answer(None, len(after), "refused")
        return Answer(best, len(after), confidence)


# -- 5. Combined address ----------------------------------------------------


@dataclass
class Combined:
    """Address = (left neighbour, right neighbour, the fragment itself).

    The composition was derived from measurements rather than chosen upfront:
    the anchor is strong exactly where the content address is weak (the
    fragment was edited) and weak where that one is strong (the fragment was
    moved). Keeping both fingerprints costs 8 extra bytes and removes both
    weaknesses.

    The resolution order matters, and each step exists because of an observed
    failure of the previous one:

    1. the neighbour pair — survives an edit to the fragment itself;
    2. the fragment's own fingerprint — survives a move;
    3. surviving neighbours as interval bounds — survives insertion, deletion,
       merge and split;
    4. otherwise, refuse.

    Step 3 sits *after* the fingerprint check for a reason. A one-sided anchor
    used on its own points at the wrong fragment: when something is inserted
    just before the target, the left neighbour now precedes the **inserted**
    fragment, not the one being looked for. Checking the fragment's own
    fingerprint first removes that case.
    """

    name: str = "combined"
    normalize: bool = True

    def _keys(self, objects: list[str]) -> list[str]:
        return [digest(item, self.normalize) for item in objects]

    def build(self, objects: list[str]) -> Index:
        keys = self._keys(objects)
        padded = [START, *keys, END]
        both: dict[tuple[str, str], list[int]] = defaultdict(list)
        left: dict[str, list[int]] = defaultdict(list)
        right: dict[str, list[int]] = defaultdict(list)
        content: dict[str, list[int]] = defaultdict(list)
        for position, key in enumerate(keys):
            both[(padded[position], padded[position + 2])].append(position)
            left[padded[position]].append(position)
            right[padded[position + 2]].append(position)
            content[key].append(position)
        return Index(
            reads_to_build=len(objects),
            payload=(both, left, right, content),
            bytes_stored=len(objects) * 32,
        )

    def coordinate(self, objects: list[str], position: int) -> object:
        keys = self._keys(objects)
        padded = [START, *keys, END]
        return (padded[position], padded[position + 2], keys[position])

    def transform(self, coordinate: object, index: Index) -> Answer:
        both, left, right, content = index.payload  # type: ignore[misc]
        left_key, right_key, self_key = coordinate  # type: ignore[misc]

        hits = both.get((left_key, right_key), [])
        if len(hits) == 1:
            return Answer(hits[0], 1, "exact")

        same_content = content.get(self_key, [])
        if len(same_content) == 1:
            return Answer(same_content[0], 2, "exact")

        # Neighbours as interval bounds. If both neighbours survived, whatever
        # lies between them is what became of the fragment — and the width of
        # the gap says what happened to it:
        #   empty          the fragment was deleted (a confident answer, not a
        #                  refusal)
        #   one fragment   it was edited, or merged with a neighbour
        #   several        it was split; the first one is taken as successor
        left_hits = content.get(left_key, [])
        right_hits = content.get(right_key, [])
        left_at = left_hits[0] if len(left_hits) == 1 else (-1 if left_key == START else None)
        right_at = (
            right_hits[0]
            if len(right_hits) == 1
            else (index.reads_to_build if right_key == END else None)
        )

        if left_at is not None and right_at is not None and right_at > left_at:
            gap = right_at - left_at - 1
            if gap == 0:
                return Answer(None, 3, "exact")  # deleted — a confident answer
            return Answer(left_at + 1, 3, "probable")

        # Only one bound survived. That is what a merge looks like: the right
        # neighbour itself disappeared into the merged fragment. This step is
        # safe only here, after the fingerprint check — had the fragment merely
        # shifted because of an insertion, it would have been found by content
        # above.
        if left_at is not None and left_at + 1 < index.reads_to_build:
            return Answer(left_at + 1, 4, "probable")
        if right_at is not None and right_at > 0:
            return Answer(right_at - 1, 4, "probable")

        return Answer(None, 4, "refused")


METHODS: tuple[Method, ...] = (
    LinePosition(),
    ContentAddress(),
    Anchor(),
    Combined(),
    FullSearch(),
)
