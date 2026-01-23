"""Aggregator for collecting and summarizing compliance check results."""
from dataclasses import dataclass
from typing import Optional

from ..code_parser.requirement import CodeRequirement, Severity
from ..plan_analyzer.check_result import CheckResult, CheckStatus
from .risk_calculator import RiskCalculator


@dataclass
class AnalysisSummary:
    """Summary of compliance analysis results."""

    total_checks: int
    passed: int
    failed: int
    insufficient_info: int
    risk_score: float  # 0.0 to 1.0
    critical_failures: list[CheckResult]
    high_failures: list[CheckResult]
    all_failures: list[CheckResult]

    @property
    def pass_rate(self) -> float:
        """Percentage of checks that passed."""
        if self.total_checks == 0:
            return 0.0
        return self.passed / self.total_checks

    @property
    def risk_level(self) -> str:
        """Human-readable risk level."""
        if self.risk_score >= 0.7:
            return "HIGH"
        elif self.risk_score >= 0.4:
            return "MEDIUM"
        elif self.risk_score >= 0.1:
            return "LOW"
        return "MINIMAL"


class Aggregator:
    """Collect and summarize analysis results."""

    def __init__(self):
        self.risk_calculator = RiskCalculator()

    def aggregate(
        self,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> AnalysisSummary:
        """Aggregate check results into summary."""
        passed = [r for r in results if r.status == CheckStatus.PASS]
        failed = [r for r in results if r.status == CheckStatus.FAIL]
        insufficient = [r for r in results if r.status == CheckStatus.INSUFFICIENT_INFO]

        risk_score = self.risk_calculator.calculate_risk_score(results, requirements)

        # Build lookup for requirement severity
        req_map = {r.check_id: r for r in requirements}

        # Get critical and high severity failures
        critical = [
            r
            for r in failed
            if req_map.get(r.check_id) and req_map[r.check_id].severity == Severity.CRITICAL
        ]
        high = [
            r
            for r in failed
            if req_map.get(r.check_id) and req_map[r.check_id].severity == Severity.HIGH
        ]

        return AnalysisSummary(
            total_checks=len(results),
            passed=len(passed),
            failed=len(failed),
            insufficient_info=len(insufficient),
            risk_score=risk_score,
            critical_failures=critical,
            high_failures=high,
            all_failures=failed,
        )

    def group_by_chapter(
        self,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> dict[str, list[CheckResult]]:
        """Group results by IBC chapter."""
        req_map = {r.check_id: r for r in requirements}
        grouped: dict[str, list[CheckResult]] = {}

        for result in results:
            req = req_map.get(result.check_id)
            chapter = req.chapter if req else "Unknown"
            if chapter not in grouped:
                grouped[chapter] = []
            grouped[chapter].append(result)

        return grouped
