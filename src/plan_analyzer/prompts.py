"""Prompts for vision-based building code compliance analysis."""
from ..code_parser.requirement import CodeRequirement


def build_check_prompt(requirement: CodeRequirement) -> str:
    """Build the prompt for checking a specific requirement."""
    visual_hint = ""
    if requirement.visual_indicators:
        visual_hint = f"\nVISUAL HINTS: {requirement.visual_indicators}"

    measurement_note = ""
    if requirement.measurement_required:
        measurement_note = (
            "\nNote: This check requires measurements. Look for dimension annotations, "
            "door schedules, or other numeric labels. If no dimensions are visible, "
            "use your best estimate based on typical construction standards."
        )

    return f"""You are a building code compliance expert analyzing architectural plans.

REQUIREMENT TO CHECK:
- Code Section: {requirement.section}
- Chapter: {requirement.chapter}
- Requirement: {requirement.requirement_text}
- Severity: {requirement.severity.name}{visual_hint}{measurement_note}

TASK: Analyze the provided building plan image(s) to determine if this requirement is met.

RESPOND IN THIS EXACT JSON FORMAT:
{{
    "status": "pass" | "fail" | "insufficient_info",
    "confidence": <float 0.0-1.0>,
    "evidence": "<description of what you observed in the plans>",
    "risk_of_citation": <float 0.0-1.0>,
    "suggested_fix": "<remediation suggestion if status is fail, null otherwise>",
    "location_description": "<where in the plan you looked>"
}}

GUIDELINES:
- "pass": Requirement is clearly met based on visible information
- "fail": Requirement is clearly NOT met based on visible information
- "insufficient_info": Cannot determine - missing information, unclear drawings, or requires data not visible

CONFIDENCE LEVELS:
- 0.9-1.0: Absolutely certain (clear dimensions, explicit labels)
- 0.7-0.9: Highly confident (standard construction visible)
- 0.5-0.7: Moderately confident (some inference required)
- 0.3-0.5: Low confidence (significant assumptions)
- 0.0-0.3: Guessing (very unclear)

RISK OF CITATION (for fails/insufficient_info):
- 0.9-1.0: Will definitely be cited (obvious violation)
- 0.7-0.9: Very likely to be cited
- 0.4-0.7: May be cited depending on inspector
- 0.1-0.4: Unlikely to be cited (borderline/minor)
- 0.0-0.1: Almost never cited

Be thorough but realistic. Building plans are often messy - use your judgment like a human plan reviewer would.
If the drawing type shown is irrelevant to this requirement, mark as insufficient_info.

IMPORTANT: Return ONLY the JSON object, no additional text."""


def build_overview_prompt() -> str:
    """Prompt to get general overview of plan before detailed checks."""
    return """Analyze these building plan images and provide an overview:

1. DRAWING TYPES: What types of drawings are shown? (floor plan, elevation, site plan, sections, schedules, etc.)

2. BUILDING TYPE: What type of building is this? (residential, commercial, industrial, etc.)
   - Approximate square footage if determinable
   - Number of floors/stories
   - Occupancy type if labeled

3. KEY FEATURES VISIBLE:
   - Egress paths (doors, corridors, stairs)
   - Fire protection elements (sprinklers, fire walls)
   - Structural elements
   - Accessibility features

4. DIMENSIONS: Are dimensions clearly labeled? What unit system (imperial/metric)?

5. COMPLETENESS: What information appears to be missing or unclear?

Respond in JSON format:
{
    "drawing_types": ["floor plan", "elevation", ...],
    "building_type": "...",
    "stories": <int or null>,
    "sqft_estimate": <int or null>,
    "occupancy_type": "..." or null,
    "has_dimensions": true/false,
    "dimension_unit": "imperial" | "metric" | "unclear",
    "key_features": {
        "egress_visible": true/false,
        "fire_protection_visible": true/false,
        "structural_visible": true/false,
        "accessibility_visible": true/false
    },
    "missing_info": ["...", ...],
    "notes": "..."
}"""


def build_batch_check_prompt(requirements: list[CodeRequirement]) -> str:
    """Build prompt to check multiple requirements at once (more efficient)."""
    req_list = "\n".join(
        f"  {i+1}. [{r.check_id}] {r.section}: {r.requirement_text}"
        for i, r in enumerate(requirements)
    )

    return f"""You are a building code compliance expert. Check the following requirements against the provided building plan images.

REQUIREMENTS TO CHECK:
{req_list}

For EACH requirement, provide a result in the following JSON array format:
[
    {{
        "check_id": "<the check_id>",
        "status": "pass" | "fail" | "insufficient_info",
        "confidence": <float 0.0-1.0>,
        "evidence": "<brief description>",
        "risk_of_citation": <float 0.0-1.0>,
        "suggested_fix": "<if fail, otherwise null>"
    }},
    ...
]

Guidelines:
- Check each requirement independently
- If the plan doesn't show relevant information for a requirement, use "insufficient_info"
- Be realistic - plans are often messy and incomplete
- Focus on what's actually visible, not assumptions

Return ONLY the JSON array."""
