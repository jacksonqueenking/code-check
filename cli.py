#!/usr/bin/env python3
"""Command-line interface for building code compliance checker."""
import json
from pathlib import Path

import click

from src.code_parser.requirement import load_requirements, CodeRequirement
from src.plan_analyzer.analyzer import PlanAnalyzer
from src.plan_analyzer.vision_client import VisionClient
from src.aggregator.aggregator import Aggregator
from src.aggregator.report import ReportGenerator
from src.utils.file_converter import FileConverter
from src.utils.dxf_renderer import DXFRenderer


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Building code compliance checker using vision AI.

    Analyze building plans (DWG, DXF, PDF) against IBC requirements.
    """
    pass


@cli.command()
@click.argument("plan_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--code",
    "-c",
    default="data/codes/ibc_2021.json",
    type=click.Path(exists=True, path_type=Path),
    help="Path to building code requirements JSON",
)
@click.option(
    "--building-type",
    "-t",
    default=None,
    help="Building type (residential, commercial, etc.)",
)
@click.option(
    "--output",
    "-o",
    default=None,
    type=click.Path(path_type=Path),
    help="Output report path",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["text", "json", "html"]),
    default="text",
    help="Output format",
)
@click.option("--concurrent", default=5, help="Max concurrent API calls")
@click.option("--batch/--no-batch", default=False, help="Use batch checking (faster, less accurate)")
@click.option("--verbose", "-v", is_flag=True, help="Verbose output")
def check(plan_path, code, building_type, output, output_format, concurrent, batch, verbose):
    """Check a building plan for code compliance.

    PLAN_PATH: Path to building plan (DWG, DXF, or PDF)
    """
    click.echo(f"Analyzing: {plan_path}")

    # 1. Convert plan to images
    converter = FileConverter()
    renderer = DXFRenderer()
    plan_images = []

    suffix = plan_path.suffix.lower()

    if suffix == ".dwg":
        click.echo("Converting DWG to DXF...")
        dxf_path = converter.dwg_to_dxf(plan_path)
        click.echo("Rendering DXF to images...")
        plan_images = renderer.render_all_layouts(dxf_path, converter.temp_dir / "images")

    elif suffix == ".dxf":
        click.echo("Rendering DXF to images...")
        plan_images = renderer.render_all_layouts(plan_path, converter.temp_dir / "images")

    elif suffix == ".pdf":
        click.echo("Converting PDF to images...")
        plan_images = converter.pdf_to_images(plan_path)

    elif suffix in (".png", ".jpg", ".jpeg"):
        # Direct image input
        plan_images = [plan_path]

    else:
        raise click.ClickException(f"Unsupported file type: {suffix}")

    click.echo(f"Generated {len(plan_images)} images")

    # 2. Load requirements
    requirements = load_requirements(code)
    click.echo(f"Loaded {len(requirements)} requirements")

    # 3. Analyze
    click.echo("Running compliance checks...")
    vision_client = VisionClient()
    analyzer = PlanAnalyzer(vision_client, max_concurrent=concurrent, verbose=verbose)

    if batch:
        results = analyzer.analyze_plan_batch(plan_images, requirements, building_type)
    else:
        results = analyzer.analyze_plan(plan_images, requirements, building_type)

    # 4. Aggregate
    aggregator = Aggregator()
    summary = aggregator.aggregate(results, requirements)

    # 5. Generate report
    reporter = ReportGenerator()

    if output_format == "text":
        report = reporter.generate_text_report(summary, results, requirements, output)
        click.echo("")
        click.echo(report)

    elif output_format == "json":
        report = reporter.generate_json_report(summary, results, requirements)
        report_str = json.dumps(report, indent=2)
        if output:
            output.write_text(report_str)
        click.echo(report_str)

    elif output_format == "html":
        report = reporter.generate_html_report(summary, results, requirements)
        if output:
            output.write_text(report)
            click.echo(f"HTML report saved to: {output}")
        else:
            click.echo(report)


@cli.command()
@click.argument("plan_path", type=click.Path(exists=True, path_type=Path))
@click.option("--verbose", "-v", is_flag=True, help="Verbose output")
def overview(plan_path, verbose):
    """Get a quick overview of a building plan.

    Useful for understanding what's in a plan before running full analysis.
    """
    click.echo(f"Analyzing: {plan_path}")

    # Convert to images
    converter = FileConverter()
    renderer = DXFRenderer()
    suffix = plan_path.suffix.lower()

    if suffix == ".dwg":
        dxf_path = converter.dwg_to_dxf(plan_path)
        plan_images = renderer.render_all_layouts(dxf_path, converter.temp_dir / "images")
    elif suffix == ".dxf":
        plan_images = renderer.render_all_layouts(plan_path, converter.temp_dir / "images")
    elif suffix == ".pdf":
        plan_images = converter.pdf_to_images(plan_path)
    elif suffix in (".png", ".jpg", ".jpeg"):
        plan_images = [plan_path]
    else:
        raise click.ClickException(f"Unsupported file type: {suffix}")

    click.echo(f"Analyzing {len(plan_images)} images...")

    # Get overview
    vision_client = VisionClient()
    analyzer = PlanAnalyzer(vision_client, verbose=verbose)
    overview_data = analyzer.get_plan_overview(plan_images)

    click.echo("")
    click.echo(json.dumps(overview_data, indent=2))


@cli.command()
@click.argument("plan_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output-dir",
    "-o",
    required=True,
    type=click.Path(path_type=Path),
    help="Output directory for images",
)
@click.option("--dpi", default=200, help="DPI for rendering")
def render(plan_path, output_dir, dpi):
    """Render a building plan to images.

    Useful for previewing/debugging before analysis.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    converter = FileConverter()
    renderer = DXFRenderer(dpi=dpi)
    suffix = plan_path.suffix.lower()

    if suffix == ".dwg":
        click.echo("Converting DWG to DXF...")
        dxf_path = converter.dwg_to_dxf(plan_path)
        click.echo("Rendering DXF...")
        images = renderer.render_all_layouts(dxf_path, output_dir)
    elif suffix == ".dxf":
        click.echo("Rendering DXF...")
        images = renderer.render_all_layouts(plan_path, output_dir)
    elif suffix == ".pdf":
        click.echo("Converting PDF...")
        images = converter.pdf_to_images(plan_path, dpi=dpi)
        # Move to output dir
        for img in images:
            dest = output_dir / img.name
            img.rename(dest)
        images = list(output_dir.glob("*.png"))
    else:
        raise click.ClickException(f"Unsupported file type: {suffix}")

    click.echo(f"Rendered {len(images)} images to {output_dir}")
    for img in images:
        click.echo(f"  - {img.name}")


@cli.command("list-formats")
def list_formats():
    """List supported file formats."""
    converter = FileConverter()
    formats = converter.get_supported_formats()

    click.echo("Supported file formats:")
    for ext, handler in formats.items():
        click.echo(f"  {ext}: {handler}")


@cli.command("list-requirements")
@click.argument("code_path", type=click.Path(exists=True, path_type=Path))
@click.option("--severity", "-s", help="Filter by severity (critical, high, medium, low)")
@click.option("--keyword", "-k", help="Filter by keyword")
def list_requirements(code_path, severity, keyword):
    """List requirements from a code file."""
    requirements = load_requirements(code_path)

    # Filter
    if severity:
        requirements = [r for r in requirements if r.severity.name.lower() == severity.lower()]
    if keyword:
        keyword_lower = keyword.lower()
        requirements = [
            r
            for r in requirements
            if keyword_lower in r.requirement_text.lower()
            or keyword_lower in " ".join(r.keywords).lower()
        ]

    click.echo(f"Found {len(requirements)} requirements:")
    for r in requirements:
        click.echo(f"\n[{r.severity.name}] {r.check_id}")
        click.echo(f"  Section: {r.section}")
        click.echo(f"  {r.requirement_text[:100]}...")


if __name__ == "__main__":
    cli()
