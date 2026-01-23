"""DXF to image rendering using ezdxf."""
from pathlib import Path
from typing import Optional

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing import pymupdf as pymupdf_backend
from ezdxf.addons.drawing.properties import LayoutProperties


class DXFRenderer:
    """
    Render DXF files to images using ezdxf + PyMuPDF backend.

    This renders the full DXF as a human would see it,
    allowing the vision model to interpret it naturally.
    """

    def __init__(self, dpi: int = 200, background_color: str = "#FFFFFF"):
        """
        Initialize renderer.

        Args:
            dpi: Output resolution (dots per inch)
            background_color: Background color as hex string
        """
        self.dpi = dpi
        self.background_color = background_color

    def render_to_image(
        self,
        dxf_path: Path,
        output_path: Optional[Path] = None,
        layout_name: Optional[str] = None,
    ) -> Path:
        """
        Render DXF to PNG image.

        Args:
            dxf_path: Path to DXF file
            output_path: Output PNG path (auto-generated if None)
            layout_name: Specific layout to render (modelspace if None)

        Returns:
            Path to generated PNG image
        """
        if output_path is None:
            suffix = f"_{layout_name}" if layout_name else ""
            output_path = dxf_path.with_suffix("").with_suffix(f"{suffix}.png")

        doc = ezdxf.readfile(str(dxf_path))

        # Get target layout
        if layout_name:
            target_layout = doc.layouts.get(layout_name)
            if target_layout is None:
                raise ValueError(f"Layout '{layout_name}' not found in {dxf_path}")
        else:
            target_layout = doc.modelspace()

        # Create render context and backend
        ctx = RenderContext(doc)
        backend = pymupdf_backend.PyMuPdfBackend()

        # Configure layout properties
        layout_props = LayoutProperties.from_layout(target_layout)

        # Render
        frontend = Frontend(ctx, backend)
        frontend.draw_layout(target_layout)

        # Export to PNG
        backend.export(str(output_path), dpi=self.dpi)

        return output_path

    def render_all_layouts(self, dxf_path: Path, output_dir: Path) -> list[Path]:
        """
        Render all layouts in a DXF file.

        Args:
            dxf_path: Path to DXF file
            output_dir: Directory for output images

        Returns:
            List of paths to generated images
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        doc = ezdxf.readfile(str(dxf_path))

        output_paths = []
        for layout_name in doc.layout_names():
            # Skip if empty layout
            layout = doc.layouts.get(layout_name)
            if layout is None:
                continue

            # Create safe filename
            safe_name = layout_name.replace(" ", "_").replace("/", "-")
            output_path = output_dir / f"{dxf_path.stem}_{safe_name}.png"

            try:
                self.render_to_image(dxf_path, output_path, layout_name)
                output_paths.append(output_path)
            except Exception as e:
                # Log but continue with other layouts
                print(f"Warning: Failed to render layout '{layout_name}': {e}")

        return output_paths

    def render_modelspace(self, dxf_path: Path, output_path: Optional[Path] = None) -> Path:
        """Convenience method to render just the modelspace."""
        return self.render_to_image(dxf_path, output_path, layout_name=None)

    def get_layout_names(self, dxf_path: Path) -> list[str]:
        """Get list of layout names in a DXF file."""
        doc = ezdxf.readfile(str(dxf_path))
        return list(doc.layout_names())
