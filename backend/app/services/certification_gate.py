from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


REQUIRED_ISSUE_FIELDS = (
    "reproduction_steps",
    "expected_behavior",
    "actual_behavior",
    "test_evidence",
)


@dataclass
class IssueCertificationEntry:
    issue_id: str
    status: str
    reproduction_steps: str = ""
    expected_behavior: str = ""
    actual_behavior: str = ""
    test_evidence: list[str] | None = None

    def blockers(self) -> list[str]:
        blockers: list[str] = []
        if self.status != "resolved":
            blockers.append(f"Issue {self.issue_id} is not resolved")
            return blockers

        if not self.reproduction_steps.strip():
            blockers.append(f"Issue {self.issue_id} missing reproduction_steps")
        if not self.expected_behavior.strip():
            blockers.append(f"Issue {self.issue_id} missing expected_behavior")
        if not self.actual_behavior.strip():
            blockers.append(f"Issue {self.issue_id} missing actual_behavior")
        if not self.test_evidence:
            blockers.append(f"Issue {self.issue_id} missing test_evidence")

        return blockers


@dataclass
class SuiteGateStatus:
    backend_passed: bool
    frontend_check_passed: bool
    frontend_unit_passed: bool
    frontend_e2e_passed: bool
    backend_coverage: float
    coverage_target: float = 80.0

    def blockers(self) -> list[str]:
        blockers: list[str] = []
        if not self.backend_passed:
            blockers.append("Backend suite is failing")
        if not self.frontend_check_passed:
            blockers.append("Frontend type/check suite is failing")
        if not self.frontend_unit_passed:
            blockers.append("Frontend unit suite is failing")
        if not self.frontend_e2e_passed:
            blockers.append("Frontend E2E suite is failing")
        if self.backend_coverage < self.coverage_target:
            blockers.append(
                f"Backend coverage {self.backend_coverage:.2f}% is below {self.coverage_target:.2f}%"
            )
        return blockers


def can_close_issue(
    entry: IssueCertificationEntry,
    suite_status: SuiteGateStatus,
) -> tuple[bool, list[str]]:
    blockers = [*entry.blockers(), *suite_status.blockers()]
    return len(blockers) == 0, blockers


def certification_blockers(
    entries: Iterable[IssueCertificationEntry],
    suite_status: SuiteGateStatus,
) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    suite_blockers = suite_status.blockers()

    for entry in entries:
        issue_blockers = entry.blockers()
        if issue_blockers or suite_blockers:
            results[entry.issue_id] = [*issue_blockers, *suite_blockers]

    return results
