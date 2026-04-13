# Osdag IFC Wrapper

[![IFC4](https://img.shields.io/badge/IFC-4-blue)](https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-green)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

An IFC (Industry Foundation Classes) export wrapper for [Osdag](https://osdag.fossee.in/)'s PythonOCC-based 3D CAD models. This tool converts parametric structural steel connection models into schema-compliant IFC4 files, enabling interoperability with BIM software like Revit, Tekla Structures, FreeCAD, and BIMvision.

### Supported Connection Modules

| Module | Osdag Class | IFC File |
|--------|-------------|----------|
| Beam-to-Column End Plate | `CADGroove` / `CADFillet` | `bc_endplate.ifc` |
| Column-to-Column Splice (Welded) | `CCSpliceCoverPlateWeldedCAD` | `cc_splice.ifc` |
| Beam-to-Beam Cover Plate (Bolted) | `BBCoverPlateBoltedCAD` | `bb_cad.ifc` |
| Tension Member (Bolted to End Gusset) | `TensionAngleBoltCAD` | `tension.ifc` |

### Key Features

- **IFC4 Compliant**: Full spatial hierarchy (Project → Site → Building → Storey)
- **Geometric Fidelity**: Tessellation via `BRepMesh_IncrementalMesh` → `IfcFacetedBrep`
- **Bill of Quantities**: Automatic volume, area, weight computation via `BRepGProp`
- **Material Assignment**: IS 800 steel grades with mechanical property sets
- **Semantic Mapping**: Components mapped to correct IFC types (IfcBeam, IfcColumn, IfcPlate, IfcFastener)

---

## Installation

### Prerequisites

- **Conda** (Miniconda or Anaconda)
- **Git**
- **Python 3.9+**

### Quick Setup

```bash
# 1. Clone this repository
git clone https://github.com/gitGojo/osdag-fossee.git
cd osdag-fossee

# 2. Create conda environment
conda create -n osdag-env python=3.9 -y
conda activate osdag-env

# 3. Install dependencies
conda install -c conda-forge pythonocc-core ifcopenshell numpy -y
pip install pytest

# 4. Verify installation
python -c "import ifcopenshell; print('ifcopenshell', ifcopenshell.version)"
python -c "from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox; print('PythonOCC OK')"
```

For detailed setup instructions including Osdag integration, see [SETUP.md](SETUP.md).

---

## Project Structure

```
osdag-ifc-wrapper/
├── ifc_wrapper/                 # Core IFC library
│   ├── __init__.py
│   ├── ifc_base.py              # IFC4 project hierarchy & units
│   ├── ifc_geometry.py          # OCC → IfcFacetedBrep converter
│   ├── ifc_placement.py         # Coordinate system helpers
│   ├── ifc_quantities.py        # BoQ computation (BRepGProp)
│   ├── ifc_materials.py         # Steel material assignment
│   └── modules/                 # Module-specific exporters
│       ├── bc_endplate.py       # Beam-Column End Plate
│       ├── cc_splice.py         # Column-Column Splice Welded
│       ├── bb_cad.py            # Beam-Beam Cover Plate Bolted
│       └── tension.py           # Tension Member Bolted
├── tests/                       # pytest test suite
│   ├── test_geometry.py         # Tessellation & Brep tests
│   ├── test_placement.py        # Axis convention tests
│   └── test_boq.py              # Quantity computation tests
├── sample_output/               # Pre-generated .ifc files
├── report/                      # Technical report
│   └── REPORT.md
├── generate_samples.py          # Sample .ifc generation script
├── validate_samples.py          # IFC schema validation script (Step 3)
├── SETUP.md                     # Detailed setup & manual steps
├── README.md                    # This file
└── .gitignore
```

---

## Usage

### Running Tests

```bash
conda activate osdag-env
cd osdag-ifc-wrapper
pytest tests/ -v
```

### Generating Sample IFC Files

```bash
python generate_samples.py
```

This generates sample `.ifc` files in `sample_output/` using synthetic OCC shapes.

### Validating Generated IFC Files

```bash
python validate_samples.py
```

Runs `ifcopenshell.validate` on every file in `sample_output/` and reports PASS/FAIL with entity counts.

```python
from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep
from ifc_wrapper.ifc_quantities import attach_quantities
from ifc_wrapper.ifc_materials import create_material_with_properties, assign_material

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
import ifcopenshell.guid

# Create IFC file
ifc_data = create_ifc_file("My Connection", "Steel Connection")
f = ifc_data["file"]

# Create an OCC shape
box = BRepPrimAPI_MakeBox(200.0, 100.0, 10.0).Shape()

# Convert to IFC
product_shape = shape_to_ifc_brep(f, box, ifc_data["body_context"])

# Create element
placement = ...  # see ifc_placement.py
element = f.createIfcPlate(
    ifcopenshell.guid.new(), ifc_data["owner_history"],
    "Cover Plate", None, None, placement, product_shape, None, "NOTDEFINED"
)

# Attach quantities & material
attach_quantities(f, element, box, ifc_data["owner_history"])
material = create_material_with_properties(f, ifc_data["owner_history"], "E 350 (Fe 490)")
assign_material(f, element, material, ifc_data["owner_history"])

# Write
f.write("output.ifc")
```

---

## Validation

### Schema Validation

Run the one-shot validation script:

```bash
conda activate osdag-ifc
python validate_samples.py
```

Expected output:
```
  [PASS ✓] bb_cad.ifc
  [PASS ✓] bc_endplate.ifc
  [PASS ✓] cc_splice.ifc
  [PASS ✓] tension.ifc

  All IFC files are schema-valid. ✓
```

Or run it programmatically per file:

```python
import ifcopenshell
import ifcopenshell.validate

f = ifcopenshell.open("sample_output/bb_cad.ifc")
logger = ifcopenshell.validate.json_logger()
ifcopenshell.validate.validate(f, logger)
print(logger.statements)  # Empty list = valid
```

### Visual Validation

Open generated `.ifc` files in:
- **BIMvision** (free, Windows) — [download](https://bimvision.eu/)
- **FreeCAD** (free, cross-platform) — [download](https://freecad.org/)
- **Autodesk Revit** (student license)

---

## Technical Details

See [report/REPORT.md](report/REPORT.md) for the complete technical report including:
- IFC4 entity mapping rationale
- Tessellation quality analysis
- Coordinate system conventions
- Known limitations and mitigations

---

## License

MIT License. See individual Osdag source files for their respective licenses.

## Author

**Yogesh Verma** — FOSSEE IIT Bombay Fellowship  
GitHub: [@gitGojo](https://github.com/gitGojo)
