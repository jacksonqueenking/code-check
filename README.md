# code-check

Building code compliance checker using vision AI. Analyzes building plans (DWG, DXF, PDF) against IBC requirements using Claude's vision capabilities.

## Philosophy

This tool relies on agent intelligence rather than complex preprocessing. Instead of requiring perfect BIM/IFC files, it:

1. Renders messy CAD files to images
2. Uses Claude's vision to interpret them like a human plan reviewer would
3. Checks each IBC requirement and reports pass/fail/insufficient info

## Installation

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install package
pip install -e .

# System dependencies for file conversion
brew install poppler      # For PDF support
brew install libredwg     # For DWG support (optional)
```

## Configuration

Set your Anthropic API key:

```bash
export ANTHROPIC_API_KEY=your-key-here
# Or add to .env file
```

## Usage

### Check a building plan

```bash
# Basic check
python cli.py check building.pdf

# With options
python cli.py check building.pdf \
  --code data/codes/ibc_2021.json \
  --building-type commercial \
  --output report.html \
  --format html \
  --verbose

# Faster batch mode (less accurate)
python cli.py check building.pdf --batch
```

### Get plan overview

```bash
python cli.py overview building.pdf
```

### Render plan to images

```bash
python cli.py render building.dxf --output-dir ./rendered/
```

### List requirements

```bash
python cli.py list-requirements data/codes/ibc_2021.json
python cli.py list-requirements data/codes/ibc_2021.json --severity critical
python cli.py list-requirements data/codes/ibc_2021.json --keyword egress
```

### Check supported formats

```bash
python cli.py list-formats
```

## Supported File Formats

- **PDF** - Most common submission format
- **DXF** - Drawing Exchange Format (CAD)
- **DWG** - AutoCAD native (requires LibreDWG)
- **PNG/JPG** - Direct image input

## Project Structure

```
code-check/
├── src/
│   ├── code_parser/      # IBC parsing and requirement models
│   ├── plan_analyzer/    # Vision-based analysis
│   ├── aggregator/       # Results collection and scoring
│   └── utils/            # File conversion, rendering
├── data/
│   ├── codes/            # Building code JSON files
│   └── samples/          # Sample plans for testing
├── cli.py                # Command-line interface
└── pyproject.toml        # Project dependencies
```

## How It Works

1. **Convert** - Building plans (DWG/DXF/PDF) are converted to images
2. **Analyze** - Each IBC requirement is checked against the plan images using Claude's vision
3. **Aggregate** - Results are collected, weighted by severity, and a risk score is computed
4. **Report** - Output as text, JSON, or interactive HTML

## Adding Requirements

Requirements are stored in JSON format. To add new IBC sections:

```json
{
  "check_id": "IBC-2021-XXXX.X",
  "requirement_text": "The full text of the requirement",
  "section": "XXXX.X",
  "chapter": "Chapter X - Name",
  "severity": "critical|high|medium|low",
  "applicable_to": ["all"],
  "keywords": ["relevant", "search", "terms"],
  "visual_indicators": "What to look for in the plans",
  "measurement_required": true
}
```

## Output

### Text Report

```
======================================================================
BUILDING CODE COMPLIANCE REPORT
======================================================================

Overall Risk Score: 25.0% (MEDIUM)

Total Checks: 20
  Passed:            14  ✓
  Failed:             4  ✗
  Insufficient Info:  2  ?

----------------------------------------------------------------------
CRITICAL FAILURES (Life Safety Issues)
----------------------------------------------------------------------

[✗] Section 1005.1
    Door width appears to be 30 inches, below 32 inch minimum
    FIX: Increase door width to minimum 32 inches clear
    Risk of citation: 85%
```

### HTML Report

Interactive report with expandable details for each check.

### JSON Report

Full structured data for programmatic use.

## Next Steps

- **Data collection**: Scrape accessible building plans from public sources
- **Benchmark creation**: Build test set with known violations
- **CAD integration**: Support for IFC/BIM files (semantic data)
- **Suggestions**: Version 2 with CAD file modification suggestions
