"""Address transfer between revisions, and its cost."""

from __future__ import annotations

import json
import random

import pytest

from sfi.benchmark import controlled, contract_documents, run_benchmark
from sfi.methods import (
    METHODS,
    Anchor,
    Combined,
    ContentAddress,
    FullSearch,
    LinePosition,
)
from sfi.scenarios import SCENARIOS, objects_of

DOCUMENT = [f"Пункт {index}. Стороны договорились о следующем условии." for index in range(12)]


def apply(method, before, after, target):
    index = method.build(after)
    return method.transform(method.coordinate(before, target), index)


# -- invariants of the methods ----------------------------------------------


def test_every_method_answers_on_an_unchanged_document():
    for method in METHODS:
        answer = apply(method, DOCUMENT, DOCUMENT, 5)
        assert answer.position == 5, method.name


def test_index_based_methods_do_not_read_the_whole_document():
    """The core requirement: transfer without a full scan."""
    for method in (ContentAddress(), Anchor(), Combined()):
        answer = apply(method, DOCUMENT, DOCUMENT, 5)
        assert answer.reads < len(DOCUMENT), method.name


def test_position_and_full_search_do_read_everything():
    """The baseline reports its cost honestly."""
    for method in (LinePosition(), FullSearch()):
        answer = apply(method, DOCUMENT, DOCUMENT, 5)
        assert answer.reads >= len(DOCUMENT), method.name


def test_content_address_fails_when_the_object_changes():
    after = list(DOCUMENT)
    after[5] = after[5] + " Amended."

    assert apply(ContentAddress(), DOCUMENT, after, 5).position is None


def test_anchor_survives_when_the_object_changes():
    after = list(DOCUMENT)
    after[5] = after[5] + " Amended."

    assert apply(Anchor(), DOCUMENT, after, 5).position == 5


def test_anchor_fails_when_the_object_moves():
    moved = DOCUMENT[:5] + DOCUMENT[6:] + [DOCUMENT[5]]

    assert apply(Anchor(), DOCUMENT, moved, 5).position != len(moved) - 1


def test_combined_handles_both_change_and_move():
    edited = list(DOCUMENT)
    edited[5] = edited[5] + " Amended."
    moved = DOCUMENT[:5] + DOCUMENT[6:] + [DOCUMENT[5]]

    assert apply(Combined(), DOCUMENT, edited, 5).position == 5
    assert apply(Combined(), DOCUMENT, moved, 5).position == len(moved) - 1


def test_combined_reports_deletion_as_a_confident_answer():
    """A deleted fragment is the answer "it is gone", not a refusal to answer."""
    after = DOCUMENT[:5] + DOCUMENT[6:]
    answer = apply(Combined(), DOCUMENT, after, 5)

    assert answer.position is None
    assert answer.confidence == "exact"


def test_combined_survives_insertion_before_the_object():
    after = DOCUMENT[:5] + ["Новый пункт."] + DOCUMENT[5:]

    assert apply(Combined(), DOCUMENT, after, 5).position == 6


def test_combined_handles_split_and_merge():
    words = DOCUMENT[5].split()
    split = DOCUMENT[:5] + [" ".join(words[:3]), " ".join(words[3:])] + DOCUMENT[6:]
    merged = DOCUMENT[:5] + [DOCUMENT[5] + " " + DOCUMENT[6]] + DOCUMENT[7:]

    assert apply(Combined(), DOCUMENT, split, 5).position == 5
    assert apply(Combined(), DOCUMENT, merged, 5).position == 5


# -- scenarios --------------------------------------------------------------


def test_scenarios_produce_valid_ground_truth():
    rng = random.Random(1)
    for scenario in SCENARIOS:
        case = scenario(DOCUMENT, 5, rng)
        assert case.before == DOCUMENT
        assert case.after != DOCUMENT or case.scenario == "reformat"
        if case.expected is not None:
            assert 0 <= case.expected < len(case.after), case.scenario


def test_deletion_scenario_expects_no_successor():
    case = next(s for s in SCENARIOS if s.__name__ == "delete_object")(DOCUMENT, 5, random.Random(1))

    assert case.expected is None
    assert len(case.after) == len(DOCUMENT) - 1


def test_contract_corpus_is_available():
    documents = contract_documents()

    assert len(documents) >= 5
    assert all(len(items) >= 8 for items in documents)


# -- full run ---------------------------------------------------------------


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("o2")
    paths = run_benchmark(results_dir=folder)
    return json.loads(paths["metrics"].read_text(encoding="utf-8"))


def test_combined_is_accurate_across_every_scenario(run):
    scenarios = run["controlled"]["scenarios"]

    for name, methods in scenarios.items():
        assert methods["combined"]["accuracy"] >= 0.85, name


def test_combined_never_reads_the_whole_document(run):
    scenarios = run["controlled"]["scenarios"]

    for name, methods in scenarios.items():
        assert methods["combined"]["read_fraction"] < 0.5, name
        assert methods["line-position"]["read_fraction"] >= 1.0, name


def test_benchmark_covers_the_requested_change_classes(run):
    names = set(run["controlled"]["scenarios"])

    for required in (
        "edit the fragment",
        "insert before",
        "delete before",
        "move the fragment",
        "reformat",
        "edit a neighbour",
        "several edits at once",
        "delete the fragment",
        "split the fragment",
        "merge fragments",
    ):
        assert required in names, required


# -- known limitation -------------------------------------------------------


def test_insertion_combined_with_an_edit_lands_on_the_inserted_fragment():
    """A documented failure: insert before the target *and* edit the target.

    Both neighbours survive, so the interval step fires, but the interval now
    holds two candidates — the inserted fragment and the edited one. The first
    is taken, and the first is wrong. The scenario suite never combined these
    two edits on the same fragment, so the benchmark did not expose it.

    Kept as a test so the behaviour is recorded rather than rediscovered. The
    answer is at least marked 'probable' and not 'exact'.
    """
    before = ["Section 1.", "The supplier shall deliver within 30 days.", "Section 2."]
    after = [
        "Section 1.",
        "Preamble added.",
        "The supplier shall deliver within 45 days.",
        "Section 2.",
    ]
    method = Combined()

    answer = method.transform(method.coordinate(before, 1), method.build(after))

    assert answer.position == 1  # points at "Preamble added."
    assert after[answer.position] != "The supplier shall deliver within 45 days."
    assert answer.confidence == "probable"


def test_the_same_edits_apart_are_both_handled():
    """Each half of that case is fine on its own — only the combination fails."""
    before = ["Section 1.", "The supplier shall deliver within 30 days.", "Section 2."]
    method = Combined()

    edited = ["Section 1.", "The supplier shall deliver within 45 days.", "Section 2."]
    inserted = [
        "Section 1.",
        "Preamble added.",
        "The supplier shall deliver within 30 days.",
        "Section 2.",
    ]

    assert method.transform(method.coordinate(before, 1), method.build(edited)).position == 1
    assert method.transform(method.coordinate(before, 1), method.build(inserted)).position == 2
