"""
tension.py — IFC Exporter for Tension Member Bolted to End Gusset Connection

Maps TensionAngleBoltCAD / TensionChannelBoltCAD components to IFC entities:
    - member1_Model / member2_Model   → IfcMember (Angle/Channel sections)
    - plate1_Model / plate2_Model     → IfcPlate (Gusset plates)
    - nutboltArrayLModels/R           → IfcFastener (Bolt arrays)
    - intermittentConnection_Model    → IfcBuildingElementProxy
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


def export_tension_bolted(cad_obj, output_path, steel_grade="E 250 (Fe 410 W A)",
                           bolt_grade="8.8", section_profile="Angles"):
    """
    Export a TensionAngleBoltCAD or TensionChannelBoltCAD model to IFC4.

    Args:
        cad_obj: Fully initialized tension CAD instance
        output_path: Path for the output .ifc file
        steel_grade: Steel grade for material assignment
        bolt_grade: Bolt grade string
        section_profile: "Angles", "Back to Back Angles", "Star Angles",
                        "Channels", or "Back to Back Channels"

    Returns:
        Path to the generated .ifc file
    """
    ifc_data = create_ifc_file(
        project_name=f"Tension Member Bolted Connection ({section_profile})",
        description="Tension Member Bolted to End Gusset Connection per IS 800"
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

    # ---- MEMBER 1 (always present) ----
    member1_model = getattr(cad_obj, 'member1_Model', None)
    if member1_model is not None:
        mem1_shape = _safe_convert(f, member1_model, body_ctx, "Member 1")
        if mem1_shape:
            mem1_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            mem1 = f.createIfcMember(
                ifcopenshell.guid.new(), oh,
                f"Tension Member 1 ({section_profile})",
                f"Primary tension member - {section_profile} section",
                None, mem1_placement, mem1_shape, None, "NOTDEFINED"
            )
            attach_quantities(f, mem1, member1_model, oh, "Member1Quantities")
            all_elements.append(mem1)
            structural_elements.append(mem1)

    # ---- MEMBER 2 (for Back-to-Back / Star configurations) ----
    member2_model = getattr(cad_obj, 'member2_Model', None)
    if member2_model is not None:
        mem2_shape = _safe_convert(f, member2_model, body_ctx, "Member 2")
        if mem2_shape:
            mem2_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            mem2 = f.createIfcMember(
                ifcopenshell.guid.new(), oh,
                f"Tension Member 2 ({section_profile})",
                f"Secondary tension member - {section_profile} section",
                None, mem2_placement, mem2_shape, None, "NOTDEFINED"
            )
            attach_quantities(f, mem2, member2_model, oh, "Member2Quantities")
            all_elements.append(mem2)
            structural_elements.append(mem2)

    # ---- GUSSET PLATE 1 (left end) ----
    plate1_model = getattr(cad_obj, 'plate1_Model', None)
    if plate1_model is not None:
        p1_shape = _safe_convert(f, plate1_model, body_ctx, "Gusset Plate 1")
        if p1_shape:
            p1_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            p1 = f.createIfcPlate(
                ifcopenshell.guid.new(), oh,
                "Gusset Plate Left", "Left end gusset plate",
                None, p1_placement, p1_shape, None, "GUSSET_PLATE"
            )
            attach_quantities(f, p1, plate1_model, oh, "GussetPlate1Quantities")
            all_elements.append(p1)
            structural_elements.append(p1)

    # ---- GUSSET PLATE 2 (right end) ----
    plate2_model = getattr(cad_obj, 'plate2_Model', None)
    if plate2_model is not None:
        p2_shape = _safe_convert(f, plate2_model, body_ctx, "Gusset Plate 2")
        if p2_shape:
            p2_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            p2 = f.createIfcPlate(
                ifcopenshell.guid.new(), oh,
                "Gusset Plate Right", "Right end gusset plate",
                None, p2_placement, p2_shape, None, "GUSSET_PLATE"
            )
            attach_quantities(f, p2, plate2_model, oh, "GussetPlate2Quantities")
            all_elements.append(p2)
            structural_elements.append(p2)

    # ---- BOLT ARRAY LEFT ----
    nutbolt_L = getattr(cad_obj, 'nutboltArrayLModels', None)
    if nutbolt_L is not None:
        try:
            if isinstance(nutbolt_L, list):
                bolt_brep = shapes_to_single_brep(f, nutbolt_L, body_ctx)
                bolt_count = len(nutbolt_L)
            else:
                bolt_brep = shape_to_ifc_brep(f, nutbolt_L, body_ctx)
                bolt_count = 1

            bolt_l_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            bolt_l = f.createIfcFastener(
                ifcopenshell.guid.new(), oh,
                "Bolt Array Left", "Left end bolt group",
                None, bolt_l_placement, bolt_brep, None, "NOTDEFINED"
            )
            attach_bolt_count(f, bolt_l, bolt_count, oh, "BoltArrayLeftCount")
            assign_material(f, bolt_l, bolt_mat, oh)
            all_elements.append(bolt_l)
        except (ValueError, RuntimeError) as e:
            print(f"  Warning: Could not convert bolt array left: {e}")

    # ---- BOLT ARRAY RIGHT ----
    nutbolt_R = getattr(cad_obj, 'nutboltArrayRModels', None)
    if nutbolt_R is not None:
        try:
            if isinstance(nutbolt_R, list):
                bolt_brep_r = shapes_to_single_brep(f, nutbolt_R, body_ctx)
                bolt_count_r = len(nutbolt_R)
            else:
                bolt_brep_r = shape_to_ifc_brep(f, nutbolt_R, body_ctx)
                bolt_count_r = 1

            bolt_r_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            bolt_r = f.createIfcFastener(
                ifcopenshell.guid.new(), oh,
                "Bolt Array Right", "Right end bolt group",
                None, bolt_r_placement, bolt_brep_r, None, "NOTDEFINED"
            )
            attach_bolt_count(f, bolt_r, bolt_count_r, oh, "BoltArrayRightCount")
            assign_material(f, bolt_r, bolt_mat, oh)
            all_elements.append(bolt_r)
        except (ValueError, RuntimeError) as e:
            print(f"  Warning: Could not convert bolt array right: {e}")

    # ---- STAR ANGLES EXTRA BOLT ARRAYS ----
    for sa_name, sa_attr in [("Bolt Array Left SA", "nutboltArrayL_SAModels"),
                              ("Bolt Array Right SA", "nutboltArrayR_SAModels")]:
        sa_model = getattr(cad_obj, sa_attr, None)
        if sa_model is not None:
            try:
                if isinstance(sa_model, list):
                    sa_brep = shapes_to_single_brep(f, sa_model, body_ctx)
                    sa_count = len(sa_model)
                else:
                    sa_brep = shape_to_ifc_brep(f, sa_model, body_ctx)
                    sa_count = 1

                sa_placement = create_local_placement(
                    f, (0.0, 0.0, 0.0), relative_to=storey_placement
                )
                sa_elem = f.createIfcFastener(
                    ifcopenshell.guid.new(), oh,
                    sa_name, f"Star angles bolt array: {sa_name}",
                    None, sa_placement, sa_brep, None, "NOTDEFINED"
                )
                attach_bolt_count(f, sa_elem, sa_count, oh,
                                 f"{sa_name.replace(' ', '')}Count")
                assign_material(f, sa_elem, bolt_mat, oh)
                all_elements.append(sa_elem)
            except (ValueError, RuntimeError) as e:
                print(f"  Warning: Could not convert {sa_name}: {e}")

    # ---- INTERMITTENT CONNECTION (for B2B/Star with long members) ----
    inter_model = getattr(cad_obj, 'intermittentConnection_Model', None)
    if inter_model is not None:
        inter_shape = _safe_convert(f, inter_model, body_ctx, "Intermittent Connection")
        if inter_shape:
            inter_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            inter = f.createIfcBuildingElementProxy(
                ifcopenshell.guid.new(), oh,
                "Intermittent Connection", "Intermediate connection for long members",
                "IntermittentConnection", inter_placement, inter_shape, None, "NOTDEFINED"
            )
            attach_quantities(f, inter, inter_model, oh, "IntermittentConnectionQuantities")
            all_elements.append(inter)

    # Assign steel material to structural elements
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
    print(f"[Tension Bolted ({section_profile})] IFC file written to: {output_path}")
    print(f"  Elements created: {len(all_elements)}")

    return output_path
