"""Contracts and edit scripts that came from outside.

    sfi external

What this run adds to the previous ones. In the synthetic chains, both the
documents and the edits came from the same generator that the addressing scheme
was then measured against — both ends belonged to one author.

Here that dependency is removed: **what gets edited and in what order** comes
from an outside model, while **where each fragment went** is still known by
construction, because the operations are applied by this code. So the column is
called accuracy again, not agreement.

Two claims from the chain report are put to the test:

1. The distribution of edit classes ``EDIT_WEIGHTS``, which that report
   honestly labels an assumption. Here it gets an independent estimate.
2. Accuracy at depth — whether it matches what was measured on home-grown
   chains.

The second comparison needs a control or it reads wrongly. An external script
puts **exactly one** edit into each revision; the generator puts one to three,
so at equal depth the external chains are necessarily milder. A control group
is therefore measured alongside: own documents, own edit distribution, but the
same intensity and the same depth.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from .config import RESULTS_DIR
from .chain_benchmark import DEPTHS, measure, survival
from .chains import EDIT_WEIGHTS, build_chain
from .llm_chains import Applied, load_scripts, observed_distribution
from .methods import METHODS, Combined
from .report_llm import write_report
from .template_corpus import build_contract


#: How many script operations go into one revision in the second run.
#: The upper bound of the generator's ``edits_per_step``: comparison with the
#: chain experiment only means anything at comparable edit intensity.
BATCH = 3


def configured_distribution() -> dict[str, float]:
    """``EDIT_WEIGHTS`` as shares, so it compares directly with the observed one."""
    total = sum(EDIT_WEIGHTS.values())
    return {kind: weight / total for kind, weight in EDIT_WEIGHTS.items()}


def compare_distributions(applied: list[Applied]) -> dict:
    """How far the external script diverged from the assumed distribution."""
    observed = observed_distribution(applied)
    configured = configured_distribution()

    kinds = sorted(set(observed) | set(configured))
    rows = [
        {
            "kind": kind,
            "configured": configured.get(kind, 0.0),
            "observed": observed.get(kind, 0.0),
            "difference": observed.get(kind, 0.0) - configured.get(kind, 0.0),
        }
        for kind in kinds
    ]
    rows.sort(key=lambda row: -row["observed"])

    return {
        "rows": rows,
        # total divergence of the two distributions: half the L1 distance, i.e.
        # the share of probability mass that would have to be moved
        "total_variation": sum(abs(row["difference"]) for row in rows) / 2,
        "order_matches": [row["kind"] for row in rows if row["observed"] > 0][:3]
        == sorted(configured, key=lambda k: -configured[k])[:3],
    }


def control_group(
    applied: list[Applied],
    edits_per_step: tuple[int, int] = (1, 1),
    seed: int = 20260813,
) -> dict:
    """Home-grown chains at the same edit intensity as the external script.

    Without this control the comparison with the chain experiment reads wrongly.
    The generator puts one to three edits per revision, an external script
    exactly one, so its chains are milder at equal depth. The control equalises
    intensity, depth and chain count, leaving only the source of the content and
    the order of operations different.
    """
    rng = random.Random(seed)
    chains = [
        build_chain(
            list(build_contract(number + 1, rng).objects),
            length=item.depth,
            rng=rng,
            edits_per_step=edits_per_step,
        )
        for number, item in enumerate(applied)
    ]
    return measure(chains, Combined())


def compare_with_synthetic(measured: dict, control: dict, synthetic_path: Path) -> dict:
    """Accuracy at the same depths: external chains, control, and the earlier run."""
    synthetic = (
        json.loads(synthetic_path.read_text(encoding="utf-8"))
        .get("methods", {})
        .get("combined", {})
        if synthetic_path.exists()
        else {}
    )

    rows = []
    for depth in DEPTHS:
        ours = measured.get(depth, {}).get("stepwise", {})
        if not ours:
            continue
        matched = control.get(depth, {}).get("stepwise", {})
        previous = synthetic.get(str(depth), {}).get("stepwise", {})
        rows.append(
            {
                "depth": depth,
                "external": ours.get("accuracy"),
                "control": matched.get("accuracy"),
                "previous": previous.get("accuracy"),
                "difference": (
                    (ours.get("accuracy") or 0.0) - matched.get("accuracy")
                    if matched
                    else None
                ),
            }
        )
    return {"available": bool(rows), "previous_available": bool(synthetic), "rows": rows}


def run(results_dir: Path | None = None, scripts_dir: Path | None = None) -> dict[str, Path]:
    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    applied = load_scripts(scripts_dir)
    if not applied:
        raise RuntimeError(f"no edit scripts found in {scripts_dir or 'data/edit_scripts'}")

    print(f"· {len(applied)} chains from external scripts")
    chains = [item.chain for item in applied]

    methods: dict[str, dict] = {}
    for method in METHODS:
        print(f"· {method.name}")
        methods[method.name] = measure(chains, method)

    print("· address survival")
    lifetime = survival(chains, Combined())

    print("· control: home-grown chains at matched edit intensity")
    control = control_group(applied)

    print(f"· batched mode: {BATCH} edits per revision")
    batched = load_scripts(scripts_dir, batch=BATCH)
    batched_external = measure([item.chain for item in batched], Combined())
    batched_control = control_group(batched, edits_per_step=(1, BATCH))

    metrics = {
        "sources": [
            {
                "id": item.identifier,
                "kind": item.kind,
                "objects_first": len(item.chain.versions[0]),
                "objects_last": len(item.chain.versions[-1]),
                "depth": item.depth,
                "clamped_indices": item.clamped,
                "skipped_operations": item.skipped,
            }
            for item in applied
        ],
        "operations_total": sum(len(item.kinds) for item in applied),
        "clamped_total": sum(item.clamped for item in applied),
        "skipped_total": sum(item.skipped for item in applied),
        "distribution": compare_distributions(applied),
        "depths": list(DEPTHS),
        "methods": methods,
        "survival": lifetime,
        "control": control,
        "vs_synthetic": compare_with_synthetic(
            methods["combined"], control, results_dir / "chains.json"
        ),
        "batched": {
            "operations_per_version": BATCH,
            "depth": max((item.depth for item in batched), default=0),
            "external": batched_external,
            "control": batched_control,
        },
    }

    metrics_path = results_dir / "external_scripts.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = write_report(metrics, results_dir / "external_scripts.md")
    return {"metrics": metrics_path, "report": report_path}


def main() -> None:  # pragma: no cover
    paths = run()
    print(f"\nReport:  {paths['report']}")
    print(f"Metrics: {paths['metrics']}")


if __name__ == "__main__":  # pragma: no cover
    main()
