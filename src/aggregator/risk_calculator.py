"""Risk score calculation for compliance results."""
from ..plan_analyzer.check_result import CheckResult, CheckStatus
from ..code_parser.requirement import CodeRequirement, Severity


class RiskCalculator:
    """Calculate weighted risk scores from check results."""

    SEVERITY_WEIGHTS = {
        Severity.CRITICAL: 4.0,
        Severity.HIGH: 3.0,
        Severity.MEDIUM: 2.0,
        Severity.LOW: 1.0,
    }

    def calculate_risk_score(
        self,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> float:
        """
        Calculate overall risk score.

        Formula: sum(severity_weight * risk_of_citation) / max_possible_score
        Returns: 0.0 (no risk) to 1.0 (maximum risk)
        """
        req_map = {r.check_id: r for r in requirements}

        total_weighted_risk = 0.0
        max_possible = 0.0

        for result in results:
            req = req_map.get(result.check_id)
            if not req:
                continue

            weight = self.SEVERITY_WEIGHTS.get(req.severity, 1.0)
            max_possible += weight

            if result.status == CheckStatus.FAIL:
                total_weighted_risk += weight * result.risk_of_citation
            elif result.status == CheckStatus.INSUFFICIENT_INFO:
                # Partial risk for unknowns - they might be violations
                total_weighted_risk += weight * result.risk_of_citation * 0.3

        if max_possible == 0:
            return 0.0

        return total_weighted_risk / max_possible

    def get_risk_breakdown(
        self,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> dict[str, float]:
        """Get risk breakdown by severity level."""
        req_map = {r.check_id: r for r in requirements}
        breakdown: dict[str, float] = {
            "critical": 0.0,
            "high": 0.0,
            "medium": 0.0,
            "low": 0.0,
        }
        counts: dict[str, int] = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
        }

        for result in results:
            req = req_map.get(result.check_id)
            if not req:
                continue

            severity_name = req.severity.name.lower()
            counts[severity_name] += 1

            if result.status == CheckStatus.FAIL:
                breakdown[severity_name] += result.risk_of_citation
            elif result.status == CheckStatus.INSUFFICIENT_INFO:
                breakdown[severity_name] += result.risk_of_citation * 0.3

        # Normalize by count
        for key in breakdown:
            if counts[key] > 0:
                breakdown[key] /= counts[key]

        return breakdown
