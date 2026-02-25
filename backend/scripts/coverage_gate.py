from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from app.services.coverage_gate import (
    DEFAULT_COVERAGE_TARGET,
    DEFAULT_REQUIRED_MODULES,
    CoverageGateEvaluation,
    collect_module_coverages,
    evaluate_required_modules,
    load_required_modules_from_file,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate the backend coverage gate and report missing modules."
    )
    parser.add_argument(
        "--coverage-data",
        type=Path,
        help="Path to the coverage data file (.coverage).",
    )
    parser.add_argument(
        "--target",
        type=float,
        default=DEFAULT_COVERAGE_TARGET,
        help="Coverage target threshold (percentage).",
    )
    parser.add_argument(
        "--required-module",
        dest="required_modules",
        action="append",
        default=[],
        help="Additional module (relative to backend root) that must report coverage.",
    )
    parser.add_argument(
        "--required-modules-file",
        type=Path,
        help="JSON file that contains an array of module paths to check.",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        help="Optional path to store a JSON summary of the coverage gate.",
    )
    parser.add_argument(
        "--status-path",
        type=Path,
        help="Optional suite gate status JSON file to update with coverage metrics.",
    )
    return parser.parse_args()


def _combine_required_modules(extras: Sequence[str], extras_file: Path | None) -> list[str]:
    combined: list[str] = [*DEFAULT_REQUIRED_MODULES]
    if extras:
        combined.extend(extras)
    if extras_file:
        combined.extend(load_required_modules_from_file(extras_file))
    # Maintain order while removing duplicates
    return list(dict.fromkeys(combined))


def _print_summary(evaluation: CoverageGateEvaluation) -> None:
    print(f"Backend coverage: {evaluation.overall_coverage:.2f}% (target {evaluation.target:.2f}%)")
    if evaluation.missing_modules:
        print("Modules below coverage target or not measured:")
        for module in evaluation.missing_modules:
            print(f"  - {module}")
    else:
        print("All required modules meet the coverage target.")


def _serialize_evaluation(evaluation: CoverageGateEvaluation) -> dict:
    return {
        "backend_coverage": evaluation.overall_coverage,
        "coverage_target": evaluation.target,
        "total_statements": evaluation.total_statements,
        "total_missing": evaluation.total_missing,
        "missing_modules": evaluation.missing_modules,
        "module_summary": [
            {
                "path": summary.relative_path,
                "coverage": summary.coverage,
                "statements": summary.statements,
                "missing": summary.missing,
            }
            for summary in evaluation.module_summary
        ],
    }


def _write_summary(path: Path, evaluation: CoverageGateEvaluation) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_serialize_evaluation(evaluation), indent=2), encoding="utf-8")


def _update_status(path: Path, evaluation: CoverageGateEvaluation) -> None:
    data: dict | Sequence = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    if not isinstance(data, dict):
        data = {}

    data["backend_coverage"] = evaluation.overall_coverage
    data["coverage_target"] = evaluation.target
    data["backend_missing_modules"] = evaluation.missing_modules

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> int:
    backend_root = Path(__file__).resolve().parents[1]
    args = parse_args()
    coverage_file = args.coverage_data or backend_root / ".coverage"
    required_modules = _combine_required_modules(args.required_modules, args.required_modules_file)

    try:
        module_coverages = collect_module_coverages(coverage_file, backend_root)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    evaluation = evaluate_required_modules(
        module_coverages=module_coverages,
        backend_root=backend_root,
        required_modules=required_modules,
        target=args.target,
    )

    _print_summary(evaluation)

    if args.summary:
        _write_summary(args.summary, evaluation)
    if args.status_path:
        _update_status(args.status_path, evaluation)

    return 0 if evaluation.overall_coverage >= args.target else 1


if __name__ == "__main__":
    raise SystemExit(main())
