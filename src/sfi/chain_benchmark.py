"""Address transfer along a chain of revisions: does error accumulate?

    sfi chains

Three questions a single pair of revisions cannot ask:

1. **Drift.** How does accuracy fall with the depth of the chain?
2. **Stepwise versus direct.** Carrying an address A→B→…→Z and transferring it
   A→Z are different computations. The divergence between them is the
   accumulated error.
3. **Survival.** What share of addresses reach revision k without turning into
   a refusal.

Ground truth comes from how the chain was built, not from a heuristic: every
edit recorded where each fragment went.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .config import RESULTS_DIR
from .chains import Chain, build_chains, edit_distribution
from .methods import METHODS, Combined, Method
from .report_chains import write_report

DEPTHS = (1, 2, 3, 5, 8, 12)


def _transform_chain(
    method: Method, chain: Chain, start: int, target: int, depth: int, stepwise: bool
) -> int | None:
    """Carry an address across ``depth`` revisions, stepwise or in one jump."""
    if not stepwise:
        index = method.build(chain.versions[start + depth])
        coordinate = method.coordinate(chain.versions[start], target)
        return method.transform(coordinate, index).position

    position: int | None = target
    for version in range(start, start + depth):
        if position is None:
            return None
        index = method.build(chain.versions[version + 1])
        coordinate = method.coordinate(chain.versions[version], position)
        position = method.transform(coordinate, index).position
    return position


def measure(chains: list[Chain], method: Method, sample_step: int = 2) -> dict:
    by_depth: dict[int, Counter] = defaultdict(Counter)
    disagreements: Counter = Counter()

    for chain in chains:
        source = chain.versions[0]
        for target in range(0, len(source), sample_step):
            truth_alive = True
            for depth in DEPTHS:
                if depth >= len(chain.versions):
                    continue
                truth = chain.trace(target, 0, depth)
                bucket = by_depth[depth]
                bucket["cases"] += 1
                if truth is None:
                    truth_alive = False
                    bucket["truth_deleted"] += 1

                direct = _transform_chain(method, chain, 0, target, depth, stepwise=False)
                stepwise = _transform_chain(method, chain, 0, target, depth, stepwise=True)

                for name, answer in (("direct", direct), ("stepwise", stepwise)):
                    if answer is None:
                        bucket[f"{name}_refused"] += 1
                        bucket[f"{name}_correct"] += truth is None
                    else:
                        bucket[f"{name}_answered"] += 1
                        bucket[f"{name}_correct"] += answer == truth

                if direct != stepwise:
                    bucket["paths_disagree"] += 1
                    disagreements[depth] += 1

    table = {}
    for depth, bucket in sorted(by_depth.items()):
        cases = bucket["cases"]
        table[depth] = {
            "cases": cases,
            "truth_deleted_share": bucket["truth_deleted"] / cases if cases else 0.0,
            "direct": {
                "answered": bucket["direct_answered"] / cases if cases else 0.0,
                "accuracy": bucket["direct_correct"] / cases if cases else 0.0,
            },
            "stepwise": {
                "answered": bucket["stepwise_answered"] / cases if cases else 0.0,
                "accuracy": bucket["stepwise_correct"] / cases if cases else 0.0,
            },
            "paths_disagree": bucket["paths_disagree"] / cases if cases else 0.0,
        }
    return table


def survival(chains: list[Chain], method: Method, sample_step: int = 2) -> dict:
    """Share of addresses alive at revision k, among fragments that still exist."""
    rows: dict[int, Counter] = defaultdict(Counter)
    for chain in chains:
        for target in range(0, len(chain.versions[0]), sample_step):
            for depth in DEPTHS:
                if depth >= len(chain.versions):
                    continue
                truth = chain.trace(target, 0, depth)
                if truth is None:
                    continue  # the fragment is gone; nothing to expect
                rows[depth]["alive"] += 1
                answer = _transform_chain(method, chain, 0, target, depth, stepwise=True)
                rows[depth]["resolved"] += answer is not None
                rows[depth]["correct"] += answer == truth
    return {
        depth: {
            "objects_still_alive": bucket["alive"],
            "address_resolved": bucket["resolved"] / bucket["alive"] if bucket["alive"] else 0.0,
            "address_correct": bucket["correct"] / bucket["alive"] if bucket["alive"] else 0.0,
        }
        for depth, bucket in sorted(rows.items())
    }


def run(results_dir: Path | None = None, chains_count: int = 20, length: int = 12) -> dict[str, Path]:
    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    print(f"· building {chains_count} chains of {length} revisions")
    chains = build_chains(chains_count, length)

    metrics: dict = {
        "chains": chains_count,
        "versions_per_chain": length + 1,
        "objects_in_first_version": len(chains[0].versions[0]),
        "edit_distribution_applied": edit_distribution(chains),
        "edit_weights_configured": dict(
            sorted(__import__("sfi.chains", fromlist=["EDIT_WEIGHTS"]).EDIT_WEIGHTS.items())
        ),
        "depths": list(DEPTHS),
        "methods": {},
        "survival": {},
    }

    for method in METHODS:
        print(f"· {method.name}")
        metrics["methods"][method.name] = measure(chains, method)

    print("· address survival")
    metrics["survival"] = survival(chains, Combined())

    metrics_path = results_dir / "chains.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = write_report(metrics, results_dir / "chains.md")
    return {"metrics": metrics_path, "report": report_path}


def main() -> None:  # pragma: no cover
    paths = run()
    print(f"\nReport:  {paths['report']}")
    print(f"Metrics: {paths['metrics']}")


if __name__ == "__main__":  # pragma: no cover
    main()
