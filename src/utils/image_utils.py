"""Image processing utilities for building plan analysis."""
import base64
from pathlib import Path
from typing import Optional

from PIL import Image


def image_to_base64(image_path: Path) -> str:
    """Convert image file to base64 string."""
    with open(image_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def get_media_type(path: Path) -> str:
    """Get MIME type for image file."""
    suffix = path.suffix.lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }.get(suffix, "image/png")


def resize_for_api(
    image_path: Path,
    max_dimension: int = 4096,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Resize image if it exceeds API limits.

    Claude API accepts images up to 8000px, but smaller is faster/cheaper.
    Recommended: keep under 1568px on long edge for optimal token usage.

    Args:
        image_path: Path to input image
        max_dimension: Maximum width or height in pixels
        output_path: Output path (auto-generated if None)

    Returns:
        Path to resized image (or original if no resize needed)
    """
    img = Image.open(image_path)

    if max(img.size) <= max_dimension:
        return image_path  # No resize needed

    ratio = max_dimension / max(img.size)
    new_size = (int(img.width * ratio), int(img.height * ratio))

    resized = img.resize(new_size, Image.Resampling.LANCZOS)

    if output_path is None:
        output_path = image_path.with_stem(f"{image_path.stem}_resized")

    resized.save(output_path)
    return output_path


def crop_image(
    image_path: Path,
    bounds: tuple[int, int, int, int],  # left, top, right, bottom
    output_path: Optional[Path] = None,
) -> Path:
    """Crop image to specified bounds."""
    img = Image.open(image_path)
    cropped = img.crop(bounds)

    if output_path is None:
        output_path = image_path.with_stem(f"{image_path.stem}_cropped")

    cropped.save(output_path)
    return output_path


def get_image_dimensions(image_path: Path) -> tuple[int, int]:
    """Get image width and height."""
    with Image.open(image_path) as img:
        return img.size


def estimate_tokens(image_path: Path) -> int:
    """
    Estimate token usage for an image.

    Formula: tokens = (width * height) / 750
    """
    width, height = get_image_dimensions(image_path)
    return int((width * height) / 750)
