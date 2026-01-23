"""File format conversion utilities for building plans."""
import subprocess
import shutil
from pathlib import Path


class FileConverter:
    """Convert between building plan file formats."""

    def __init__(self, temp_dir: Path | None = None):
        if temp_dir is None:
            temp_dir = Path("/tmp/code-check")
        self.temp_dir = temp_dir
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def dwg_to_dxf(self, dwg_path: Path) -> Path:
        """
        Convert DWG to DXF using LibreDWG's dwg2dxf.

        Requires: libredwg installed (brew install libredwg on macOS)

        Args:
            dwg_path: Path to DWG file

        Returns:
            Path to converted DXF file

        Raises:
            RuntimeError: If conversion fails or dwg2dxf not found
        """
        if not shutil.which("dwg2dxf"):
            raise RuntimeError(
                "dwg2dxf not found. Install LibreDWG:\n"
                "  macOS: brew install libredwg\n"
                "  Linux: sudo apt install libredwg-tools"
            )

        output_path = self.temp_dir / f"{dwg_path.stem}.dxf"

        result = subprocess.run(
            ["dwg2dxf", "-o", str(output_path), str(dwg_path)],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(f"dwg2dxf failed: {result.stderr}")

        if not output_path.exists():
            raise RuntimeError(f"dwg2dxf did not produce output: {output_path}")

        return output_path

    def pdf_to_images(
        self,
        pdf_path: Path,
        dpi: int = 200,
        fmt: str = "png",
    ) -> list[Path]:
        """
        Convert PDF pages to images using pdf2image.

        Requires: poppler installed (brew install poppler on macOS)

        Args:
            pdf_path: Path to PDF file
            dpi: Resolution for rendering (higher = better quality, larger files)
            fmt: Output format (png, jpg, etc.)

        Returns:
            List of paths to generated images
        """
        try:
            from pdf2image import convert_from_path
        except ImportError:
            raise RuntimeError("pdf2image not installed. Run: pip install pdf2image")

        output_dir = self.temp_dir / pdf_path.stem
        output_dir.mkdir(exist_ok=True)

        # Convert PDF to PIL Images
        images = convert_from_path(pdf_path, dpi=dpi)

        # Save each page
        output_paths = []
        for i, image in enumerate(images):
            output_path = output_dir / f"page_{i + 1:03d}.{fmt}"
            image.save(output_path, fmt.upper())
            output_paths.append(output_path)

        return output_paths

    def get_supported_formats(self) -> dict[str, str]:
        """Return dict of supported input formats and their handlers."""
        formats = {
            ".pdf": "pdf_to_images",
            ".dxf": "native (use DXFRenderer)",
        }

        if shutil.which("dwg2dxf"):
            formats[".dwg"] = "dwg_to_dxf -> DXFRenderer"
        else:
            formats[".dwg"] = "requires LibreDWG (not installed)"

        return formats

    def cleanup(self) -> None:
        """Remove temporary files."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
