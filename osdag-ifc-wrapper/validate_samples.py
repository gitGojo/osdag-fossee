"""
validate_samples.py — IFC Schema Validation (Step 3)

Usage:
    conda activate osdag-ifc
    cd C:\\Users\\yogee\\OneDrive\\internship\\osdag-ifc-wrapper
    python validate_samples.py
"""

import os
import sys
import warnings

# Suppress the harmless "No stream support: No module named 'lark'" warning
warnings.filterwarnings("ignore")

try:
    import ifcopenshell
    import ifcopenshell.validate
except ImportError:
    print("[ERROR] ifcopenshell not found.")
    print("  Run: conda activate osdag-ifc")
    sys.exit(1)

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_output")


def validate_ifc_file(ifc_path):
    """Validate a single .ifc file. Returns (passed: bool, messages: list)."""
    fname = os.path.basename(ifc_path)
    size_kb = os.path.getsize(ifc_path) / 1024

    print(f"\n  File : {fname}  ({size_kb:.1f} KB)")

    # Open file
    try:
        ifc_file = ifcopenshell.open(ifc_path)
    except Exception as e:
        print(f"  [PARSE ERROR] {e}")
        return False, [str(e)]

    print(f"  Schema : {ifc_file.schema}")

    # Count key entities
    key_types = [
        "IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey",
        "IfcBeam", "IfcColumn", "IfcPlate", "IfcMember",
        "IfcFastener", "IfcBuildingElementProxy",
        "IfcFacetedBrep", "IfcElementQuantity", "IfcMaterial",
    ]
    counts = {}
    for entity in ifc_file:
        t = entity.is_a()
        counts[t] = counts.get(t, 0) + 1

    total = sum(counts.values())
    print(f"  Entities : {total} total")
    for t in key_types:
        if t in counts:
            print(f"    {t}: {counts[t]}")

    # Run validation
    logger = ifcopenshell.validate.json_logger()
    try:
        ifcopenshell.validate.validate(ifc_file, logger)
    except Exception as e:
        print(f"  [VALIDATOR CRASH] {e}")
        return False, [str(e)]

    # Parse statements — handle both dict and string forms
    raw = getattr(logger, "statements", [])
    errors = []
    warns = []

    for stmt in raw:
        if isinstance(stmt, dict):
            level = str(stmt.get("level", "")).upper()
            msg = stmt.get("message", str(stmt))
        else:
            level = "ERROR" if "error" in str(stmt).lower() else "WARNING"
            msg = str(stmt)

        if level in ("ERROR", "CRITICAL", "FATAL"):
            errors.append(msg)
        else:
            warns.append(msg)

    if warns:
        for w in warns:
            print(f"  [WARN] {w}")
    if errors:
        for e in errors:
            print(f"  [ERROR] {e}")

    passed = len(errors) == 0
    return passed, errors


def main():
    print("=" * 60)
    print("  Osdag IFC Wrapper — Schema Validation")
    print(f"  ifcopenshell {ifcopenshell.version}")
    print("=" * 60)

    if not os.path.isdir(SAMPLE_DIR):
        print(f"\n[ERROR] sample_output/ not found.")
        print("  First run:  python generate_samples.py")
        sys.exit(1)

    ifc_files = sorted(f for f in os.listdir(SAMPLE_DIR) if f.endswith(".ifc"))

    if not ifc_files:
        print("\n[ERROR] No .ifc files in sample_output/")
        print("  First run:  python generate_samples.py")
        sys.exit(1)

    results = {}
    for fname in ifc_files:
        passed, errors = validate_ifc_file(os.path.join(SAMPLE_DIR, fname))
        results[fname] = passed
        print(f"  --> {'PASS' if passed else 'FAIL'}")

    print("\n" + "=" * 60)
    print("  Summary")
    print("=" * 60)
    for fname, passed in results.items():
        mark = "PASS ✓" if passed else "FAIL ✗"
        print(f"  [{mark}]  {fname}")

    all_passed = all(results.values())
    print("=" * 60)
    if all_passed:
        print("\n  All files valid. ✓\n")
        sys.exit(0)
    else:
        print("\n  Some files failed. See errors above.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
