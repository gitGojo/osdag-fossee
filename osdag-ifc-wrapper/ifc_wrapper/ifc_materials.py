"""
ifc_materials.py — Material Assignment for IFC Elements

Creates IfcMaterial entities for structural steel and links them
to IFC elements via IfcRelAssociatesMaterial.

Supports common IS 800 steel grades used in Osdag:
    - E 250 (Fe 410 W)
    - E 300
    - E 350
    - E 410
    - E 450
    - S 275 / S 355 (European equivalents)
"""

import ifcopenshell
import ifcopenshell.guid


# Common steel grades — maps display name to IS 800 / EN designation
STEEL_GRADES = {
    "E 250 (Fe 410 W A)": {"fy": 250, "fu": 410, "density": 7850},
    "E 250 (Fe 410 W B)": {"fy": 250, "fu": 410, "density": 7850},
    "E 250 (Fe 410 W C)": {"fy": 250, "fu": 410, "density": 7850},
    "E 300 (Fe 440)": {"fy": 300, "fu": 440, "density": 7850},
    "E 350 (Fe 490)": {"fy": 350, "fu": 490, "density": 7850},
    "E 410 (Fe 540)": {"fy": 410, "fu": 540, "density": 7850},
    "E 450 (Fe 570)": {"fy": 450, "fu": 570, "density": 7850},
    "S 275": {"fy": 275, "fu": 430, "density": 7850},
    "S 355": {"fy": 355, "fu": 510, "density": 7850},
}


def create_material(ifc_file, grade_name="E 250 (Fe 410 W A)", category="Steel"):
    """
    Create an IfcMaterial with optional mechanical properties.

    Args:
        ifc_file: ifcopenshell.file
        grade_name: Steel grade name (e.g., "E 250 (Fe 410 W A)")
        category: Material category (default: "Steel")

    Returns:
        IfcMaterial entity
    """
    material = ifc_file.createIfcMaterial(grade_name, None, category)
    return material


def create_material_with_properties(ifc_file, owner_history,
                                     grade_name="E 250 (Fe 410 W A)"):
    """
    Create an IfcMaterial and attach mechanical property sets.

    Attaches:
        - IfcMaterialProperties with yield strength (fy) and
          ultimate tensile strength (fu)

    Args:
        ifc_file: ifcopenshell.file
        owner_history: IfcOwnerHistory
        grade_name: Steel grade name

    Returns:
        IfcMaterial entity with properties attached
    """
    material = create_material(ifc_file, grade_name)

    # Get properties from lookup table, fallback to E 250
    grade_data = STEEL_GRADES.get(grade_name, STEEL_GRADES["E 250 (Fe 410 W A)"])

    # Create property values
    fy_value = ifc_file.createIfcPropertySingleValue(
        "YieldStrength",
        "Yield strength fy in MPa",
        ifc_file.create_entity("IfcReal", grade_data["fy"]),
        None,
    )

    fu_value = ifc_file.createIfcPropertySingleValue(
        "UltimateTensileStrength",
        "Ultimate tensile strength fu in MPa",
        ifc_file.create_entity("IfcReal", grade_data["fu"]),
        None,
    )

    density_value = ifc_file.createIfcPropertySingleValue(
        "Density",
        "Material density in kg/m3",
        ifc_file.create_entity("IfcReal", grade_data["density"]),
        None,
    )

    # Attach as material properties
    ifc_file.createIfcMaterialProperties(
        "MechanicalProperties",
        "IS 800 mechanical properties",
        [fy_value, fu_value, density_value],
        material,
    )

    return material


def assign_material(ifc_file, elements, material, owner_history):
    """
    Assign a material to one or more IFC elements.

    Creates an IfcRelAssociatesMaterial linking the elements to the material.

    Args:
        ifc_file: ifcopenshell.file
        elements: Single IfcProduct or list of IfcProduct entities
        material: IfcMaterial entity
        owner_history: IfcOwnerHistory

    Returns:
        IfcRelAssociatesMaterial entity
    """
    if not isinstance(elements, (list, tuple)):
        elements = [elements]

    rel = ifc_file.createIfcRelAssociatesMaterial(
        ifcopenshell.guid.new(),
        owner_history,
        "Material Assignment",
        f"Material: {material.Name}",
        elements,
        material,
    )

    return rel


def create_bolt_material(ifc_file, bolt_grade="8.8"):
    """
    Create material for bolts based on grade.

    Common bolt grades per IS 1367 / ISO 898-1:
        - 4.6: fy=240, fu=400
        - 8.8: fy=640, fu=800
        - 10.9: fy=900, fu=1000
        - 12.9: fy=1080, fu=1200

    Args:
        ifc_file: ifcopenshell.file
        bolt_grade: Bolt grade string

    Returns:
        IfcMaterial entity
    """
    bolt_name = f"Bolt Grade {bolt_grade}"
    material = ifc_file.createIfcMaterial(bolt_name, None, "Steel Fastener")
    return material
