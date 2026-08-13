"""Size of the identity layer, and what canonicalisation costs.

Two questions that cannot be answered separately:

**Size.** The combined address stores three fingerprints. How many bytes does
each need before accuracy starts to fall? The shorter the fingerprint, the
cheaper the layer — and the more often distinct fragments look alike.

**Canonicalisation.** Each rule ("ignore whitespace", "ignore line wrapping",
"ignore quotation marks") widens the stabiliser: the address survives more
edits but distinguishes fragments less well.

Both axes end up against the same quantity — **distinguishability** — so they
are measured together, and the result is a trade-off frontier rather than a
single number.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .canonical import canonical_text
from .config import RESULTS_DIR
from .scenarios import SCENARIOS

#: Canonicalisation levels, from ignoring nothing to ignoring all cosmetics.
CANONICALIZATIONS = ("none", "base", "aggressive", "aggressive-quotes", "maximal")

#: Fingerprint sizes, in bytes.
FINGERPRINT_BYTES = (2, 3, 4, 6, 8, 16)

_WHITESPACE = re.compile(r"\s+")
_PUNCTUATION = re.compile(r"[^\w\s]", re.UNICODE)


def normalize(text: str, level: str) -> str:
    """Canonical form of a fragment at the given level."""
    if level == "none":
        return text
    base = canonical_text(text)
    if level == "base":
        return base
    collapsed = _WHITESPACE.sub(" ", base).strip()
    if level == "aggressive":
        return collapsed
    quoted = collapsed.replace('"', "'").replace("«", "'").replace("»", "'").replace("„", "'")
    if level == "aggressive-quotes":
        return quoted
    # maximal: case and punctuation as well — knowingly past the reasonable
    # point, kept as a control showing where the trade-off breaks
    return _PUNCTUATION.sub("", quoted.lower())


def fingerprint(text: str, level: str, size: int) -> str:
    digest = hashlib.sha256(normalize(text, level).encode("utf-8")).hexdigest()
    return digest[: size * 2]


@dataclass
class LayerCost:
    """What the layer costs at a given fingerprint size."""

    fingerprint_bytes: int
    #: three fingerprints (left, right, self) plus a pointer
    bytes_per_object: int
    corpus_bytes: int
    objects: int

    @property
    def layer_bytes(self) -> int:
        return self.bytes_per_object * self.objects

    @property
    def ratio(self) -> float:
        return self.layer_bytes / self.corpus_bytes if self.corpus_bytes else 0.0


def layer_cost(objects_total: int, corpus_bytes: int, size: int) -> LayerCost:
    return LayerCost(
        fingerprint_bytes=size,
        bytes_per_object=size * 3 + 4,
        corpus_bytes=corpus_bytes,
        objects=objects_total,
    )


# -- distinguishability -----------------------------------------------------


def distinguishability(documents: list[list[str]], level: str, size: int) -> dict:
    """How many fragments stop being distinguishable at this level and size.

    The two causes are separated because they have different cures:

    * **canonical duplicate** — the fragments became identical after
      canonicalisation; only a narrower stabiliser helps;
    * **hash collision** — distinct canonical forms produced the same
      fingerprint; a longer fingerprint helps.
    """
    canonical_duplicates = 0
    hash_collisions = 0
    total = 0

    for items in documents:
        total += len(items)
        forms = [normalize(item, level) for item in items]
        prints = [fingerprint(item, level, size) for item in items]

        form_counts = Counter(forms)
        print_to_forms: dict[str, set[str]] = {}
        for form, value in zip(forms, prints, strict=True):
            print_to_forms.setdefault(value, set()).add(form)

        for form, value in zip(forms, prints, strict=True):
            if form_counts[form] > 1:
                canonical_duplicates += 1
            elif len(print_to_forms[value]) > 1:
                hash_collisions += 1

    return {
        "objects": total,
        "canonical_duplicates": canonical_duplicates / total if total else 0.0,
        "hash_collisions": hash_collisions / total if total else 0.0,
        "indistinguishable": (canonical_duplicates + hash_collisions) / total if total else 0.0,
    }


# -- accuracy at given parameters -------------------------------------------


def _index(objects: list[str], level: str, size: int) -> dict:
    prints = [fingerprint(item, level, size) for item in objects]
    padded = ["\x00S", *prints, "\x00E"]
    both: dict[tuple[str, str], list[int]] = {}
    content: dict[str, list[int]] = {}
    for position, value in enumerate(prints):
        both.setdefault((padded[position], padded[position + 2]), []).append(position)
        content.setdefault(value, []).append(position)
    return {"both": both, "content": content, "count": len(objects)}


def _transform(before: list[str], target: int, index: dict, level: str, size: int) -> int | None:
    prints = [fingerprint(item, level, size) for item in before]
    padded = ["\x00S", *prints, "\x00E"]
    left_key, right_key, self_key = padded[target], padded[target + 2], prints[target]

    hits = index["both"].get((left_key, right_key), [])
    if len(hits) == 1:
        return hits[0]
    same = index["content"].get(self_key, [])
    if len(same) == 1:
        return same[0]

    left_hits = index["content"].get(left_key, [])
    right_hits = index["content"].get(right_key, [])
    left_at = left_hits[0] if len(left_hits) == 1 else (-1 if left_key == "\x00S" else None)
    right_at = (
        right_hits[0] if len(right_hits) == 1 else (index["count"] if right_key == "\x00E" else None)
    )
    if left_at is not None and right_at is not None and right_at > left_at:
        return None if right_at - left_at - 1 == 0 else left_at + 1
    if left_at is not None and left_at + 1 < index["count"]:
        return left_at + 1
    if right_at is not None and right_at > 0:
        return right_at - 1
    return None


def accuracy(documents: list[list[str]], level: str, size: int, seed: int = 42) -> float:
    rng = random.Random(seed)
    correct = 0
    total = 0
    for items in documents:
        for scenario in SCENARIOS:
            target = rng.randrange(len(items))
            case = scenario(items, target, rng)
            index = _index(case.after, level, size)
            answer = _transform(case.before, case.target, index, level, size)
            correct += answer == case.expected
            total += 1
    return correct / total if total else 0.0


# -- resistance to formatting churn (the other half of the trade-off) -------


def rewrap(text: str, width: int = 60) -> str:
    """Re-wrapping: what a formatter does to long lines."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        lines.append(current)
    return "\n".join(lines)


#: Cosmetic edits, differing in which canonicalisation level absorbs them.
FORMATTING = {
    "whitespace": lambda text: text.replace("\n", "\r\n") + "  ",
    "rewrap": rewrap,
    "quotes": lambda text: text.replace("'", '"'),
}


def formatting_survival(
    documents: list[list[str]], level: str, size: int, kind: str = "whitespace"
) -> float:
    """Share of addresses surviving a cosmetic edit applied to every fragment."""
    transform = FORMATTING[kind]
    survived = 0
    total = 0
    for items in documents:
        reformatted = [transform(item) for item in items]
        index = _index(reformatted, level, size)
        for target in range(len(items)):
            total += 1
            survived += _transform(items, target, index, level, size) == target
    return survived / total if total else 0.0


# -- runner -----------------------------------------------------------------


def measure(documents: list[list[str]], corpus_bytes: int) -> dict:
    """The full grid: canonicalisation level × fingerprint size."""
    grid = []
    objects_total = sum(len(items) for items in documents)
    for level in CANONICALIZATIONS:
        for size in FINGERPRINT_BYTES:
            separation = distinguishability(documents, level, size)
            grid.append(
                {
                    "level": level,
                    "bytes": size,
                    "accuracy": accuracy(documents, level, size),
                    "canonical_duplicates": separation["canonical_duplicates"],
                    "hash_collisions": separation["hash_collisions"],
                    "layer_ratio": layer_cost(objects_total, corpus_bytes, size).ratio,
                }
            )
    survival = {
        level: {kind: formatting_survival(documents, level, 4, kind) for kind in FORMATTING}
        for level in CANONICALIZATIONS
    }
    return {
        "documents": len(documents),
        "objects": objects_total,
        "corpus_bytes": corpus_bytes,
        "grid": grid,
        "formatting_survival": survival,
    }


def _report(m: dict) -> str:
    best = [row for row in m["grid"] if row["level"] == "aggressive-quotes"]
    rows = "\n".join(
        f"| {row['bytes']} | {row['accuracy']:.3f} | {row['hash_collisions']:.4f} | "
        f"{row['layer_ratio']:.3f} |"
        for row in best
    )
    levels = "\n".join(
        f"| {level} | " + " | ".join(f"{share:.3f}" for share in kinds.values()) + " |"
        for level, kinds in m["formatting_survival"].items()
    )
    kinds_header = " | ".join(m["formatting_survival"]["base"])
    return f"""# Layer size and the cost of canonicalisation

Two questions that cannot be separated: how many bytes a fingerprint needs, and
how wide the stabiliser should be. Both end up against distinguishability.

{m["documents"]} documents, {m["objects"]} fragments, {m["corpus_bytes"]} bytes
of corpus.

## Fingerprint size at `aggressive-quotes`

| Bytes | Accuracy | Hash collisions | Layer / corpus |
|---|---|---|---|
{rows}

The layer stores three fingerprints plus a pointer per fragment. Overhead is
`bytes_per_fragment / mean_fragment_size` and does not depend on corpus size.

## Survival of cosmetic edits by canonicalisation level

Share of addresses surviving when the edit is applied to every fragment.

| Level | {kinds_header} |
|---|{"---|" * len(m["formatting_survival"]["base"])}
{levels}

Each rule widens the stabiliser: the address survives more churn but separates
fragments less well. The table shows where that trade stops paying off.
"""


def run(results_dir: Path | None = None) -> dict[str, Path]:
    from .benchmark import contract_documents

    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    documents = contract_documents()
    corpus_bytes = sum(len(item.encode("utf-8")) for items in documents for item in items)
    print(f"· {len(documents)} documents, {sum(len(d) for d in documents)} fragments")
    metrics = measure(documents, corpus_bytes)

    metrics_path = results_dir / "layer_sizing.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = results_dir / "layer_sizing.md"
    report_path.write_text(_report(metrics), encoding="utf-8")
    return {"metrics": metrics_path, "report": report_path}
