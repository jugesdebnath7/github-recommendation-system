# src/github_recommender/guardrails/validation_report.py

"""Structured reporting for training data validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ValidationSeverity(str, Enum):
    """Validation issue severity."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True)
class ValidationIssue:
    """Represent an individual validation issue."""

    code: str
    message: str
    severity: ValidationSeverity
    entity: str | None = None
    table: str | None = None
    field: str | None = None
    record_index: int | None = None


@dataclass
class ValidationReport:
    """Aggregate training data validation results."""

    issues: list[ValidationIssue] = field(default_factory=list)
    total_checks: int = 0
    passed_checks: int = 0

    def add_check(self, passed: bool) -> None:
        """Record the outcome of a validation check."""
        self.total_checks += 1

        if passed:
            self.passed_checks += 1

    def add_issue(
        self,
        issue: ValidationIssue,
    ) -> None:
        """Record a validation issue."""
        self.issues.append(issue)

    @property
    def errors(self) -> list[ValidationIssue]:
        """Return blocking errors."""
        return [
            issue
            for issue in self.issues
            if issue.severity in {
                ValidationSeverity.ERROR,
                ValidationSeverity.CRITICAL,
            }
        ]

    @property
    def warnings(self) -> list[ValidationIssue]:
        """Return non-blocking warnings."""
        return [
            issue
            for issue in self.issues
            if issue.severity == ValidationSeverity.WARNING
        ]

    @property
    def is_valid(self) -> bool:
        """Return whether validation passed."""
        return not self.errors

    @property
    def failed_checks(self) -> int:
        """Return the number of failed checks."""
        return self.total_checks - self.passed_checks

    def to_dict(self) -> dict[str, object]:
        """Convert the report into a serializable dictionary."""
        return {
            "is_valid": self.is_valid,
            "total_checks": self.total_checks,
            "passed_checks": self.passed_checks,
            "failed_checks": self.failed_checks,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "issues": [
                {
                    "code": issue.code,
                    "message": issue.message,
                    "severity": issue.severity.value,
                    "entity": issue.entity,
                    "table": issue.table,
                    "field": issue.field,
                    "record_index": issue.record_index,
                }
                for issue in self.issues
            ],
        }