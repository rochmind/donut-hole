from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.services.certification_gate import (
    IssueCertificationEntry,
    SuiteGateStatus,
    can_close_issue,
    certification_blockers,
)


def test_issue_1_blocked_without_required_certification_fields() -> None:
    entry = IssueCertificationEntry(issue_id="1", status="resolved")
    suite = SuiteGateStatus(
        backend_passed=True,
        frontend_check_passed=True,
        frontend_unit_passed=True,
        frontend_e2e_passed=True,
        backend_coverage=82.0,
    )

    can_close, blockers = can_close_issue(entry, suite)

    assert can_close is False
    assert any("missing reproduction_steps" in blocker for blocker in blockers)
    assert any("missing expected_behavior" in blocker for blocker in blockers)
    assert any("missing actual_behavior" in blocker for blocker in blockers)
    assert any("missing test_evidence" in blocker for blocker in blockers)


def test_full_suite_gate_blocks_closure_when_any_suite_red() -> None:
    entry = IssueCertificationEntry(
        issue_id="7",
        status="resolved",
        reproduction_steps="step",
        expected_behavior="expected",
        actual_behavior="actual",
        test_evidence=["e2e/domains.spec.ts::merge"],
    )
    suite = SuiteGateStatus(
        backend_passed=True,
        frontend_check_passed=True,
        frontend_unit_passed=True,
        frontend_e2e_passed=False,
        backend_coverage=83.5,
    )

    can_close, blockers = can_close_issue(entry, suite)

    assert can_close is False
    assert "Frontend E2E suite is failing" in blockers


def test_gate_tracker_outputs_blockers_for_ui_consumption(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    change_dir = repo_root / "openspec" / "changes" / "issue-backlog-full-certification-2026q1"
    ledger_path = change_dir / "certification-ledger.json"
    suite_path = change_dir / "suite-gate-status.json"
    ui_status_path = repo_root / "frontend" / "static" / "certification-gate-status.json"

    original_ledger = ledger_path.read_text(encoding="utf-8")
    original_suite = suite_path.read_text(encoding="utf-8")
    original_ui = ui_status_path.read_text(encoding="utf-8") if ui_status_path.exists() else None

    try:
        ledger_payload = {
            "issues": [
                {
                    "issue_id": "1",
                    "status": "resolved",
                    "reproduction_steps": "",
                    "expected_behavior": "",
                    "actual_behavior": "",
                    "test_evidence": [],
                }
            ]
        }
        suite_payload = {
            "backend_passed": True,
            "frontend_check_passed": True,
            "frontend_unit_passed": True,
            "frontend_e2e_passed": False,
            "backend_coverage": 79.2,
            "coverage_target": 80.0,
        }

        ledger_path.write_text(json.dumps(ledger_payload, indent=2), encoding="utf-8")
        suite_path.write_text(json.dumps(suite_payload, indent=2), encoding="utf-8")

        result = subprocess.run(
            ["python", "backend/scripts/certification_gate_tracker.py"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )

        payload = json.loads(result.stdout)
        assert payload["ready_for_closure"] is False
        assert "1" in payload["blockers"]

        saved_ui = json.loads(ui_status_path.read_text(encoding="utf-8"))
        assert saved_ui["ready_for_closure"] is False
        assert "1" in saved_ui["blockers"]
    finally:
        ledger_path.write_text(original_ledger, encoding="utf-8")
        suite_path.write_text(original_suite, encoding="utf-8")
        if original_ui is None and ui_status_path.exists():
            ui_status_path.unlink()
        elif original_ui is not None:
            ui_status_path.write_text(original_ui, encoding="utf-8")


def test_certification_blocker_map_includes_suite_gate_for_all_entries() -> None:
    entries = [
        IssueCertificationEntry(
            issue_id="1",
            status="resolved",
            reproduction_steps="a",
            expected_behavior="b",
            actual_behavior="c",
            test_evidence=["t"],
        ),
        IssueCertificationEntry(
            issue_id="5",
            status="resolved",
            reproduction_steps="a",
            expected_behavior="b",
            actual_behavior="c",
            test_evidence=["t"],
        ),
    ]
    suite = SuiteGateStatus(
        backend_passed=False,
        frontend_check_passed=True,
        frontend_unit_passed=True,
        frontend_e2e_passed=True,
        backend_coverage=85.0,
    )

    blockers = certification_blockers(entries, suite)

    assert "1" in blockers
    assert "5" in blockers
    assert all("Backend suite is failing" in issue_blockers for issue_blockers in blockers.values())
