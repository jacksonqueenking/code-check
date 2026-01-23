"""Plan analyzer that orchestrates vision-based compliance checking."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional
import json

from ..code_parser.requirement import CodeRequirement, ApplicableTo
from .check_result import CheckResult, CheckStatus
from .vision_client import VisionClient
from .prompts import build_check_prompt, build_overview_prompt, build_batch_check_prompt


class PlanAnalyzer:
    """Orchestrates vision-based analysis of building plans."""

    MAX_IMAGES_PER_CHECK = 10  # API limit consideration
    MAX_REQUIREMENTS_PER_BATCH = 5  # For batch checking

    def __init__(
        self,
        vision_client: VisionClient,
        max_concurrent: int = 5,
        verbose: bool = False,
    ):
        """
        Initialize analyzer.

        Args:
            vision_client: VisionClient instance for API calls
            max_concurrent: Maximum concurrent API calls
            verbose: Print progress messages
        """
        self.vision_client = vision_client
        self.max_concurrent = max_concurrent
        self.verbose = verbose
        self._semaphore: Optional[asyncio.Semaphore] = None

    def analyze_plan(
        self,
        plan_images: list[Path],
        requirements: list[CodeRequirement],
        building_type: Optional[str] = None,
    ) -> list[CheckResult]:
        """
        Analyze plan images against code requirements.

        Args:
            plan_images: List of paths to rendered plan images
            requirements: List of code requirements to check
            building_type: Optional building type to filter requirements

        Returns:
            List of CheckResult objects
        """
        return asyncio.run(self._analyze_async(plan_images, requirements, building_type))

    async def _analyze_async(
        self,
        plan_images: list[Path],
        requirements: list[CodeRequirement],
        building_type: Optional[str],
    ) -> list[CheckResult]:
        """Async implementation for concurrent analysis."""
        self._semaphore = asyncio.Semaphore(self.max_concurrent)

        # Filter applicable requirements
        filtered_reqs = self._filter_requirements(requirements, building_type)

        if self.verbose:
            print(f"Checking {len(filtered_reqs)} requirements against {len(plan_images)} images")

        # Create tasks for each check
        tasks = [self._check_requirement(plan_images, req) for req in filtered_reqs]

        # Run with concurrency limit
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                if self.verbose:
                    print(f"Error checking {filtered_reqs[i].check_id}: {result}")
                final_results.append(
                    CheckResult(
                        check_id=filtered_reqs[i].check_id,
                        status=CheckStatus.INSUFFICIENT_INFO,
                        confidence=0.0,
                        evidence=f"Error during analysis: {result}",
                        risk_of_citation=0.5,
                    )
                )
            else:
                final_results.append(result)

        return final_results

    async def _check_requirement(
        self,
        plan_images: list[Path],
        requirement: CodeRequirement,
    ) -> CheckResult:
        """Check a single requirement against plan images."""
        async with self._semaphore:
            if self.verbose:
                print(f"  Checking: {requirement.check_id} - {requirement.section}")

            # Build prompt
            prompt = build_check_prompt(requirement)

            # Select images (limit to prevent token overflow)
            images_to_use = plan_images[: self.MAX_IMAGES_PER_CHECK]

            # Run in thread pool since anthropic client is sync
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                response = await loop.run_in_executor(
                    executor,
                    self.vision_client.analyze_multiple_images,
                    images_to_use,
                    prompt,
                )

            # Parse response
            return CheckResult.from_llm_response(requirement.check_id, response)

    def analyze_plan_batch(
        self,
        plan_images: list[Path],
        requirements: list[CodeRequirement],
        building_type: Optional[str] = None,
    ) -> list[CheckResult]:
        """
        Analyze using batch prompts (more efficient, less accurate).

        Sends multiple requirements in a single API call.
        """
        filtered_reqs = self._filter_requirements(requirements, building_type)
        all_results = []

        # Process in batches
        for i in range(0, len(filtered_reqs), self.MAX_REQUIREMENTS_PER_BATCH):
            batch = filtered_reqs[i : i + self.MAX_REQUIREMENTS_PER_BATCH]

            if self.verbose:
                print(f"Processing batch of {len(batch)} requirements...")

            prompt = build_batch_check_prompt(batch)
            images_to_use = plan_images[: self.MAX_IMAGES_PER_CHECK]

            response = self.vision_client.analyze_multiple_images(images_to_use, prompt)

            # Parse batch response
            batch_results = self._parse_batch_response(response, batch)
            all_results.extend(batch_results)

        return all_results

    def get_plan_overview(self, plan_images: list[Path]) -> dict:
        """Get general overview of building plan before detailed analysis."""
        prompt = build_overview_prompt()
        images_to_use = plan_images[: self.MAX_IMAGES_PER_CHECK]

        response = self.vision_client.analyze_multiple_images(images_to_use, prompt)

        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass

        return {"error": "Failed to parse overview", "raw_response": response}

    def _filter_requirements(
        self,
        requirements: list[CodeRequirement],
        building_type: Optional[str],
    ) -> list[CodeRequirement]:
        """Filter requirements by building type."""
        if not building_type:
            return requirements

        try:
            type_enum = ApplicableTo(building_type.lower())
        except ValueError:
            # Unknown building type, return all
            return requirements

        return [
            r
            for r in requirements
            if ApplicableTo.ALL in r.applicable_to or type_enum in r.applicable_to
        ]

    def _parse_batch_response(
        self,
        response: str,
        requirements: list[CodeRequirement],
    ) -> list[CheckResult]:
        """Parse batch response into individual CheckResults."""
        results = []

        try:
            # Extract JSON array from response
            start = response.find("[")
            end = response.rfind("]") + 1
            if start >= 0 and end > start:
                data = json.loads(response[start:end])

                # Create results from parsed data
                for item in data:
                    results.append(
                        CheckResult(
                            check_id=item.get("check_id", "unknown"),
                            status=CheckStatus(item.get("status", "insufficient_info")),
                            confidence=float(item.get("confidence", 0.5)),
                            evidence=item.get("evidence", ""),
                            risk_of_citation=float(item.get("risk_of_citation", 0.5)),
                            suggested_fix=item.get("suggested_fix"),
                        )
                    )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            # Fallback: create insufficient_info results for all requirements
            for req in requirements:
                results.append(
                    CheckResult(
                        check_id=req.check_id,
                        status=CheckStatus.INSUFFICIENT_INFO,
                        confidence=0.0,
                        evidence=f"Failed to parse batch response: {e}",
                        risk_of_citation=0.5,
                    )
                )

        return results
