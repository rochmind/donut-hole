from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from coverage import Coverage, CoverageException

DEFAULT_REQUIRED_MODULES: list[str] = [
    "app/api/v1/domains.py",
    "app/api/v1/decisions.py",
    "app/api/v1/costs.py",
    "app/api/v1/stats.py",
    "app/api/v1/usage.py",
    "app/services/ingestion.py",
    "app/services/classification.py",
    "app/services/pricing.py",
    "app/services/export_service.py",
    "app/services/scheduler.py",
    "app/models/domain.py",
    "app/models/device_queries.py",
    "app/models/query_timeline.py",
    "app/models/classification_queue.py",
    "app/models/export_history.py",
    "app/models/llm_usage.py",
]

DEFAULT_COVERAGE_TARGET = 66.0


@dataclass(frozen=True)
class ModuleCoverage:
    path: Path
    statements: int
    missing: int

    @property
    def coverage(self) -> float:
        if self.statements == 0:
            return 0.0
        executed = self.statements - self.missing
        return 100.0 * (executed / self.statements)


@dataclass(frozen=True)
class ModuleCoverageSummary:
    relative_path: str
    statements: int
    missing: int
    coverage: float


@dataclass(frozen=True)
class CoverageGateEvaluation:
    overall_coverage: float
    total_statements: int
    total_missing: int
    target: float
    missing_modules: list[str]
    module_summary: list[ModuleCoverageSummary]


def _is_path_within(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except ValueError:
        return False


def collect_module_coverages(coverage_data: Path, backend_root: Path) -> list[ModuleCoverage]:
    if not coverage_data.exists():
        raise FileNotFoundError(f"Coverage data not found at {coverage_data}")

    cov = Coverage(data_file=str(coverage_data))
    cov.load()
    root_resolved = backend_root.resolve()
    module_coverages: list[ModuleCoverage] = []

    for measured in sorted(cov.get_data().measured_files()):
        file_path = Path(measured)
        try:
            resolved = file_path.resolve()
        except FileNotFoundError:
            continue

        if not _is_path_within(root_resolved, resolved):
            continue

        try:
            _, statements, _, missing, _ = cov.analysis2(str(resolved))
        except CoverageException:
            continue

        count_statements = len(statements)
        if count_statements == 0:
            continue

        module_coverages.append(
            ModuleCoverage(
                path=resolved,
                statements=count_statements,
                missing=len(missing),
            )
        )

    return module_coverages


def load_required_modules_from_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []

    value = json.loads(text)
    if not isinstance(value, list):
        raise ValueError("required modules file must contain a JSON list")

    return [str(item) for item in value]


def evaluate_required_modules(
    module_coverages: Iterable[ModuleCoverage],
    backend_root: Path,
    required_modules: Sequence[str],
    target: float,
) -> CoverageGateEvaluation:
    root_resolved = backend_root.resolve()
    module_map: dict[Path, ModuleCoverage] = {
        coverage.path.resolve(): coverage for coverage in module_coverages
    }

    total_statements = sum(coverage.statements for coverage in module_coverages)
    total_missing = sum(coverage.missing for coverage in module_coverages)
    if total_statements == 0:
        overall_coverage = 0.0
    else:
        overall_coverage = 100.0 * (1 - (total_missing / total_statements))

    summary: list[ModuleCoverageSummary] = []
    for coverage in sorted(module_coverages, key=lambda c: str(c.path)):
        try:
            relative = coverage.path.relative_to(root_resolved).as_posix()
        except ValueError:
            relative = coverage.path.as_posix()
        summary.append(
            ModuleCoverageSummary(
                relative_path=relative,
                statements=coverage.statements,
                missing=coverage.missing,
                coverage=coverage.coverage,
            )
        )

    missing_modules: list[str] = []
    seen: set[str] = set()

    for module in required_modules:
        candidate = Path(module)
        if not candidate.is_absolute():
            candidate = root_resolved / candidate
        else:
            candidate = candidate.resolve()

        display = (
            candidate.relative_to(root_resolved).as_posix()
            if _is_path_within(root_resolved, candidate)
            else str(candidate)
        )

        coverage = module_map.get(candidate)
        if coverage is None:
            reason = f"{display} (no coverage data)"
        elif coverage.coverage < target:
            reason = f"{display} ({coverage.coverage:.1f}% coverage)"
        else:
            continue

        if reason not in seen:
            missing_modules.append(reason)
            seen.add(reason)

    return CoverageGateEvaluation(
        overall_coverage=overall_coverage,
        total_statements=total_statements,
        total_missing=total_missing,
        target=target,
        missing_modules=missing_modules,
        module_summary=summary,
    )


__all__ = [
    "ModuleCoverage",
    "CoverageGateEvaluation",
    "ModuleCoverageSummary",
    "collect_module_coverages",
    "evaluate_required_modules",
    "load_required_modules_from_file",
    "DEFAULT_REQUIRED_MODULES",
    "DEFAULT_COVERAGE_TARGET",
]
