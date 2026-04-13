"""
bc_endplate.py — IFC Exporter for Beam-to-Column End Plate Connection

Maps CADGroove / CADFillet / CADcolwebGroove components to IFC entities:
    - columnModel             → IfcColumn
    - beamModel               → IfcBeam
    - endPlateModel           → IfcPlate (End Plate)
    - Stiffeners              → IfcPlate (with Stiffener designation)
    - weldModelLeft/Right     → IfcBuildingElementProxy (Welds)
    - nut_bolt_array          → IfcFastener (Bolt Group)
"""

import sys
import os
import ifcopenshell
import ifcopenshell.guid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep, shapes_to_single_brep
from ifc_wrapper.ifc_placement import create_local_placement
from ifc_wrapper.ifc_quantities import attach_quantities, attach_bolt_count
from ifc_wrapper.ifc_materials import (
    create_material_with_properties,
    create_bolt_material,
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


def export_bc_endplate(cad_obj, output_path, steel_grade="E 250 (Fe 410 W A)",
                        bolt_grade="8.8", connection_type="Groove"):
    """
    Export a BCEndplate CAD model (CADGroove/CADFillet/CADcolwebGroove) to IFC4.

    The BCEndplate module has multiple CAD classes depending on the connection
    variant. All share a similar component structure accessible via get_models().

    Args:
        cad_obj: Fully initialized BCEndplate CAD instance
        output_path: Path for output .ifc file
        steel_grade: Steel grade for material assignment
        bolt_grade: Bolt grade string
        connection_type: "Groove", "Fillet", or "ColWebGroove"

    Returns:
        Path to the generated .ifc file
    """
    ifc_data = create_ifc_file(
        project_name=f"BC End Plate Connection ({connection_type})",
        description="Beam-to-Column End Plate Moment Connection per IS 800"
    )

    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    storey_placement = storey.ObjectPlacement

    # Materials
    steel_mat = create_material_with_properties(f, oh, steel_grade)
    bolt_mat = create_bolt_material(f, bolt_grade)

    all_elements = []
    structural_elements = []

    # ---- COLUMN ----
    column_model = getattr(cad_obj, 'columnModel', None)
    if column_model is not None:
        col_shape = _safe_convert(f, column_model, body_ctx, "Column")
        if col_shape:
            col_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            col = f.createIfcColumn(
                ifcopenshell.guid.new(), oh,
                "Column", "Supporting column",
                None, col_placement, col_shape, None, "COLUMN"
            )
            attach_quantities(f, col, column_model, oh, "ColumnQuantities")
            all_elements.append(col)
            structural_elements.append(col)

    # ---- BEAM ----
    beam_model = getattr(cad_obj, 'beamModel', None)
    if beam_model is not None:
        beam_shape = _safe_convert(f, beam_model, body_ctx, "Beam")
        if beam_shape:
            beam_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            beam = f.createIfcBeam(
                ifcopenshell.guid.new(), oh,
                "Beam", "Connected beam",
                None, beam_placement, beam_shape, None, "BEAM"
            )
            attach_quantities(f, beam, beam_model, oh, "BeamQuantities")
            all_elements.append(beam)
            structural_elements.append(beam)

    # ---- END PLATE (plateModel) ----
    plate_model = getattr(cad_obj, 'plateModel', None)
    if plate_model is not None:
        plate_shape = _safe_convert(f, plate_model, body_ctx, "End Plate")
        if plate_shape:
            plate_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            plate = f.createIfcPlate(
                ifcopenshell.guid.new(), oh,
                "End Plate", "Beam end plate connection element",
                None, plate_placement, plate_shape, None, "NOTDEFINED"
            )
            attach_quantities(f, plate, plate_model, oh, "EndPlateQuantities")
            all_elements.append(plate)
            structural_elements.append(plate)

    # ---- STIFFENERS ----
    stiffener_attrs = [
        ("Stiffener 1", "stiffener_1Model"),
        ("Stiffener 2", "stiffener_2Model"),
        ("Flange Stiffener 1", "flangeStiffener1Model"),
        ("Flange Stiffener 2", "flangeStiffener2Model"),
        ("Web Stiffener 1", "webStiffener1Model"),
        ("Web Stiffener 2", "webStiffener2Model"),
    ]

    for stiff_name, stiff_attr in stiffener_attrs:
        stiff_model = getattr(cad_obj, stiff_attr, None)
        if stiff_model is not None:
            stiff_shape = _safe_convert(f, stiff_model, body_ctx, stiff_name)
            if stiff_shape:
                stiff_placement = create_local_placement(
                    f, (0.0, 0.0, 0.0), relative_to=storey_placement
                )
                stiff = f.createIfcPlate(
                    ifcopenshell.guid.new(), oh,
                    stiff_name, f"Stiffener plate: {stiff_name}",
                    None, stiff_placement, stiff_shape, None, "NOTDEFINED"
                )
                attach_quantities(f, stiff, stiff_model, oh,
                                 f"{stiff_name.replace(' ', '')}Quantities")
                all_elements.append(stiff)
                structural_elements.append(stiff)

    # ---- WELDS ----
    weld_attrs = [
        ("Weld Left", "weldModelLeft"),
        ("Weld Right", "weldModelRight"),
        ("Weld Above Left", "weldAbvFlgModel_21"),
        ("Weld Above Right", "weldAbvFlgModel_22"),
        ("Weld Below Left", "weldBelwFlgModel_21"),
        ("Weld Below Right", "weldBelwFlgModel_22"),
        ("Weld Web Left", "weldWebModel_11"),
        ("Weld Web Right", "weldWebModel_12"),
    ]

    for weld_name, weld_attr in weld_attrs:
        weld_model = getattr(cad_obj, weld_attr, None)
        if weld_model is not None:
            weld_shape = _safe_convert(f, weld_model, body_ctx, weld_name)
            if weld_shape:
                weld_placement = create_local_placement(
                    f, (0.0, 0.0, 0.0), relative_to=storey_placement
                )
                # No standard IFC weld type — use BuildingElementProxy
                weld = f.createIfcBuildingElementProxy(
                    ifcopenshell.guid.new(), oh,
                    weld_name, f"Weld element: {weld_name}",
                    "Weld", weld_placement, weld_shape, None, "NOTDEFINED"
                )
                attach_quantities(f, weld, weld_model, oh,
                                 f"{weld_name.replace(' ', '')}Quantities")
                all_elements.append(weld)

    # ---- BOLT ARRAY ----
    nut_bolt_array = getattr(cad_obj, 'nut_bolt_array', None)
    if nut_bolt_array is not None:
        getter = getattr(nut_bolt_array, 'get_models', None)
        if getter:
            bolt_shapes = getter()
            if bolt_shapes:
                try:
                    bolt_brep = shapes_to_single_brep(f, bolt_shapes, body_ctx)
                    bolt_placement = create_local_placement(
                        f, (0.0, 0.0, 0.0), relative_to=storey_placement
                    )
                    bolt_elem = f.createIfcFastener(
                        ifcopenshell.guid.new(), oh,
                        "Bolt Group", "Bolt array for end plate connection",
                        None, bolt_placement, bolt_brep, None, "NOTDEFINED"
                    )
                    attach_bolt_count(f, bolt_elem, len(bolt_shapes), oh)
                    assign_material(f, bolt_elem, bolt_mat, oh)
                    all_elements.append(bolt_elem)
                except (ValueError, RuntimeError) as e:
                    print(f"  Warning: Could not convert bolt array: {e}")

    # Assign steel material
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
    print(f"[BC End Plate ({connection_type})] IFC file written to: {output_path}")
    print(f"  Elements created: {len(all_elements)}")

    return output_path
