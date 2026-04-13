"""
bb_cad.py — IFC Exporter for Beam-to-Beam Cover Plate Bolted Connection

Maps BBCoverPlateBoltedCAD components to IFC entities:
    - beamLModel / beamRModel        → IfcBeam
    - plateAbvFlangeModel             → IfcPlate (Top Flange Plate)
    - plateBelwFlangeModel            → IfcPlate (Bottom Flange Plate)
    - innerplateAbvFlange*            → IfcPlate (Inner Flange Plates)
    - innerplateBelwFlange*           → IfcPlate (Inner Flange Plates)
    - WebPlateLeftModel               → IfcPlate (Web Plate Left)
    - WebPlateRightModel              → IfcPlate (Web Plate Right)
    - nut_bolt_array_AF/BF/Web        → IfcFastener (Bolt Groups)
"""

import sys
import os
import ifcopenshell
import ifcopenshell.guid

# Add parent to path for relative imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep, shapes_to_single_brep
from ifc_wrapper.ifc_placement import create_local_placement, create_global_placement
from ifc_wrapper.ifc_quantities import attach_quantities, attach_bolt_count
from ifc_wrapper.ifc_materials import (
    create_material_with_properties,
    create_bolt_material,
    assign_material,
)


def export_bb_coverplate_bolted(cad_obj, output_path, steel_grade="E 250 (Fe 410 W A)",
                                 bolt_grade="8.8"):
    """
    Export a BBCoverPlateBoltedCAD model to IFC4.

    Args:
        cad_obj: Fully initialized BBCoverPlateBoltedCAD instance
                 (create_3DModel() must have been called)
        output_path: Path for the output .ifc file
        steel_grade: Steel grade for material assignment
        bolt_grade: Bolt grade string (e.g., "8.8")

    Returns:
        Path to the generated .ifc file
    """
    # 1. Create IFC file with hierarchy
    ifc_data = create_ifc_file(
        project_name="BB Cover Plate Bolted Connection",
        description="Beam-to-Beam Cover Plate Bolted Moment Connection per IS 800"
    )

    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]

    # Get storey placement for relative positioning
    storey_placement = storey.ObjectPlacement

    # 2. Create materials
    steel_mat = create_material_with_properties(f, oh, steel_grade)
    bolt_mat = create_bolt_material(f, bolt_grade)

    all_elements = []

    # ---- LEFT BEAM ----
    if cad_obj.beamLModel is not None:
        beam_l_shape = shape_to_ifc_brep(f, cad_obj.beamLModel, body_ctx)
        beam_l_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        beam_l = f.createIfcBeam(
            ifcopenshell.guid.new(), oh,
            "Beam Left", "Left beam of the splice connection",
            None, beam_l_placement, beam_l_shape, None, "BEAM"
        )
        attach_quantities(f, beam_l, cad_obj.beamLModel, oh, "BeamLeftQuantities")
        all_elements.append(beam_l)

    # ---- RIGHT BEAM ----
    if cad_obj.beamRModel is not None:
        beam_r_shape = shape_to_ifc_brep(f, cad_obj.beamRModel, body_ctx)
        beam_r_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        beam_r = f.createIfcBeam(
            ifcopenshell.guid.new(), oh,
            "Beam Right", "Right beam of the splice connection",
            None, beam_r_placement, beam_r_shape, None, "BEAM"
        )
        attach_quantities(f, beam_r, cad_obj.beamRModel, oh, "BeamRightQuantities")
        all_elements.append(beam_r)

    # ---- TOP FLANGE PLATE ----
    if cad_obj.plateAbvFlangeModel is not None:
        plate_af_shape = shape_to_ifc_brep(f, cad_obj.plateAbvFlangeModel, body_ctx)
        plate_af_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        plate_af = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            "Top Flange Plate", "Cover plate above top flange",
            None, plate_af_placement, plate_af_shape, None, "NOTDEFINED"
        )
        attach_quantities(f, plate_af, cad_obj.plateAbvFlangeModel, oh,
                         "TopFlangePlateQuantities")
        all_elements.append(plate_af)

    # ---- BOTTOM FLANGE PLATE ----
    if cad_obj.plateBelwFlangeModel is not None:
        plate_bf_shape = shape_to_ifc_brep(f, cad_obj.plateBelwFlangeModel, body_ctx)
        plate_bf_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        plate_bf = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            "Bottom Flange Plate", "Cover plate below bottom flange",
            None, plate_bf_placement, plate_bf_shape, None, "NOTDEFINED"
        )
        attach_quantities(f, plate_bf, cad_obj.plateBelwFlangeModel, oh,
                         "BottomFlangePlateQuantities")
        all_elements.append(plate_bf)

    # ---- WEB PLATE LEFT ----
    if cad_obj.WebPlateLeftModel is not None:
        wp_l_shape = shape_to_ifc_brep(f, cad_obj.WebPlateLeftModel, body_ctx)
        wp_l_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        wp_l = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            "Web Plate Left", "Web splice plate (left side)",
            None, wp_l_placement, wp_l_shape, None, "NOTDEFINED"
        )
        attach_quantities(f, wp_l, cad_obj.WebPlateLeftModel, oh,
                         "WebPlateLeftQuantities")
        all_elements.append(wp_l)

    # ---- WEB PLATE RIGHT ----
    if cad_obj.WebPlateRightModel is not None:
        wp_r_shape = shape_to_ifc_brep(f, cad_obj.WebPlateRightModel, body_ctx)
        wp_r_placement = create_local_placement(
            f, (0.0, 0.0, 0.0), relative_to=storey_placement
        )
        wp_r = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            "Web Plate Right", "Web splice plate (right side)",
            None, wp_r_placement, wp_r_shape, None, "NOTDEFINED"
        )
        attach_quantities(f, wp_r, cad_obj.WebPlateRightModel, oh,
                         "WebPlateRightQuantities")
        all_elements.append(wp_r)

    # ---- INNER FLANGE PLATES (if not Outside preference) ----
    inner_plates = {
        "Inner Top Flange Front": "innerplateAbvFlangeFrontModel",
        "Inner Top Flange Back": "innerplateAbvFlangeBackModel",
        "Inner Bottom Flange Front": "innerplateBelwFlangeFrontModel",
        "Inner Bottom Flange Back": "innerplateBelwFlangeBackModel",
    }

    for plate_name, attr_name in inner_plates.items():
        model = getattr(cad_obj, attr_name, None)
        if model is not None:
            ip_shape = shape_to_ifc_brep(f, model, body_ctx)
            ip_placement = create_local_placement(
                f, (0.0, 0.0, 0.0), relative_to=storey_placement
            )
            ip = f.createIfcPlate(
                ifcopenshell.guid.new(), oh,
                plate_name, f"Inner flange splice plate: {plate_name}",
                None, ip_placement, ip_shape, None, "NOTDEFINED"
            )
            attach_quantities(f, ip, model, oh,
                             f"{plate_name.replace(' ', '')}Quantities")
            all_elements.append(ip)

    # ---- BOLT ARRAYS ----
    bolt_groups = {
        "Top Flange Bolts": "nut_bolt_array_AF",
        "Bottom Flange Bolts": "nut_bolt_array_BF",
        "Web Bolts": "nut_bolt_array_Web",
    }

    bolt_getter_map = {
        "nut_bolt_array_AF": "get_modelsAF",
        "nut_bolt_array_BF": "get_modelsBF",
        "nut_bolt_array_Web": "get_modelsW",
    }

    for group_name, attr_name in bolt_groups.items():
        array_obj = getattr(cad_obj, attr_name, None)
        if array_obj is not None:
            getter_name = bolt_getter_map[attr_name]
            getter = getattr(array_obj, getter_name, None)
            if getter:
                bolt_shapes = getter()
                if bolt_shapes:
                    bolt_brep = shapes_to_single_brep(f, bolt_shapes, body_ctx)
                    bolt_placement = create_local_placement(
                        f, (0.0, 0.0, 0.0), relative_to=storey_placement
                    )
                    bolt_elem = f.createIfcFastener(
                        ifcopenshell.guid.new(), oh,
                        group_name, f"Bolt group: {group_name}",
                        None, bolt_placement, bolt_brep, None, "NOTDEFINED"
                    )
                    attach_bolt_count(f, bolt_elem, len(bolt_shapes), oh,
                                    f"{group_name.replace(' ', '')}Count")
                    assign_material(f, bolt_elem, bolt_mat, oh)
                    all_elements.append(bolt_elem)

    # 3. Assign steel material to all structural elements (not bolts)
    structural_elements = [e for e in all_elements
                          if e.is_a("IfcBeam") or e.is_a("IfcPlate")]
    if structural_elements:
        assign_material(f, structural_elements, steel_mat, oh)

    # 4. Contain all elements in the storey
    if all_elements:
        f.createIfcRelContainedInSpatialStructure(
            ifcopenshell.guid.new(), oh,
            "Storey Containment", "All connection elements in ground storey",
            all_elements, storey
        )

    # 5. Write file
    f.write(output_path)
    print(f"[BB Cover Plate Bolted] IFC file written to: {output_path}")
    print(f"  Elements created: {len(all_elements)}")

    return output_path
