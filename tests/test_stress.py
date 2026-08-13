"""Distinguishability stress test on a same-template corpus."""

from __future__ import annotations

import pytest

from sfi.stress import (
    context_resolution,
    distance_to_unique,
    global_distinguishability,
    o2_global,
    o2_per_document,
    per_document_distinguishability,
)
from sfi.template_corpus import build_template_corpus, fixed_share

CORPUS = build_template_corpus(40)


# -- the corpus itself ------------------------------------------------------


def test_corpus_is_genuinely_repetitive():
    """With few repetitions this would not be a stress test at all."""
    assert len(CORPUS) == 40
    assert fixed_share(CORPUS) > 0.7


def test_corpus_is_reproducible():
    assert build_template_corpus(40) == build_template_corpus(40)


def test_contracts_differ_in_their_details():
    first, second = CORPUS[0], CORPUS[1]

    assert first != second
    assert first[0] != second[0]  # contract number


# -- distinguishability -----------------------------------------------------


def test_template_corpus_is_perfectly_distinguishable_per_document():
    """Within a single contract the wording does not repeat."""
    result = per_document_distinguishability(CORPUS)

    assert result["canonical_duplicates"] == 0.0
    assert result["hash_collisions"] == 0.0


def test_global_index_merges_the_template():
    result = global_distinguishability(CORPUS)

    assert result["canonical_duplicates"] > 0.7
    assert result["hash_collisions"] == 0.0


def test_four_byte_fingerprints_do_not_collide_on_this_corpus():
    """Capacity check: 272 distinct forms is far below 9,268."""
    result = global_distinguishability(CORPUS)

    assert result["unique_fingerprints"] == result["unique_forms"]
    assert result["colliding_form_pairs"] == 0


# -- O2 --------------------------------------------------------------------


def test_o2_is_exact_on_the_template_corpus_per_document():
    result = o2_per_document(CORPUS)

    assert result["precision"] == 1.0
    assert result["recall"] == 1.0


def test_global_mode_loses_coverage_but_not_precision():
    """The key property: faced with ambiguity the system refuses instead of guessing."""
    result = o2_global(CORPUS)

    assert result["precision"] == 1.0
    assert result["wrong_document"] == 0
    assert result["answered_share"] < 0.6  # coverage really does fall
    assert result["refusals"] > 0


# -- context ----------------------------------------------------------------


def test_context_resolves_every_repeat_within_a_document():
    result = context_resolution(CORPUS, "document")

    assert result["repeated_objects"] > 500
    assert result["resolved_share"] == 1.0


def test_context_cannot_help_when_neighbours_repeat_too():
    """In global mode the surroundings repeat too — there is simply no information."""
    result = context_resolution(CORPUS, "corpus")

    assert result["resolved_share"] < 0.4


def test_unique_details_are_scattered_through_the_document():
    result = distance_to_unique(CORPUS)

    assert result["objects_without_any_unique"] == 0
    assert result["mean_distance"] < 4
    assert result["share_within_2"] > 0.5
