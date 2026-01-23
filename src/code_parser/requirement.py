"""Data models for building code requirements."""
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional
import json
from pathlib import Path


class Severity(Enum):
    """Severity levels for code requirements."""

    CRITICAL = 4  # Life safety, egress, fire protection
    HIGH = 3  # Structural, accessibility
    MEDIUM = 2  # General compliance
    LOW = 1  # Administrative, minor

    def __str__(self) -> str:
        return self.name.lower()


class ApplicableTo(Enum):
    """Building occupancy types a requirement may apply to."""

    ALL = "all"
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"
    ASSEMBLY = "assembly"
    EDUCATIONAL = "educational"
    HEALTHCARE = "healthcare"
    STORAGE = "storage"


@dataclass
class CodeRequirement:
    """A single checkable requirement from a building code."""

    check_id: str  # e.g., "IBC-2021-1005.1"
    requirement_text: str  # Full requirement text
    section: str  # e.g., "1005.1"
    chapter: str  # e.g., "Chapter 10 - Means of Egress"
    severity: Severity
    applicable_to: list[ApplicableTo] = field(default_factory=lambda: [ApplicableTo.ALL])
    keywords: list[str] = field(default_factory=list)
    visual_indicators: Optional[str] = None  # What to look for in plans
    measurement_required: bool = False  # Does this need dimensions?

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = asdict(self)
        d["severity"] = self.severity.name.lower()
        d["applicable_to"] = [a.value for a in self.applicable_to]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "CodeRequirement":
        """Create from dictionary (e.g., loaded from JSON)."""
        data = data.copy()
        data["severity"] = Severity[data["severity"].upper()]
        data["applicable_to"] = [ApplicableTo(a) for a in data.get("applicable_to", ["all"])]
        return cls(**data)


def load_requirements(json_path: Path) -> list[CodeRequirement]:
    """Load requirements from a JSON file."""
    with open(json_path) as f:
        data = json.load(f)

    requirements = data.get("requirements", data)
    if isinstance(requirements, list):
        return [CodeRequirement.from_dict(r) for r in requirements]
    raise ValueError(f"Invalid requirements format in {json_path}")


def save_requirements(requirements: list[CodeRequirement], json_path: Path) -> None:
    """Save requirements to a JSON file."""
    data = {
        "version": "IBC-2021",
        "requirements": [r.to_dict() for r in requirements],
    }
    with open(json_path, "w") as f:
        json.dump(data, f, indent=2)
