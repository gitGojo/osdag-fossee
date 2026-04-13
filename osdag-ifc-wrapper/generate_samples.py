"""
generate_samples.py — Generate sample IFC files using synthetic OCC shapes.

This script creates demonstration IFC files without requiring the full Osdag
design engine. It uses BRepPrimAPI shapes to simulate structural components
and exports them through the IFC wrapper pipeline.

Usage:
    conda activate osdag-env
    python generate_samples.py
"""

import os
import sys
import ifcopenshell
import ifcopenshell.guid

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCC.Core.gp import gp_Pnt, gp_Ax2, gp_Dir

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep, shapes_to_single_brep
from ifc_wrapper.ifc_placement import create_local_placement
from ifc_wrapper.ifc_quantities import attach_quantities, attach_bolt_count
from ifc_wrapper.ifc_materials import (
    create_material_with_properties,
    create_bolt_material,
    assign_material,
)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_output")


def make_i_section(depth, width, flange_t, web_t, length):
    """
    Create a simplified I-section beam using box primitives.

    Args:
        depth: Total section depth (mm)
        width: Flange width (mm)
        flange_t: Flange thickness (mm)
        web_t: Web thickness (mm)
        length: Member length (mm)

    Returns:
        TopoDS_Shape of the I-section
    """
    # Top flange
    top_flange = BRepPrimAPI_MakeBox(
        gp_Pnt(-width / 2, 0, depth / 2 - flange_t),
        gp_Pnt(width / 2, length, depth / 2)
    ).Shape()

    # Bottom flange
    bot_flange = BRepPrimAPI_MakeBox(
        gp_Pnt(-width / 2, 0, -depth / 2),
        gp_Pnt(width / 2, length, -depth / 2 + flange_t)
    ).Shape()

    # Web
    web = BRepPrimAPI_MakeBox(
        gp_Pnt(-web_t / 2, 0, -depth / 2 + flange_t),
        gp_Pnt(web_t / 2, length, depth / 2 - flange_t)
    ).Shape()

    # Fuse
    fused = BRepAlgoAPI_Fuse(top_flange, bot_flange).Shape()
    fused = BRepAlgoAPI_Fuse(fused, web).Shape()

    return fused


def make_plate(length, width, thickness, origin=(0, 0, 0)):
    """Create a rectangular plate."""
    x, y, z = origin
    return BRepPrimAPI_MakeBox(
        gp_Pnt(x, y, z),
        gp_Pnt(x + length, y + width, z + thickness)
    ).Shape()


def make_bolt(radius, head_h, shank_h, origin_x, origin_y, origin_z):
    """Create a simplified bolt (cylinder)."""
    ax = gp_Ax2(gp_Pnt(origin_x, origin_y, origin_z), gp_Dir(0, 0, -1))
    return BRepPrimAPI_MakeCylinder(ax, radius, shank_h + head_h).Shape()


def generate_bb_cad_sample():
    """Generate Beam-to-Beam Cover Plate Bolted sample."""
    print("\n=== Generating BB Cover Plate Bolted sample ===")

    ifc_data = create_ifc_file(
        "BB Cover Plate Bolted Connection",
        "Sample Beam-to-Beam Cover Plate Bolted Moment Connection"
    )
    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    sp = storey.ObjectPlacement

    steel_mat = create_material_with_properties(f, oh, "E 250 (Fe 410 W A)")
    bolt_mat = create_bolt_material(f, "8.8")
    elements = []

    # Left beam: ISMB 300, length 500mm
    beam_l = make_i_section(300, 140, 12.4, 7.5, 500)
    beam_l_brep = shape_to_ifc_brep(f, beam_l, body_ctx)
    beam_l_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    beam_l_elem = f.createIfcBeam(
        ifcopenshell.guid.new(), oh,
        "Beam Left (ISMB 300)", "Left beam member",
        None, beam_l_pl, beam_l_brep, None, "BEAM"
    )
    attach_quantities(f, beam_l_elem, beam_l, oh, "BeamLeftQuantities")
    elements.append(beam_l_elem)

    # Right beam: offset by gap
    gap = 10.0
    beam_r = make_i_section(300, 140, 12.4, 7.5, 500)
    beam_r_brep = shape_to_ifc_brep(f, beam_r, body_ctx)
    beam_r_pl = create_local_placement(f, (0, 500 + gap, 0), relative_to=sp)
    beam_r_elem = f.createIfcBeam(
        ifcopenshell.guid.new(), oh,
        "Beam Right (ISMB 300)", "Right beam member",
        None, beam_r_pl, beam_r_brep, None, "BEAM"
    )
    attach_quantities(f, beam_r_elem, beam_r, oh, "BeamRightQuantities")
    elements.append(beam_r_elem)

    # Top flange plate
    plate_l = 400.0
    plate_w = 140.0
    plate_t = 12.0
    top_plate = make_plate(plate_w, plate_l, plate_t,
                           origin=(-plate_w / 2, 500 / 2 + gap / 2 - plate_l / 2, 300 / 2))
    tp_brep = shape_to_ifc_brep(f, top_plate, body_ctx)
    tp_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    tp_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "Top Flange Cover Plate", "Cover plate above top flange",
        None, tp_pl, tp_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, tp_elem, top_plate, oh, "TopPlateQuantities")
    elements.append(tp_elem)

    # Bottom flange plate
    bot_plate = make_plate(plate_w, plate_l, plate_t,
                           origin=(-plate_w / 2, 500 / 2 + gap / 2 - plate_l / 2, -300 / 2 - plate_t))
    bp_brep = shape_to_ifc_brep(f, bot_plate, body_ctx)
    bp_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    bp_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "Bottom Flange Cover Plate", "Cover plate below bottom flange",
        None, bp_pl, bp_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, bp_elem, bot_plate, oh, "BottomPlateQuantities")
    elements.append(bp_elem)

    # Web plates (left and right of web)
    web_pl_l = make_plate(7.5, plate_l, 200, origin=(-7.5 - 7.5 / 2, 500 / 2 + gap / 2 - plate_l / 2, -100))
    wpl_brep = shape_to_ifc_brep(f, web_pl_l, body_ctx)
    wpl_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    wpl_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "Web Plate Left", "Web splice plate (left)",
        None, wpl_pl, wpl_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, wpl_elem, web_pl_l, oh, "WebPlateLeftQuantities")
    elements.append(wpl_elem)

    # Sample bolts
    bolts = []
    for i in range(4):
        for j in range(2):
            bolt = make_bolt(8, 5, 40,
                            -40 + j * 80,
                            500 / 2 + gap / 2 - 100 + i * 60,
                            300 / 2 + 12)
            bolts.append(bolt)

    if bolts:
        bolt_brep = shapes_to_single_brep(f, bolts, body_ctx)
        bolt_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
        bolt_elem = f.createIfcFastener(
            ifcopenshell.guid.new(), oh,
            "Flange Bolt Array", "Top flange bolts",
            None, bolt_pl, bolt_brep, None, "NOTDEFINED"
        )
        attach_bolt_count(f, bolt_elem, len(bolts), oh)
        assign_material(f, bolt_elem, bolt_mat, oh)
        elements.append(bolt_elem)

    # Assign material & contain
    structural = [e for e in elements if e.is_a("IfcBeam") or e.is_a("IfcPlate")]
    assign_material(f, structural, steel_mat, oh)

    f.createIfcRelContainedInSpatialStructure(
        ifcopenshell.guid.new(), oh,
        "Storey Containment", None, elements, storey
    )

    output = os.path.join(OUTPUT_DIR, "bb_cad.ifc")
    f.write(output)
    print(f"  Written: {output} ({len(elements)} elements)")
    return output


def generate_bc_endplate_sample():
    """Generate BC End Plate sample."""
    print("\n=== Generating BC End Plate sample ===")

    ifc_data = create_ifc_file(
        "BC End Plate Connection",
        "Sample Beam-to-Column End Plate Moment Connection"
    )
    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    sp = storey.ObjectPlacement

    steel_mat = create_material_with_properties(f, oh, "E 350 (Fe 490)")
    bolt_mat = create_bolt_material(f, "10.9")
    elements = []

    # Column (ISHB 300, vertical along Z)
    col = make_i_section(300, 250, 10.6, 7.6, 1000)
    col_brep = shape_to_ifc_brep(f, col, body_ctx)
    col_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    col_elem = f.createIfcColumn(
        ifcopenshell.guid.new(), oh,
        "Column (ISHB 300)", "Supporting column",
        None, col_pl, col_brep, None, "COLUMN"
    )
    attach_quantities(f, col_elem, col, oh, "ColumnQuantities")
    elements.append(col_elem)

    # Beam (ISMB 250, horizontal along Y)
    beam = make_i_section(250, 125, 12.5, 6.9, 600)
    beam_brep = shape_to_ifc_brep(f, beam, body_ctx)
    beam_pl = create_local_placement(f, (0, 0, 375), relative_to=sp)
    beam_elem = f.createIfcBeam(
        ifcopenshell.guid.new(), oh,
        "Beam (ISMB 250)", "Connected beam",
        None, beam_pl, beam_brep, None, "BEAM"
    )
    attach_quantities(f, beam_elem, beam, oh, "BeamQuantities")
    elements.append(beam_elem)

    # End plate
    ep = make_plate(200, 350, 20, origin=(-100, -10, 375 - 175))
    ep_brep = shape_to_ifc_brep(f, ep, body_ctx)
    ep_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    ep_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "End Plate", "Beam end plate",
        None, ep_pl, ep_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, ep_elem, ep, oh, "EndPlateQuantities")
    elements.append(ep_elem)

    # Bolts (2 rows × 3 columns)
    bolts = []
    for r in range(3):
        for c in range(2):
            bolt = make_bolt(10, 6, 50,
                            -60 + c * 120,
                            -10,
                            375 - 125 + r * 100)
            bolts.append(bolt)

    bolt_brep = shapes_to_single_brep(f, bolts, body_ctx)
    bolt_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    bolt_elem = f.createIfcFastener(
        ifcopenshell.guid.new(), oh,
        "End Plate Bolt Group", "Bolts connecting beam to column",
        None, bolt_pl, bolt_brep, None, "NOTDEFINED"
    )
    attach_bolt_count(f, bolt_elem, len(bolts), oh)
    assign_material(f, bolt_elem, bolt_mat, oh)
    elements.append(bolt_elem)

    structural = [e for e in elements if not e.is_a("IfcFastener")]
    assign_material(f, structural, steel_mat, oh)

    f.createIfcRelContainedInSpatialStructure(
        ifcopenshell.guid.new(), oh,
        "Storey Containment", None, elements, storey
    )

    output = os.path.join(OUTPUT_DIR, "bc_endplate.ifc")
    f.write(output)
    print(f"  Written: {output} ({len(elements)} elements)")
    return output


def generate_cc_splice_sample():
    """Generate CC Splice Cover Plate Welded sample."""
    print("\n=== Generating CC Splice Cover Plate Welded sample ===")

    ifc_data = create_ifc_file(
        "CC Splice Cover Plate Welded",
        "Sample Column-to-Column Splice Cover Plate Welded Connection"
    )
    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    sp = storey.ObjectPlacement

    steel_mat = create_material_with_properties(f, oh, "E 250 (Fe 410 W A)")
    elements = []

    # Bottom column
    col_bot = make_i_section(300, 250, 10.6, 7.6, 500)
    col_bot_brep = shape_to_ifc_brep(f, col_bot, body_ctx)
    col_bot_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    col_bot_elem = f.createIfcColumn(
        ifcopenshell.guid.new(), oh,
        "Column Bottom", "Lower column segment",
        None, col_bot_pl, col_bot_brep, None, "COLUMN"
    )
    attach_quantities(f, col_bot_elem, col_bot, oh, "ColumnBottomQuantities")
    elements.append(col_bot_elem)

    # Top column
    gap = 5.0
    col_top = make_i_section(300, 250, 10.6, 7.6, 500)
    col_top_brep = shape_to_ifc_brep(f, col_top, body_ctx)
    col_top_pl = create_local_placement(f, (0, 500 + gap, 0), relative_to=sp)
    col_top_elem = f.createIfcColumn(
        ifcopenshell.guid.new(), oh,
        "Column Top", "Upper column segment",
        None, col_top_pl, col_top_brep, None, "COLUMN"
    )
    attach_quantities(f, col_top_elem, col_top, oh, "ColumnTopQuantities")
    elements.append(col_top_elem)

    # Flange cover plates
    for z_offset, name in [(300 / 2, "Outer Top"), (-300 / 2 - 10, "Outer Bottom")]:
        plate = make_plate(250, 300, 10, origin=(-125, 350, z_offset))
        p_brep = shape_to_ifc_brep(f, plate, body_ctx)
        p_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
        p_elem = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            f"Flange Plate {name}", f"Flange cover plate ({name})",
            None, p_pl, p_brep, None, "NOTDEFINED"
        )
        attach_quantities(f, p_elem, plate, oh, f"FlangePlate{name.replace(' ', '')}Qty")
        elements.append(p_elem)

    # Web plates
    for x_offset, name in [(-7.6 / 2 - 10, "Left"), (7.6 / 2, "Right")]:
        wp = make_plate(10, 300, 200, origin=(x_offset, 350, -100))
        wp_brep = shape_to_ifc_brep(f, wp, body_ctx)
        wp_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
        wp_elem = f.createIfcPlate(
            ifcopenshell.guid.new(), oh,
            f"Web Plate {name}", f"Web cover plate ({name})",
            None, wp_pl, wp_brep, None, "NOTDEFINED"
        )
        attach_quantities(f, wp_elem, wp, oh, f"WebPlate{name}Qty")
        elements.append(wp_elem)

    # Welds (simplified as thin boxes)
    weld = make_plate(250, 5, 5, origin=(-125, 348, 300 / 2 - 10.6))
    w_brep = shape_to_ifc_brep(f, weld, body_ctx)
    w_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    w_elem = f.createIfcBuildingElementProxy(
        ifcopenshell.guid.new(), oh,
        "Flange Weld", "Fillet weld at flange",
        "Weld", w_pl, w_brep, None, "NOTDEFINED"
    )
    elements.append(w_elem)

    structural = [e for e in elements if not e.is_a("IfcBuildingElementProxy")]
    assign_material(f, structural, steel_mat, oh)

    f.createIfcRelContainedInSpatialStructure(
        ifcopenshell.guid.new(), oh,
        "Storey Containment", None, elements, storey
    )

    output = os.path.join(OUTPUT_DIR, "cc_splice.ifc")
    f.write(output)
    print(f"  Written: {output} ({len(elements)} elements)")
    return output


def generate_tension_sample():
    """Generate Tension Member Bolted to End Gusset sample."""
    print("\n=== Generating Tension Member Bolted sample ===")

    ifc_data = create_ifc_file(
        "Tension Member Bolted Connection",
        "Sample Tension Member Bolted to End Gusset Connection"
    )
    f = ifc_data["file"]
    oh = ifc_data["owner_history"]
    storey = ifc_data["storey"]
    body_ctx = ifc_data["body_context"]
    sp = storey.ObjectPlacement

    steel_mat = create_material_with_properties(f, oh, "E 250 (Fe 410 W A)")
    bolt_mat = create_bolt_material(f, "8.8")
    elements = []

    # Angle member (simplified as L-shape using two boxes)
    leg_a = 90.0
    leg_b = 65.0
    thickness = 10.0
    member_length = 1000.0

    vert_leg = BRepPrimAPI_MakeBox(
        gp_Pnt(0, 0, 0),
        gp_Pnt(thickness, member_length, leg_a)
    ).Shape()

    horiz_leg = BRepPrimAPI_MakeBox(
        gp_Pnt(0, 0, 0),
        gp_Pnt(leg_b, member_length, thickness)
    ).Shape()

    angle = BRepAlgoAPI_Fuse(vert_leg, horiz_leg).Shape()

    angle_brep = shape_to_ifc_brep(f, angle, body_ctx)
    angle_pl = create_local_placement(f, (-200, 0, 0), relative_to=sp)
    angle_elem = f.createIfcMember(
        ifcopenshell.guid.new(), oh,
        "Tension Member (ISA 90x65x10)", "Single angle tension member",
        None, angle_pl, angle_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, angle_elem, angle, oh, "MemberQuantities")
    elements.append(angle_elem)

    # Gusset plate 1 (left)
    gusset1 = make_plate(120, 200, 10, origin=(-10, 0, -50))
    g1_brep = shape_to_ifc_brep(f, gusset1, body_ctx)
    g1_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    g1_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "Gusset Plate Left", "Left end gusset plate",
        None, g1_pl, g1_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, g1_elem, gusset1, oh, "GussetPlate1Qty")
    elements.append(g1_elem)

    # Gusset plate 2 (right)
    gusset2 = make_plate(120, 200, 10, origin=(-10, member_length - 200 - 200, -50))
    g2_brep = shape_to_ifc_brep(f, gusset2, body_ctx)
    g2_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    g2_elem = f.createIfcPlate(
        ifcopenshell.guid.new(), oh,
        "Gusset Plate Right", "Right end gusset plate",
        None, g2_pl, g2_brep, None, "NOTDEFINED"
    )
    attach_quantities(f, g2_elem, gusset2, oh, "GussetPlate2Qty")
    elements.append(g2_elem)

    # Bolts at left end
    bolts_l = []
    for r in range(3):
        for c in range(2):
            bolt = make_bolt(8, 5, 30,
                            -10 + 30 + c * 50,
                            40 + r * 60,
                            -10)
            bolts_l.append(bolt)

    bolt_brep = shapes_to_single_brep(f, bolts_l, body_ctx)
    bolt_pl = create_local_placement(f, (0, 0, 0), relative_to=sp)
    bolt_elem = f.createIfcFastener(
        ifcopenshell.guid.new(), oh,
        "Bolt Array Left", "Left end bolt group",
        None, bolt_pl, bolt_brep, None, "NOTDEFINED"
    )
    attach_bolt_count(f, bolt_elem, len(bolts_l), oh)
    assign_material(f, bolt_elem, bolt_mat, oh)
    elements.append(bolt_elem)

    structural = [e for e in elements if not e.is_a("IfcFastener")]
    assign_material(f, structural, steel_mat, oh)

    f.createIfcRelContainedInSpatialStructure(
        ifcopenshell.guid.new(), oh,
        "Storey Containment", None, elements, storey
    )

    output = os.path.join(OUTPUT_DIR, "tension.ifc")
    f.write(output)
    print(f"  Written: {output} ({len(elements)} elements)")
    return output


def main():
    """Generate all sample IFC files."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 60)
    print("Osdag IFC Wrapper — Sample Generation")
    print("=" * 60)

    generated = []
    generated.append(generate_bb_cad_sample())
    generated.append(generate_bc_endplate_sample())
    generated.append(generate_cc_splice_sample())
    generated.append(generate_tension_sample())

    print("\n" + "=" * 60)
    print(f"Done! Generated {len(generated)} IFC files in: {OUTPUT_DIR}")
    for path in generated:
        size = os.path.getsize(path) / 1024
        print(f"  {os.path.basename(path):25s} — {size:.1f} KB")
    print("=" * 60)


if __name__ == "__main__":
    main()
