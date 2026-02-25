from __future__ import annotations

from pathlib import Path

import pytest

from app.services.coverage_gate import ModuleCoverage, evaluate_required_modules


def test_reports_unmeasured_module_as_missing() -> None:
    root = Path(__file__).resolve().parents[1]
    evaluation = evaluate_required_modules(
        module_coverages=[
            ModuleCoverage(path=root / "app/api/v1/domains.py", statements=10, missing=0)
        ],
        backend_root=root,
        required_modules=["app/api/v1/domains.py", "app/api/v1/decisions.py"],
        target=80.0,
    )

    assert evaluation.overall_coverage == 100.0
    assert evaluation.missing_modules == ["app/api/v1/decisions.py (no coverage data)"]
    assert evaluation.module_summary[0].relative_path == "app/api/v1/domains.py"


def test_flags_low_coverage_and_reports_summary() -> None:
    root = Path(__file__).resolve().parents[1]
    module_coverages = [
        ModuleCoverage(path=root / "app/api/v1/domains.py", statements=10, missing=2),
        ModuleCoverage(path=root / "app/api/v1/decisions.py", statements=5, missing=5),
    ]

    evaluation = evaluate_required_modules(
        module_coverages=module_coverages,
        backend_root=root,
        required_modules=["app/api/v1/domains.py", "app/api/v1/decisions.py"],
        target=80.0,
    )

    assert evaluation.overall_coverage == pytest.approx(53.333333, abs=1e-3)
    assert any("decisions.py" in entry for entry in evaluation.missing_modules)
    assert len(evaluation.module_summary) == 2
