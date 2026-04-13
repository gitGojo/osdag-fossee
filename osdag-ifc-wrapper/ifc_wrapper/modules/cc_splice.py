"""
cc_splice.py — IFC Exporter for Column-to-Column Cover Plate Welded Connection

Maps CCSpliceCoverPlateWeldedCAD components to IFC entities:
    - columnModel (left/right)    → IfcColumn
    - Cover plates (flange/web)   → IfcPlate
    - Welds                       → IfcBuildingElementProxy
"""

import sys
import os
import ifcopenshell
import ifcopenshell.guid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep
from ifc_wrapper.ifc_placement import create_local_placement
from ifc_wrapper.ifc_quantities import attach_quantities
from ifc_wrapper.ifc_materials import (
    create_material_with_properties,
    assign_material,
)


def _safe_convert(f, model, body_ctx, name):
    """Safely convert a shape, returning None on failure."""
    if model is None:
        return None
    try:
        return shape_to_ifc_brep(f, model, body_ctx)
    except (ValueError, RuntimeError) as e:
        print(f"  Warning: Could not convert {name}: {e}")
        return None


def export_cc_splice_welded(cad_obj, output_path, steel_grade="E 250 (Fe 410 W A)"):
    """
    Export a CCSpliceCoverPlateWeldedCAD model to IFC4.

    Args:
        cad_obj: Fully initialized CCSpliceCoverPlateWeldedCAD instance
        output_path: Path for the output .ifc file
        steel_grade: Steel grade for material assignment

    Returns:
        Path to the generated .ifc file
    """
    ifc_data = create_ifc_file(
        project_name="CC Splice Cover Plate Welded Connection",
        description="Column-to-Column Splice Cover Plate Welded Connection per IS 800"
    )

    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    storey_placement = storey.ObjectPlacement

    # Materials
    steel_mat = create_material_with_properties(f, oh, steel_grade)

    all_elements = []
    structural_elements = []

    # ---- COLUMN LEFT (Bottom) ----
    col_left_model = getattr(cad_obj, 'columnModel', None) or getattr(cad_obj, 'column1Model', None)
    if col_left_model is not None:
        col_shape = _safe_convert(f, col_left_model, body_ctx, "Column Left")
        if col_shape:
            col_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            col = f.createIfcColumn(
                ifcopenshell.guid.new(), oh,
                "Column Bottom", "Bottom column in splice connection",
                None, col_placement, col_shape, None, "COLUMN"
            )
            attach_quantities(f, col, col_left_model, oh, "ColumnBottomQuantities")
            all_elements.append(col)
            structural_elements.append(col)

    # ---- COLUMN RIGHT (Top) ----
    col_right_model = getattr(cad_obj, 'column1Model', None) or getattr(cad_obj, 'column2Model', None)
    if col_right_model is not None and col_right_model is not col_left_model:
        col_r_shape = _safe_convert(f, col_right_model, body_ctx, "Column Right")
        if col_r_shape:
            col_r_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            col_r = f.createIfcColumn(
                ifcopenshell.guid.new(), oh,
                "Column Top", "Top column in splice connection",
                None, col_r_placement, col_r_shape, None, "COLUMN"
            )
            attach_quantities(f, col_r, col_right_model, oh, "ColumnTopQuantities")
            all_elements.append(col_r)
            structural_elements.append(col_r)

    # ---- COVER PLATES ----
    # The CCSplice module uses various naming conventions for plates
    plate_attrs = [
        ("Outer Flange Plate Top", "outerFlangeTopModel"),
        ("Outer Flange Plate Bottom", "outerFlangeBottomModel"),
        ("Inner Flange Plate Top", "innerFlangeTopModel"),
        ("Inner Flange Plate Bottom", "innerFlangeBottomModel"),
        ("Flange Cover Plate Above", "plateAbvFlangeModel"),
        ("Flange Cover Plate Below", "plateBelwFlangeModel"),
        ("Web Plate Left", "WebPlateLeftModel"),
        ("Web Plate Right", "WebPlateRightModel"),
        ("Web Cover Plate Left", "webPlateLModel"),
        ("Web Cover Plate Right", "webPlateRModel"),
        ("Flange Plate 1", "flangePlate1Model"),
        ("Flange Plate 2", "flangePlate2Model"),
        ("Flange Plate 3", "flangePlate3Model"),
        ("Flange Plate 4", "flangePlate4Model"),
        ("Inner Flange Plate 1", "innerFlangePlate1Model"),
        ("Inner Flange Plate 2", "innerFlangePlate2Model"),
        ("Inner Flange Plate 3", "innerFlangePlate3Model"),
        ("Inner Flange Plate 4", "innerFlangePlate4Model"),
    ]

    for plate_name, plate_attr in plate_attrs:
        plate_model = getattr(cad_obj, plate_attr, None)
        if plate_model is not None:
            plate_shape = _safe_convert(f, plate_model, body_ctx, plate_name)
            if plate_shape:
                plate_placement = create_local_placement(
                    f, (0.0, 0.0, 0.0), relative_to=storey_placement
                )
                plate = f.createIfcPlate(
                    ifcopenshell.guid.new(), oh,
                    plate_name, f"Cover plate: {plate_name}",
                    None, plate_placement, plate_shape, None, "NOTDEFINED"
                )
                attach_quantities(f, plate, plate_model, oh,
                                 f"{plate_name.replace(' ', '')}Quantities")
                all_elements.append(plate)
                structural_elements.append(plate)

    # ---- WELDS ----
    weld_attrs = [
        ("Weld Left", "weldModelLeft"),
        ("Weld Right", "weldModelRight"),
        ("Weld Top Left", "weldTopLeftModel"),
        ("Weld Top Right", "weldTopRightModel"),
        ("Weld Bottom Left", "weldBottomLeftModel"),
        ("Weld Bottom Right", "weldBottomRightModel"),
        ("Weld Web Left", "weldWebLeftModel"),
        ("Weld Web Right", "weldWebRightModel"),
        ("Weld Flange 1", "weldFlange1Model"),
        ("Weld Flange 2", "weldFlange2Model"),
        ("Weld Flange 3", "weldFlange3Model"),
        ("Weld Flange 4", "weldFlange4Model"),
        ("Weld Web 1", "weldWeb1Model"),
        ("Weld Web 2", "weldWeb2Model"),
    ]

    for weld_name, weld_attr in weld_attrs:
        weld_model = getattr(cad_obj, weld_attr, None)
        if weld_model is not None:
            weld_shape = _safe_convert(f, weld_model, body_ctx, weld_name)
            if weld_shape:
                weld_placement = create_local_placement(
                    f, (0.0, 0.0, 0.0), relative_to=storey_placement
                )
                weld = f.createIfcBuildingElementProxy(
                    ifcopenshell.guid.new(), oh,
                    weld_name, f"Weld element: {weld_name}",
                    "Weld", weld_placement, weld_shape, None, "NOTDEFINED"
                )
                attach_quantities(f, weld, weld_model, oh,
                                 f"{weld_name.replace(' ', '')}Quantities")
                all_elements.append(weld)

    # Assign material
    if structural_elements:
        assign_material(f, structural_elements, steel_mat, oh)

    # Contain in storey
    if all_elements:
        f.createIfcRelContainedInSpatialStructure(
            ifcopenshell.guid.new(), oh,
            "Storey Containment", None,
            all_elements, storey
        )

    f.write(output_path)
    print(f"[CC Splice Cover Plate Welded] IFC file written to: {output_path}")
    print(f"  Elements created: {len(all_elements)}")

    return output_path
