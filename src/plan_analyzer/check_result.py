"""Data models for compliance check results."""
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Optional
import json


class CheckStatus(Enum):
    """Result status for a compliance check."""

    PASS = "pass"
    FAIL = "fail"
    INSUFFICIENT_INFO = "insufficient_info"

    def __str__(self) -> str:
        return self.value


@dataclass
class CheckResult:
    """Result of checking a single code requirement against a plan."""

    check_id: str
    status: CheckStatus
    confidence: float  # 0.0 to 1.0
    evidence: str  # Description of what was observed
    risk_of_citation: float  # 0.0 to 1.0 (probability of code violation)
    suggested_fix: Optional[str] = None  # Remediation suggestion if failed
    page_analyzed: Optional[int] = None  # Which page of the plan
    location_description: Optional[str] = None  # Where in the plan

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = asdict(self)
        d["status"] = self.status.value
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "CheckResult":
        """Create from dictionary."""
        data = data.copy()
        data["status"] = CheckStatus(data["status"])
        return cls(**data)

    @classmethod
    def from_llm_response(cls, check_id: str, response_text: str) -> "CheckResult":
        """Parse LLM JSON response into CheckResult."""
        # Try to extract JSON from response
        try:
            # Handle case where response has text before/after JSON
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
            if start >= 0 and end > start:
                json_str = response_text[start:end]
                data = json.loads(json_str)
            else:
                raise ValueError("No JSON found in response")

            return cls(
                check_id=check_id,
                status=CheckStatus(data.get("status", "insufficient_info")),
                confidence=float(data.get("confidence", 0.5)),
                evidence=data.get("evidence", "Unable to parse evidence"),
                risk_of_citation=float(data.get("risk_of_citation", 0.5)),
                suggested_fix=data.get("suggested_fix"),
                location_description=data.get("location_description"),
            )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            # Return a fallback result if parsing fails
            return cls(
                check_id=check_id,
                status=CheckStatus.INSUFFICIENT_INFO,
                confidence=0.0,
                evidence=f"Failed to parse LLM response: {e}. Raw: {response_text[:200]}",
                risk_of_citation=0.5,
            )

    @property
    def symbol(self) -> str:
        """Return a symbol for display."""
        return {
            CheckStatus.PASS: "\u2713",  # checkmark
            CheckStatus.FAIL: "\u2717",  # X
            CheckStatus.INSUFFICIENT_INFO: "?",
        }[self.status]
