"""Layer size and the cost of canonicalisation."""

from __future__ import annotations

from collections import Counter

import pytest

from sfi.benchmark import contract_documents
from sfi.sizing import (
    CANONICALIZATIONS,
    FINGERPRINT_BYTES,
    accuracy,
    distinguishability,
    fingerprint,
    formatting_survival,
    layer_cost,
    normalize,
    rewrap,
)

DOCUMENTS = contract_documents()


# -- canonicalisation -------------------------------------------------------


def test_canonicalization_levels_are_progressively_permissive():
    """Each level must merge at least as much as the one before it."""
    text = 'Пункт  1.\nСтороны "договорились".'
    forms = [normalize(text, level) for level in CANONICALIZATIONS]

    assert forms[0] == text  # none touches nothing
    assert len(set(forms)) > 1
    assert "\n" not in forms[2]  # aggressive collapses line breaks
    assert '"' not in forms[3]  # aggressive-quotes removes quotation marks
    assert forms[4] == forms[4].lower()  # maximal lowercases


def test_base_canonicalization_absorbs_whitespace_and_line_endings():
    assert normalize("текст  строки\r\n", "base") == normalize("текст строки\n", "base")


def test_aggressive_absorbs_rewrapping():
    long_text = " ".join(f"слово{i}" for i in range(40))

    assert normalize(rewrap(long_text), "aggressive") == normalize(long_text, "aggressive")
    # base canonicalisation does not absorb line wrapping
    assert normalize(rewrap(long_text), "base") != normalize(long_text, "base")


def test_maximal_costs_distinguishability_without_gaining_survival():
    """A control point: where the trade-off stops paying off."""
    aggressive = distinguishability(DOCUMENTS, "aggressive-quotes", 4)
    maximal = distinguishability(DOCUMENTS, "maximal", 4)

    assert maximal["indistinguishable"] >= aggressive["indistinguishable"]
    assert formatting_survival(DOCUMENTS, "maximal", 4) == formatting_survival(
        DOCUMENTS, "aggressive-quotes", 4
    )


def test_no_canonicalization_breaks_under_formatting():
    raw = formatting_survival(DOCUMENTS, "none", 4)
    base = formatting_survival(DOCUMENTS, "base", 4)

    assert raw < 0.3
    assert base > 0.9


# -- размер отпечатка ------------------------------------------------------


def test_layer_cost_is_independent_of_corpus_size():
    """Overhead is set by the address-to-fragment ratio, not by corpus size."""
    small = layer_cost(objects_total=100, corpus_bytes=100 * 200, size=4)
    large = layer_cost(objects_total=100_000, corpus_bytes=100_000 * 200, size=4)

    assert small.ratio == pytest.approx(large.ratio)
    assert small.bytes_per_object == 16


@pytest.mark.parametrize("size", FINGERPRINT_BYTES)
def test_fingerprint_length_matches_requested_size(size: int):
    value = fingerprint("любой текст", "base", size)

    assert len(value) == size * 2  # hex representation


def test_short_fingerprints_collide_as_theory_predicts():
    """Birthday-paradox check: without it, picking a size would be guesswork."""
    texts = [f"fragment number {index}" for index in range(600)]
    two_byte = Counter(fingerprint(text, "base", 2) for text in texts)
    four_byte = Counter(fingerprint(text, "base", 4) for text in texts)

    collisions_2 = sum(count - 1 for count in two_byte.values() if count > 1)
    collisions_4 = sum(count - 1 for count in four_byte.values() if count > 1)

    assert collisions_2 > 0  # 16 bits over 600 fragments — collisions are inevitable
    assert collisions_4 == 0


def test_recommended_size_keeps_accuracy():
    assert accuracy(DOCUMENTS, "aggressive-quotes", 4) >= 0.95


def test_accuracy_does_not_improve_beyond_the_recommended_size():
    """More bytes is not more accurate, so 4 bytes is not an arbitrary pick."""
    four = accuracy(DOCUMENTS, "aggressive-quotes", 4)
    sixteen = accuracy(DOCUMENTS, "aggressive-quotes", 16)

    assert four == sixteen


# -- decomposing indistinguishability ---------------------------------------


def test_indistinguishability_separates_duplicates_from_collisions():
    """The two causes have different cures and must be counted separately."""
    result = distinguishability(DOCUMENTS, "base", 4)

    assert result["hash_collisions"] == 0.0
    assert result["indistinguishable"] == pytest.approx(
        result["canonical_duplicates"] + result["hash_collisions"]
    )


def test_duplicate_share_depends_on_the_corpus_not_on_the_method():
    """Generated contracts have no duplicates; repetitive text does.

    This is a property of the data rather than of the addressing scheme, which
    is why corpora must not be mixed when judging distinguishability.
    """
    contracts = distinguishability(DOCUMENTS, "aggressive-quotes", 4)
    repetitive = distinguishability(
        [["same paragraph", "other", "same paragraph", "third"]],
        "aggressive-quotes",
        4,
    )

    assert contracts["canonical_duplicates"] == 0.0
    assert repetitive["canonical_duplicates"] == 0.5


def test_duplicates_are_a_property_of_data_not_of_canonicalization():
    """Reasonable canonicalisation levels must not increase the duplicate share."""
    base = distinguishability(DOCUMENTS, "base", 4)["canonical_duplicates"]
    aggressive = distinguishability(DOCUMENTS, "aggressive-quotes", 4)["canonical_duplicates"]

    assert aggressive == pytest.approx(base, abs=0.02)
