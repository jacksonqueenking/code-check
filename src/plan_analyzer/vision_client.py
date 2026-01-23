"""Claude Vision API wrapper for building plan analysis."""
import os
from pathlib import Path
from typing import Optional

import anthropic

from ..utils.image_utils import image_to_base64, get_media_type, resize_for_api


class VisionClient:
    """Wrapper for Claude vision API calls."""

    MODEL = "claude-sonnet-4-5-20250929"
    MAX_IMAGE_DIMENSION = 4096  # Resize larger images for efficiency

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize vision client.

        Args:
            api_key: Anthropic API key (uses ANTHROPIC_API_KEY env var if not provided)
        """
        if api_key is None:
            api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "No API key provided. Set ANTHROPIC_API_KEY environment variable "
                "or pass api_key parameter."
            )
        self.client = anthropic.Anthropic(api_key=api_key)

    def analyze_image(
        self,
        image_path: Path,
        prompt: str,
        max_tokens: int = 2048,
        resize: bool = True,
    ) -> str:
        """
        Send single image to Claude for analysis.

        Args:
            image_path: Path to image file
            prompt: Analysis prompt
            max_tokens: Maximum response tokens
            resize: Whether to resize large images

        Returns:
            Claude's response text
        """
        if resize:
            image_path = resize_for_api(image_path, self.MAX_IMAGE_DIMENSION)

        image_data = image_to_base64(image_path)
        media_type = get_media_type(image_path)

        message = self.client.messages.create(
            model=self.MODEL,
            max_tokens=max_tokens,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_data,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        return message.content[0].text

    def analyze_multiple_images(
        self,
        image_paths: list[Path],
        prompt: str,
        max_tokens: int = 4096,
        resize: bool = True,
    ) -> str:
        """
        Send multiple images for cross-page analysis.

        Args:
            image_paths: List of paths to image files
            prompt: Analysis prompt
            max_tokens: Maximum response tokens
            resize: Whether to resize large images

        Returns:
            Claude's response text
        """
        content = []

        for path in image_paths:
            if resize:
                path = resize_for_api(path, self.MAX_IMAGE_DIMENSION)

            image_data = image_to_base64(path)
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": get_media_type(path),
                        "data": image_data,
                    },
                }
            )

        content.append({"type": "text", "text": prompt})

        message = self.client.messages.create(
            model=self.MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": content}],
        )
        return message.content[0].text

    def quick_describe(self, image_path: Path) -> str:
        """Quick description of what's in a building plan image."""
        prompt = """Briefly describe what you see in this building plan image.

Include:
- Type of drawing (floor plan, elevation, site plan, etc.)
- Key elements visible (rooms, doors, windows, dimensions, etc.)
- Any labels or annotations

Keep response under 200 words."""
        return self.analyze_image(image_path, prompt, max_tokens=512)
