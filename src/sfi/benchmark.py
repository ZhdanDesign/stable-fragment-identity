"""Address transfer between two revisions, and what it costs.

    sfi scenarios

Ten classes of edit applied to a corpus of contracts, where the correct answer
is known by construction rather than inferred.

The success criterion comes from how the problem is posed: not recall on its
own, but whether the address can be transformed **without reading the whole new
document**. That is why the column that matters in every table is fragments
read per query.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .config import RESULTS_DIR
from .methods import METHODS, Method
from .report import write_report
from .scenarios import SCENARIOS, Case, objects_of

CONTRACT_CORPUS = Path("data/contracts")


def contract_documents(corpus: Path | None = None) -> list[list[str]]:
    documents = []
    for path in sorted((corpus or CONTRACT_CORPUS).glob("*.md")):
        items = objects_of(path.read_text(encoding="utf-8"))
        if len(items) >= 8:
            documents.append(items)
    return documents


def run_case(method: Method, case: Case) -> dict:
    index = method.build(case.after)
    coordinate = method.coordinate(case.before, case.target)
    answer = method.transform(coordinate, index)

    if case.expected is None:
        correct = answer.position is None
    else:
        correct = answer.position == case.expected

    return {
        "answered": answer.position is not None,
        "correct": correct,
        "confidence": answer.confidence,
        "reads": answer.reads,
        "build_reads": index.reads_to_build,
        "objects_in_after": len(case.after),
        "bytes_stored": index.bytes_stored,
    }


def controlled(seed: int = 20260812, repeats: int = 3, corpus: Path | None = None) -> dict:
    documents = contract_documents(corpus)
    rng = random.Random(seed)
    per_scenario: dict[str, dict[str, Counter]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    cases = 0

    for items in documents:
        for scenario in SCENARIOS:
            for _ in range(repeats):
                target = rng.randrange(len(items))
                case = scenario(items, target, rng)
                cases += 1
                for method in METHODS:
                    result = run_case(method, case)
                    bucket = per_scenario[case.scenario][method.name]
                    bucket["cases"] += 1
                    bucket["answered"] += result["answered"]
                    bucket["correct"] += result["correct"]
                    bucket["reads"] += result["reads"]
                    bucket["objects"] += result["objects_in_after"]
                    bucket[f"conf_{result['confidence']}"] += 1

    table: dict[str, dict] = {}
    for scenario, methods in per_scenario.items():
        table[scenario] = {}
        for name, bucket in methods.items():
            total = bucket["cases"]
            table[scenario][name] = {
                "cases": total,
                "accuracy": bucket["correct"] / total if total else 0.0,
                "answered": bucket["answered"] / total if total else 0.0,
                "reads_per_query": bucket["reads"] / total if total else 0.0,
                "objects_per_document": bucket["objects"] / total if total else 0.0,
                "read_fraction": (
                    bucket["reads"] / bucket["objects"] if bucket["objects"] else 0.0
                ),
                "exact": bucket["conf_exact"] / total if total else 0.0,
                "probable": bucket["conf_probable"] / total if total else 0.0,
                "refused": bucket["conf_refused"] / total if total else 0.0,
            }
    return {"documents": len(documents), "cases": cases, "scenarios": table}


def run_benchmark(results_dir: Path | None = None, corpus: Path | None = None) -> dict[str, Path]:
    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    print("· controlled scenarios on the contract corpus")
    metrics = {"controlled": controlled(corpus=corpus)}

    metrics_path = results_dir / "scenarios.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = write_report(metrics, results_dir / "scenarios.md")
    return {"metrics": metrics_path, "report": report_path}


def main() -> None:  # pragma: no cover
    paths = run_benchmark()
    print(f"\nReport:  {paths['report']}")
    print(f"Metrics: {paths['metrics']}")


if __name__ == "__main__":  # pragma: no cover
    main()
