"""Report generation for compliance analysis results."""
from pathlib import Path
from typing import Optional
import json

from .aggregator import AnalysisSummary
from ..plan_analyzer.check_result import CheckResult, CheckStatus
from ..code_parser.requirement import CodeRequirement


class ReportGenerator:
    """Generate human-readable reports from analysis results."""

    def generate_text_report(
        self,
        summary: AnalysisSummary,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
        output_path: Optional[Path] = None,
    ) -> str:
        """Generate plain text report."""
        req_map = {r.check_id: r for r in requirements}

        lines = [
            "=" * 70,
            "BUILDING CODE COMPLIANCE REPORT",
            "=" * 70,
            "",
            f"Overall Risk Score: {summary.risk_score:.1%} ({summary.risk_level})",
            "",
            f"Total Checks: {summary.total_checks}",
            f"  Passed:            {summary.passed:3d}  \u2713",
            f"  Failed:            {summary.failed:3d}  \u2717",
            f"  Insufficient Info: {summary.insufficient_info:3d}  ?",
            "",
        ]

        if summary.critical_failures:
            lines.append("-" * 70)
            lines.append("CRITICAL FAILURES (Life Safety Issues)")
            lines.append("-" * 70)
            for r in summary.critical_failures:
                req = req_map.get(r.check_id)
                section = req.section if req else r.check_id
                lines.append(f"\n[\u2717] Section {section}")
                lines.append(f"    {r.evidence}")
                if r.suggested_fix:
                    lines.append(f"    FIX: {r.suggested_fix}")
                lines.append(f"    Risk of citation: {r.risk_of_citation:.0%}")

        if summary.high_failures:
            lines.append("")
            lines.append("-" * 70)
            lines.append("HIGH SEVERITY FAILURES")
            lines.append("-" * 70)
            for r in summary.high_failures:
                req = req_map.get(r.check_id)
                section = req.section if req else r.check_id
                lines.append(f"\n[\u2717] Section {section}")
                lines.append(f"    {r.evidence}")
                if r.suggested_fix:
                    lines.append(f"    FIX: {r.suggested_fix}")

        # Other failures
        other_failures = [
            r
            for r in summary.all_failures
            if r not in summary.critical_failures and r not in summary.high_failures
        ]
        if other_failures:
            lines.append("")
            lines.append("-" * 70)
            lines.append("OTHER FAILURES")
            lines.append("-" * 70)
            for r in other_failures:
                req = req_map.get(r.check_id)
                section = req.section if req else r.check_id
                lines.append(f"[\u2717] {section}: {r.evidence[:80]}...")

        # Insufficient info items
        insufficient = [r for r in results if r.status == CheckStatus.INSUFFICIENT_INFO]
        if insufficient:
            lines.append("")
            lines.append("-" * 70)
            lines.append("ITEMS REQUIRING ADDITIONAL INFORMATION")
            lines.append("-" * 70)
            for r in insufficient[:10]:  # Limit to first 10
                req = req_map.get(r.check_id)
                section = req.section if req else r.check_id
                lines.append(f"[?] {section}: {r.evidence[:60]}...")
            if len(insufficient) > 10:
                lines.append(f"    ... and {len(insufficient) - 10} more")

        lines.append("")
        lines.append("=" * 70)

        report = "\n".join(lines)

        if output_path:
            output_path.write_text(report)

        return report

    def generate_json_report(
        self,
        summary: AnalysisSummary,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> dict:
        """Generate JSON report for programmatic use."""
        req_map = {r.check_id: r for r in requirements}

        return {
            "summary": {
                "risk_score": summary.risk_score,
                "risk_level": summary.risk_level,
                "total_checks": summary.total_checks,
                "passed": summary.passed,
                "failed": summary.failed,
                "insufficient_info": summary.insufficient_info,
            },
            "results": [
                {
                    **r.to_dict(),
                    "section": req_map[r.check_id].section if r.check_id in req_map else None,
                    "severity": (
                        req_map[r.check_id].severity.name.lower()
                        if r.check_id in req_map
                        else None
                    ),
                }
                for r in results
            ],
        }

    def generate_html_report(
        self,
        summary: AnalysisSummary,
        results: list[CheckResult],
        requirements: list[CodeRequirement],
    ) -> str:
        """Generate interactive HTML report with expandable details."""
        req_map = {r.check_id: r for r in requirements}

        # Determine risk color
        if summary.risk_score >= 0.7:
            risk_color = "#dc3545"  # red
        elif summary.risk_score >= 0.4:
            risk_color = "#ffc107"  # yellow
        else:
            risk_color = "#28a745"  # green

        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Building Code Compliance Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 900px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 2px solid #eee; padding-bottom: 10px; }}
        .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin: 20px 0; }}
        .stat {{ background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; }}
        .stat-value {{ font-size: 32px; font-weight: bold; }}
        .stat-label {{ color: #666; font-size: 14px; margin-top: 5px; }}
        .risk-score {{ background: {risk_color}; color: white; }}
        .pass {{ color: #28a745; }}
        .fail {{ color: #dc3545; }}
        .unknown {{ color: #6c757d; }}
        details {{ margin: 10px 0; border: 1px solid #ddd; border-radius: 4px; }}
        summary {{ padding: 15px; cursor: pointer; background: #f8f9fa; }}
        summary:hover {{ background: #e9ecef; }}
        .detail-content {{ padding: 15px; }}
        .evidence {{ background: #f8f9fa; padding: 10px; border-radius: 4px; margin: 10px 0; }}
        .fix {{ background: #d4edda; padding: 10px; border-radius: 4px; margin: 10px 0; }}
        .section {{ margin: 30px 0; }}
        .section-title {{ font-size: 18px; font-weight: bold; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 1px solid #eee; }}
        .status-icon {{ font-size: 18px; margin-right: 10px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Building Code Compliance Report</h1>

        <div class="summary">
            <div class="stat risk-score">
                <div class="stat-value">{summary.risk_score:.0%}</div>
                <div class="stat-label">Risk Score</div>
            </div>
            <div class="stat">
                <div class="stat-value pass">{summary.passed}</div>
                <div class="stat-label">Passed</div>
            </div>
            <div class="stat">
                <div class="stat-value fail">{summary.failed}</div>
                <div class="stat-label">Failed</div>
            </div>
            <div class="stat">
                <div class="stat-value unknown">{summary.insufficient_info}</div>
                <div class="stat-label">Needs Info</div>
            </div>
        </div>
"""

        # Critical failures section
        if summary.critical_failures:
            html += """
        <div class="section">
            <div class="section-title fail">Critical Failures (Life Safety)</div>
"""
            for r in summary.critical_failures:
                req = req_map.get(r.check_id)
                section = req.section if req else r.check_id
                req_text = req.requirement_text if req else ""
                html += f"""
            <details>
                <summary><span class="status-icon fail">\u2717</span> Section {section}</summary>
                <div class="detail-content">
                    <p><strong>Requirement:</strong> {req_text}</p>
                    <div class="evidence"><strong>Finding:</strong> {r.evidence}</div>
                    {"<div class='fix'><strong>Suggested Fix:</strong> " + r.suggested_fix + "</div>" if r.suggested_fix else ""}
                    <p>Confidence: {r.confidence:.0%} | Risk of Citation: {r.risk_of_citation:.0%}</p>
                </div>
            </details>
"""
            html += "</div>"

        # All results
        html += """
        <div class="section">
            <div class="section-title">All Checks</div>
"""
        for r in sorted(results, key=lambda x: (x.status.value, x.check_id)):
            req = req_map.get(r.check_id)
            section = req.section if req else r.check_id
            status_class = {"pass": "pass", "fail": "fail", "insufficient_info": "unknown"}[
                r.status.value
            ]
            icon = {
                "pass": "\u2713",
                "fail": "\u2717",
                "insufficient_info": "?",
            }[r.status.value]

            html += f"""
            <details>
                <summary><span class="status-icon {status_class}">{icon}</span> {section}</summary>
                <div class="detail-content">
                    <div class="evidence">{r.evidence}</div>
                    {"<div class='fix'><strong>Fix:</strong> " + r.suggested_fix + "</div>" if r.suggested_fix else ""}
                </div>
            </details>
"""

        html += """
        </div>
    </div>
</body>
</html>"""

        return html
