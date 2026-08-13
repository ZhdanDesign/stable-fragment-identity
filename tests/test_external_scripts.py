"""Chains built from an external edit script.

What matters here is that ground truth stays exact. Only the choice of
operations is external; the "position before → position after" map is computed
by this code, and if it lies, every measurement in the experiment lies with it.
"""

from __future__ import annotations

import json

import pytest

from sfi.llm_benchmark import (
    compare_distributions,
    configured_distribution,
    control_group,
    run,
)
from sfi.llm_chains import (
    apply_operation,
    build_from_script,
    load_scripts,
    observed_distribution,
)

PARAGRAPHS = [
    "ДОГОВОР ОКАЗАНИЯ УСЛУГ",
    "1. ПРЕДМЕТ ДОГОВОРА",
    "Исполнитель обязуется оказать услуги в согласованный сторонами срок.",
    "Стоимость услуг составляет сто тысяч рублей.",
    "2. ЗАКЛЮЧИТЕЛЬНЫЕ ПОЛОЖЕНИЯ",
    "Договор вступает в силу с момента подписания.",
]


def write_script(tmp_path, steps, name="script.json"):
    path = tmp_path / name
    path.write_text(
        json.dumps(
            {
                "contracts": [{"id": "c1", "type": "услуги", "paragraphs": PARAGRAPHS}],
                "edit_scripts": [{"contract_id": "c1", "steps": steps}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path


# -- position mapping -------------------------------------------------------


def test_edit_keeps_every_position():
    step, clamped = apply_operation(PARAGRAPHS, {"op": "edit", "target": 3, "text": "Иная цена."})

    assert not clamped
    assert step.objects[3] == "Иная цена."
    assert step.mapping == {index: index for index in range(len(PARAGRAPHS))}


def test_insert_shifts_everything_after_it():
    step, _ = apply_operation(PARAGRAPHS, {"op": "insert", "position": 2, "text": "Новый пункт."})

    assert step.objects[2] == "Новый пункт."
    assert step.mapping[1] == 1
    assert step.mapping[2] == 3  # the fragment shifted right


def test_delete_reports_the_removed_object_as_gone():
    step, _ = apply_operation(PARAGRAPHS, {"op": "delete", "target": 2})

    assert step.mapping[2] is None
    assert step.mapping[3] == 2


def test_move_tracks_the_moved_object_and_its_neighbours():
    step, _ = apply_operation(PARAGRAPHS, {"op": "move", "source": 1, "target": 4})

    assert step.mapping[1] == 4
    for position, text in enumerate(PARAGRAPHS):
        assert step.objects[step.mapping[position]] == text


def test_merge_points_both_halves_at_one_object():
    step, _ = apply_operation(PARAGRAPHS, {"op": "merge", "target": 2})

    assert step.mapping[2] == step.mapping[3] == 2
    assert PARAGRAPHS[3] in step.objects[2]


def test_split_makes_the_first_half_the_successor():
    step, _ = apply_operation(PARAGRAPHS, {"op": "split", "target": 2})

    assert step.objects[step.mapping[2]] in PARAGRAPHS[2]
    assert len(step.objects) == len(PARAGRAPHS) + 1


# -- tolerance of a sloppy script -------------------------------------------


def test_out_of_range_index_is_clamped_and_reported():
    step, clamped = apply_operation(PARAGRAPHS, {"op": "edit", "target": 99, "text": "Хвост."})

    assert clamped
    assert step.objects[-1] == "Хвост."


def test_inapplicable_operation_is_skipped_not_guessed():
    step, _ = apply_operation(["Одно"], {"op": "merge", "target": 0})

    assert step is None


def test_split_of_a_single_word_is_skipped():
    step, _ = apply_operation(["Слово"], {"op": "split", "target": 0})

    assert step is None


def test_unknown_operation_is_ignored():
    step, _ = apply_operation(PARAGRAPHS, {"op": "rewrite everything"})

    assert step is None


# -- building a chain -------------------------------------------------------


def test_ground_truth_survives_a_sequence_of_operations():
    """Composed maps must lead to exactly where the fragment now lies.

    The script deliberately contains no ``edit``: since fragment text does not
    change, it can be compared directly, and the check cannot degenerate into
    comparing a value with itself.
    """
    steps = [
        {"op": "insert", "position": 0, "text": "Преамбула."},
        {"op": "delete", "target": 4},
        {"op": "move", "source": 1, "target": 3},
        {"op": "insert", "position": 5, "text": "Приложение."},
    ]
    chain, _, _, _ = build_from_script(PARAGRAPHS, steps)
    final_version = chain.versions[-1]

    survivors = 0
    for position, text in enumerate(PARAGRAPHS):
        final = chain.trace(position, 0, len(chain.steps))
        if final is None:
            continue
        assert final_version[final] == text
        survivors += 1

    assert survivors == len(PARAGRAPHS) - 1  # exactly one fragment was deleted


def test_ground_truth_follows_an_edited_object():
    """After an edit the address leads to the new text and spares its neighbours."""
    steps = [
        {"op": "insert", "position": 1, "text": "Преамбула."},
        {"op": "edit", "target": 4, "text": "Стоимость услуг составляет двести тысяч рублей."},
    ]
    chain, _, _, _ = build_from_script(PARAGRAPHS, steps)
    final_version = chain.versions[-1]

    edited = chain.trace(3, 0, len(chain.steps))
    assert final_version[edited] == "Стоимость услуг составляет двести тысяч рублей."

    for position, text in enumerate(PARAGRAPHS):
        if position == 3:
            continue
        assert final_version[chain.trace(position, 0, len(chain.steps))] == text


def test_batch_packs_operations_into_fewer_versions():
    steps = [{"op": "edit", "target": index, "text": f"Пункт {index}."} for index in range(6)]

    one_at_a_time, _, _, _ = build_from_script(PARAGRAPHS, steps, batch=1)
    packed, _, _, _ = build_from_script(PARAGRAPHS, steps, batch=3)

    assert len(one_at_a_time.steps) == 6
    assert len(packed.steps) == 2
    assert one_at_a_time.versions[-1] == packed.versions[-1]  # same end result


def test_loader_applies_every_script(tmp_path):
    write_script(tmp_path, [{"op": "edit", "target": 0, "text": "Заголовок."}])

    applied = load_scripts(tmp_path)

    assert len(applied) == 1
    assert applied[0].identifier == "c1"
    assert applied[0].depth == 1


def test_loader_ignores_scripts_without_a_contract(tmp_path):
    path = write_script(tmp_path, [{"op": "edit", "target": 0, "text": "x"}])
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["edit_scripts"][0]["contract_id"] = "no such contract"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    assert load_scripts(tmp_path) == []


def test_missing_directory_is_not_an_error(tmp_path):
    assert load_scripts(tmp_path / "missing") == []


# -- edit distribution ------------------------------------------------------


def test_observed_distribution_sums_to_one(tmp_path):
    write_script(
        tmp_path,
        [
            {"op": "edit", "target": 0, "text": "a"},
            {"op": "edit", "target": 1, "text": "b"},
            {"op": "delete", "target": 2},
        ],
    )
    distribution = observed_distribution(load_scripts(tmp_path))

    assert distribution["edit"] == pytest.approx(2 / 3)
    assert sum(distribution.values()) == pytest.approx(1.0)


def test_configured_distribution_is_normalised():
    assert sum(configured_distribution().values()) == pytest.approx(1.0)


def test_comparison_measures_total_variation(tmp_path):
    write_script(tmp_path, [{"op": "edit", "target": 0, "text": "a"}])
    comparison = compare_distributions(load_scripts(tmp_path))

    # a script of pure edits against a distribution with six classes
    assert 0.0 < comparison["total_variation"] <= 1.0


# -- control and full run ---------------------------------------------------


def test_control_group_matches_depth_of_the_external_chains(tmp_path):
    write_script(
        tmp_path,
        [{"op": "edit", "target": index % 4, "text": f"Пункт {index}."} for index in range(4)],
    )
    applied = load_scripts(tmp_path)

    control = control_group(applied)

    assert control  # measurements exist
    assert max(control) <= applied[0].depth


def test_bundled_scripts_load_and_stay_applicable():
    """Scripts shipped with the repository must apply without being repaired."""
    applied = load_scripts()

    assert len(applied) >= 4
    assert sum(item.skipped for item in applied) == 0


def test_full_run_writes_a_report(tmp_path):
    write_script(
        tmp_path,
        [
            {"op": "edit", "target": 0, "text": "Заголовок."},
            {"op": "insert", "position": 2, "text": "Новый пункт."},
            {"op": "delete", "target": 4},
        ],
    )
    paths = run(results_dir=tmp_path / "out", scripts_dir=tmp_path)
    report = paths["report"].read_text(encoding="utf-8")

    assert "Distribution of edit classes" in report
    assert "Batched mode" in report


def test_run_without_scripts_fails_loudly(tmp_path):
    with pytest.raises(RuntimeError, match="no edit scripts found"):
        run(results_dir=tmp_path, scripts_dir=tmp_path / "empty")
