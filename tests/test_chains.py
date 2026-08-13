"""Address transfer along revision chains: accumulation of error."""

from __future__ import annotations

import json
import random

import pytest

from sfi.chain_benchmark import DEPTHS, measure, run, survival
from sfi.chains import (
    EDIT_WEIGHTS,
    OPERATIONS,
    build_chain,
    build_chains,
    edit_distribution,
)
from sfi.methods import Combined
from sfi.template_corpus import build_contract

CHAINS = build_chains(count=6, length=8)


# -- ground truth correctness ----------------------------------------------


@pytest.mark.parametrize("kind", sorted(OPERATIONS))
def test_every_operation_reports_where_objects_moved(kind: str):
    """The map must cover every fragment and point at live positions."""
    items = list(build_contract(1, random.Random(1)).objects)
    step = OPERATIONS[kind](items, random.Random(2))

    assert set(step.mapping) == set(range(len(items)))
    for target in step.mapping.values():
        if target is not None:
            assert 0 <= target < len(step.objects)


def test_mapping_points_at_the_right_content_for_simple_edits():
    """Under edit and insert the fragment must remain itself."""
    items = list(build_contract(1, random.Random(3)).objects)
    for kind in ("insert", "move"):
        step = OPERATIONS[kind](items, random.Random(4))
        for source, target in step.mapping.items():
            if target is not None:
                assert step.objects[target] == items[source], kind


def test_delete_marks_the_object_as_gone():
    items = list(build_contract(1, random.Random(5)).objects)
    step = OPERATIONS["delete"](items, random.Random(6))

    assert sum(1 for target in step.mapping.values() if target is None) == 1
    assert len(step.objects) == len(items) - 1


def test_merge_sends_two_objects_to_one_place():
    items = list(build_contract(1, random.Random(7)).objects)
    step = OPERATIONS["merge"](items, random.Random(8))
    targets = [target for target in step.mapping.values() if target is not None]

    assert len(targets) != len(set(targets))  # two sources point at one place


def test_trace_composes_mappings_along_the_chain():
    chain = CHAINS[0]
    source = chain.versions[0]

    for position in range(len(source)):
        landed = chain.trace(position, 0, len(chain.steps))
        if landed is not None:
            assert 0 <= landed < len(chain.versions[-1])


def test_chain_generation_is_reproducible():
    assert build_chains(3, 5)[0].versions == build_chains(3, 5)[0].versions


def test_edit_distribution_covers_the_configured_classes():
    applied = edit_distribution(CHAINS)

    assert set(applied) <= set(EDIT_WEIGHTS)
    assert sum(applied.values()) > 0


def test_chain_actually_changes_the_document():
    chain = CHAINS[0]

    assert chain.versions[0] != chain.versions[-1]
    assert len(chain.versions) == 9


# -- behaviour of the address along a chain --------------------------------


@pytest.fixture(scope="module")
def combined_measurements():
    return measure(CHAINS, Combined(), sample_step=3)


def test_accuracy_is_high_on_a_single_step(combined_measurements):
    assert combined_measurements[1]["direct"]["accuracy"] > 0.95


def test_stepwise_transfer_beats_direct_at_depth(combined_measurements):
    """The key result: direct transfer degrades across many revisions."""
    deep = max(combined_measurements)
    row = combined_measurements[deep]

    assert row["stepwise"]["accuracy"] > row["direct"]["accuracy"]


def test_paths_agree_at_depth_one(combined_measurements):
    """At one step both routes must agree, or the measurement is broken."""
    assert combined_measurements[1]["paths_disagree"] == 0.0


def test_disagreement_grows_with_depth(combined_measurements):
    depths = sorted(combined_measurements)
    first = combined_measurements[depths[0]]["paths_disagree"]
    last = combined_measurements[depths[-1]]["paths_disagree"]

    assert last > first


def test_address_survives_along_the_chain():
    result = survival(CHAINS, Combined(), sample_step=3)
    deep = max(result)

    assert result[deep]["objects_still_alive"] > 0
    assert result[deep]["address_resolved"] > 0.9
    assert result[deep]["address_correct"] > 0.85


# -- full run ---------------------------------------------------------------


def test_full_run_writes_report_and_metrics(tmp_path):
    paths = run(results_dir=tmp_path, chains_count=4, length=6)
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    report = paths["report"].read_text(encoding="utf-8")

    assert set(metrics["methods"]) >= {"combined", "line-position", "content-address", "anchor"}
    assert metrics["chains"] == 4
    assert "carried forward, not jumped" in report
    assert "What this does not show" in report
    # the report must state the edit distribution as an assumption
    assert "an assumption, not a measurement" in report
