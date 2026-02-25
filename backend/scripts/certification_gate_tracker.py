from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.certification_gate import (
    IssueCertificationEntry,
    SuiteGateStatus,
    certification_blockers,
)


def load_entries(data: dict) -> list[IssueCertificationEntry]:
    entries: list[IssueCertificationEntry] = []
    for raw in data.get("issues", []):
        entries.append(
            IssueCertificationEntry(
                issue_id=str(raw.get("issue_id", "")),
                status=str(raw.get("status", "open")),
                reproduction_steps=str(raw.get("reproduction_steps", "")),
                expected_behavior=str(raw.get("expected_behavior", "")),
                actual_behavior=str(raw.get("actual_behavior", "")),
                test_evidence=list(raw.get("test_evidence", [])),
            )
        )
    return entries


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ledger_path = (
        root
        / "openspec"
        / "changes"
        / "issue-backlog-full-certification-2026q1"
        / "certification-ledger.json"
    )
    status_path = (
        root
        / "openspec"
        / "changes"
        / "issue-backlog-full-certification-2026q1"
        / "suite-gate-status.json"
    )
    ui_path = root / "frontend" / "static" / "certification-gate-status.json"

    if not ledger_path.exists() or not status_path.exists():
        raise SystemExit("Missing certification-ledger.json or suite-gate-status.json")

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    status = json.loads(status_path.read_text(encoding="utf-8"))

    suite_status = SuiteGateStatus(
        backend_passed=bool(status.get("backend_passed", False)),
        frontend_check_passed=bool(status.get("frontend_check_passed", False)),
        frontend_unit_passed=bool(status.get("frontend_unit_passed", False)),
        frontend_e2e_passed=bool(status.get("frontend_e2e_passed", False)),
        backend_coverage=float(status.get("backend_coverage", 0.0)),
        coverage_target=float(status.get("coverage_target", 80.0)),
    )

    issues = load_entries(ledger)
    blockers = certification_blockers(issues, suite_status)

    payload = {
        "ready_for_closure": len(blockers) == 0,
        "issue_count": len(issues),
        "blockers": blockers,
    }

    ui_path.parent.mkdir(parents=True, exist_ok=True)
    ui_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
