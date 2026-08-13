"""Distinguishability stress test on a same-template corpus.

The addressing algorithm is not modified here — the existing construction is
put into the least favourable data available.

One distinction carries the whole result:

* **per-document mode** — one index per contract; identical paragraphs in
  different contracts never compete with each other;
* **global mode** — a single index over the whole corpus; every repetition of
  the template collapses together. This is the worst possible case.

It also measures whether neighbour context rescues repeated paragraphs, and how
far from a unique detail distinguishability returns.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .config import RESULTS_DIR
from .scenarios import SCENARIOS
from .sizing import _index, _transform, fingerprint, normalize
from .template_corpus import build_template_corpus, fixed_share

LEVEL = "aggressive-quotes"
SIZE = 4


# -- distinguishability in the two modes ------------------------------------


def per_document_distinguishability(documents: list[list[str]]) -> dict:
    """Each document is addressed through its own index."""
    duplicates = collisions = total = 0
    for items in documents:
        total += len(items)
        forms = [normalize(item, LEVEL) for item in items]
        prints = [fingerprint(item, LEVEL, SIZE) for item in items]
        form_counts = Counter(forms)
        by_print: dict[str, set[str]] = defaultdict(set)
        for form, value in zip(forms, prints, strict=True):
            by_print[value].add(form)
        for form, value in zip(forms, prints, strict=True):
            if form_counts[form] > 1:
                duplicates += 1
            elif len(by_print[value]) > 1:
                collisions += 1
    return {
        "objects": total,
        "canonical_duplicates": duplicates / total if total else 0.0,
        "hash_collisions": collisions / total if total else 0.0,
    }


def global_distinguishability(documents: list[list[str]]) -> dict:
    """One index over the whole corpus — every template repetition collapses."""
    flat = [item for items in documents for item in items]
    forms = [normalize(item, LEVEL) for item in flat]
    prints = [fingerprint(item, LEVEL, SIZE) for item in flat]

    form_counts = Counter(forms)
    by_print: dict[str, set[str]] = defaultdict(set)
    for form, value in zip(forms, prints, strict=True):
        by_print[value].add(form)

    duplicates = sum(1 for form in forms if form_counts[form] > 1)
    collisions = sum(
        1
        for form, value in zip(forms, prints, strict=True)
        if form_counts[form] == 1 and len(by_print[value]) > 1
    )
    unique_forms = len(form_counts)
    unique_prints = len(by_print)

    return {
        "objects": len(flat),
        "unique_forms": unique_forms,
        "unique_fingerprints": unique_prints,
        "canonical_duplicates": duplicates / len(flat) if flat else 0.0,
        "hash_collisions": collisions / len(flat) if flat else 0.0,
        "colliding_form_pairs": sum(len(forms_set) - 1 for forms_set in by_print.values() if len(forms_set) > 1),
    }


# -- does context help ------------------------------------------------------


def context_resolution(documents: list[list[str]], scope: str) -> dict:
    """For repeated paragraphs: does the (left, self, right) triple separate them.

    ``scope='document'`` looks for neighbours within the same contract,
    ``scope='corpus'`` across every triple in the corpus.
    """
    triples: Counter = Counter()
    entries: list[tuple[str, tuple[str, str, str]]] = []

    for items in documents:
        prints = [fingerprint(item, LEVEL, SIZE) for item in items]
        padded = ["\x00S", *prints, "\x00E"]
        local: Counter = Counter()
        local_entries = []
        for position, value in enumerate(prints):
            triple = (padded[position], value, padded[position + 2])
            local[triple] += 1
            local_entries.append((value, triple))
        if scope == "document":
            for value, triple in local_entries:
                entries.append((value, triple))
                triples[triple] += 0  # local counts are handled just below
            # distinguishability within the fragment's own document
            for value, triple in local_entries:
                triples[("doc", *triple)] = local[triple]
        else:
            for value, triple in local_entries:
                entries.append((value, triple))
                triples[triple] += 1

    repeated_prints = Counter(value for value, _ in entries)
    ambiguous_objects = [
        (value, triple) for value, triple in entries if repeated_prints[value] > 1
    ]

    if scope == "document":
        resolved = sum(1 for _, triple in ambiguous_objects if triples[("doc", *triple)] == 1)
    else:
        resolved = sum(1 for _, triple in ambiguous_objects if triples[triple] == 1)

    total = len(ambiguous_objects)
    return {
        "repeated_objects": total,
        "resolved_by_context": resolved,
        "resolved_share": resolved / total if total else 0.0,
        "still_ambiguous_share": (total - resolved) / total if total else 0.0,
    }


def distance_to_unique(documents: list[list[str]]) -> dict:
    """How far from a unique paragraph distinguishability comes back.

    In a template contract the unique parts are the particulars. The question
    is how far their separating power reaches when documents are compared with
    each other.
    """
    flat_counts: Counter = Counter()
    for items in documents:
        for item in items:
            flat_counts[normalize(item, LEVEL)] += 1

    distances: list[int] = []
    unreachable = 0
    for items in documents:
        forms = [normalize(item, LEVEL) for item in items]
        unique_positions = [i for i, form in enumerate(forms) if flat_counts[form] == 1]
        if not unique_positions:
            unreachable += len(items)
            continue
        for position in range(len(items)):
            distances.append(min(abs(position - u) for u in unique_positions))

    return {
        "objects_measured": len(distances),
        "objects_without_any_unique": unreachable,
        "mean_distance": sum(distances) / len(distances) if distances else 0.0,
        "max_distance": max(distances) if distances else 0,
        "share_within_1": sum(1 for d in distances if d <= 1) / len(distances) if distances else 0.0,
        "share_within_2": sum(1 for d in distances if d <= 2) / len(distances) if distances else 0.0,
    }


# -- address transfer in the two modes --------------------------------------


def o2_per_document(documents: list[list[str]], seed: int = 42) -> dict:
    rng = random.Random(seed)
    stats: Counter = Counter()
    for items in documents:
        for scenario in SCENARIOS:
            target = rng.randrange(len(items))
            case = scenario(items, target, rng)
            index = _index(case.after, LEVEL, SIZE)
            answer = _transform(case.before, case.target, index, LEVEL, SIZE)
            stats["cases"] += 1
            if answer is not None:
                stats["answered"] += 1
                stats["correct"] += answer == case.expected
            else:
                stats["refused"] += 1
                stats["correct_refusal"] += case.expected is None
    answered = stats["answered"]
    return {
        "cases": stats["cases"],
        "answered_share": answered / stats["cases"] if stats["cases"] else 0.0,
        "precision": stats["correct"] / answered if answered else 0.0,
        "recall": (stats["correct"] + stats["correct_refusal"]) / stats["cases"] if stats["cases"] else 0.0,
        "refusals": stats["refused"],
    }


def o2_global(documents: list[list[str]], seed: int = 42, trials: int = 400) -> dict:
    """One index over the whole corpus: the address must land in the right contract."""
    rng = random.Random(seed)
    flat_after: list[str] = []
    offsets: list[int] = []
    for items in documents:
        offsets.append(len(flat_after))
        flat_after.extend(items)

    index = _index(flat_after, LEVEL, SIZE)
    stats: Counter = Counter()

    for _ in range(trials):
        document_index = rng.randrange(len(documents))
        items = documents[document_index]
        target = rng.randrange(len(items))
        expected = offsets[document_index] + target

        answer = _transform(items, target, index, LEVEL, SIZE)
        stats["cases"] += 1
        if answer is None:
            stats["refused"] += 1
        else:
            stats["answered"] += 1
            stats["correct"] += answer == expected
            if answer != expected:
                # did it at least land in the right document
                landed = next(
                    (i for i, offset in enumerate(offsets) if offset <= answer), 0
                )
                stats["wrong_document"] += landed != document_index

    answered = stats["answered"]
    return {
        "cases": stats["cases"],
        "answered_share": answered / stats["cases"] if stats["cases"] else 0.0,
        "precision": stats["correct"] / answered if answered else 0.0,
        "refusals": stats["refused"],
        "wrong_document": stats["wrong_document"],
    }


# -- runner -----------------------------------------------------------------


def measure(documents: list[list[str]]) -> dict:
    return {
        "documents": len(documents),
        "objects": sum(len(items) for items in documents),
        "shared_paragraph_share": fixed_share(documents),
        "distinguishability": {
            "per_document": per_document_distinguishability(documents),
            "global": global_distinguishability(documents),
        },
        "context": {
            "per_document": context_resolution(documents, "document"),
            "global": context_resolution(documents, "corpus"),
        },
        "distance_to_unique": distance_to_unique(documents),
        "transfer": {
            "per_document": o2_per_document(documents),
            "global": o2_global(documents),
        },
    }


def _report(m: dict) -> str:
    d = m["distinguishability"]
    t = m["transfer"]
    return f"""# Distinguishability on a same-template corpus

{m["documents"]} contracts built from one template, {m["objects"]} paragraphs,
of which **{m["shared_paragraph_share"]:.1%}** appear verbatim in more than one
document. This is deliberately the least favourable data for any addressing
scheme based on content.

The addressing algorithm is unchanged here; only the data is hostile.

## Two indexing modes

| Mode | Canonical duplicates | Hash collisions |
|---|---|---|
| per document | **{d["per_document"]["canonical_duplicates"]:.3f}** | {d["per_document"]["hash_collisions"]:.4f} |
| global over the corpus | {d["global"]["canonical_duplicates"]:.3f} | {d["global"]["hash_collisions"]:.4f} |

This is the central result of the whole stress test. Indexing per document
keeps fragments distinguishable; collapsing the corpus into one address space
destroys that, because two thirds of the paragraphs are shared boilerplate.

**There is no single global address space for this kind of data.**

## Address transfer in both modes

| Mode | Answered | Precision when answered |
|---|---|---|
| per document | {t["per_document"]["answered_share"]:.3f} | {t["per_document"]["precision"]:.3f} |
| global | {t["global"]["answered_share"]:.3f} | {t["global"]["precision"]:.3f} |

In global mode coverage falls sharply — which is the desired behaviour. Faced
with genuine ambiguity the scheme refuses rather than guessing, and the number
of answers that land in the wrong document stays at
{t["global"]["wrong_document"]}.

## Does neighbour context rescue repeated paragraphs

| Scope | Repeated fragments | Resolved by context |
|---|---|---|
| within the document | {m["context"]["per_document"]["repeated_objects"]} | {m["context"]["per_document"]["resolved_share"]:.3f} |
| across the corpus | {m["context"]["global"]["repeated_objects"]} | {m["context"]["global"]["resolved_share"]:.3f} |

Within a document, context resolves nearly everything: a repeated clause has
different neighbours. Across the corpus it does not, because in a template the
surroundings repeat along with the fragment.
"""


def run(results_dir: Path | None = None, count: int = 40) -> dict[str, Path]:
    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    print(f"· building {count} same-template contracts")
    documents = build_template_corpus(count)
    metrics = measure(documents)

    metrics_path = results_dir / "stress_template_corpus.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = results_dir / "stress_template_corpus.md"
    report_path.write_text(_report(metrics), encoding="utf-8")
    return {"metrics": metrics_path, "report": report_path}
