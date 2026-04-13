"""
ifc_quantities.py — Bill of Quantities (BoQ) Computation and Attachment

Computes geometric quantities (Length, Area, Volume, Weight) from
TopoDS_Shape objects using BRepGProp and attaches them as
IfcElementQuantity property sets.

Steel density: 7850 kg/m³ (IS 800 standard structural steel)
"""

from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib

import ifcopenshell
import ifcopenshell.guid

# IS 800 structural steel density in kg/m³
STEEL_DENSITY = 7850.0


def compute_volume(shape):
    """
    Compute the volume of a TopoDS_Shape in mm³.

    Args:
        shape: OCC TopoDS_Shape

    Returns:
        float: volume in mm³
    """
    props = GProp_GProps()
    brepgprop.VolumeProperties(shape, props)
    return abs(props.Mass())  # Mass() returns volume when no density is set


def compute_surface_area(shape):
    """
    Compute the surface area of a TopoDS_Shape in mm².

    Args:
        shape: OCC TopoDS_Shape

    Returns:
        float: surface area in mm²
    """
    props = GProp_GProps()
    brepgprop.SurfaceProperties(shape, props)
    return abs(props.Mass())


def compute_bounding_box(shape):
    """
    Compute the axis-aligned bounding box of a shape.

    Returns:
        dict with keys: xmin, ymin, zmin, xmax, ymax, zmax, dx, dy, dz
        All values in mm.
    """
    bbox = Bnd_Box()
    brepbndlib.Add(shape, bbox)
    xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
    return {
        "xmin": xmin, "ymin": ymin, "zmin": zmin,
        "xmax": xmax, "ymax": ymax, "zmax": zmax,
        "dx": xmax - xmin,
        "dy": ymax - ymin,
        "dz": zmax - zmin,
    }


def compute_weight_kg(shape, density=STEEL_DENSITY):
    """
    Compute the weight of a shape in kilograms.

    Volume is in mm³, density is in kg/m³.
    Weight = Volume × density × 1e-9 (mm³ → m³ conversion)

    Args:
        shape: OCC TopoDS_Shape
        density: material density in kg/m³ (default: 7850 for steel)

    Returns:
        float: weight in kg
    """
    volume_mm3 = compute_volume(shape)
    return volume_mm3 * density * 1e-9


def compute_length(shape):
    """
    Estimate the dominant length of a shape from its bounding box.

    For structural members, the length is typically the longest
    bounding box dimension.

    Args:
        shape: OCC TopoDS_Shape

    Returns:
        float: estimated length in mm
    """
    bb = compute_bounding_box(shape)
    return max(bb["dx"], bb["dy"], bb["dz"])


def compute_all_quantities(shape, density=STEEL_DENSITY):
    """
    Compute all standard BoQ quantities for a shape.

    Returns:
        dict with keys:
            'volume_mm3': float
            'area_mm2': float
            'weight_kg': float
            'length_mm': float
            'bounding_box': dict
    """
    return {
        "volume_mm3": compute_volume(shape),
        "area_mm2": compute_surface_area(shape),
        "weight_kg": compute_weight_kg(shape, density),
        "length_mm": compute_length(shape),
        "bounding_box": compute_bounding_box(shape),
    }


def attach_quantities(ifc_file, element, shape, owner_history,
                      name="BaseQuantities", density=STEEL_DENSITY):
    """
    Compute quantities from a TopoDS_Shape and attach as IfcElementQuantity.

    Creates:
        - IfcQuantityLength (GrossLength)
        - IfcQuantityArea (GrossSurfaceArea)
        - IfcQuantityVolume (GrossVolume)
        - IfcQuantityWeight (GrossWeight)

    Args:
        ifc_file: ifcopenshell.file
        element: IfcProduct to attach quantities to
        shape: OCC TopoDS_Shape to measure
        owner_history: IfcOwnerHistory
        name: Name for the quantity set
        density: Steel density in kg/m³

    Returns:
        IfcElementQuantity entity
    """
    quantities = compute_all_quantities(shape, density)

    # Create IFC quantity entities
    q_length = ifc_file.createIfcQuantityLength(
        "GrossLength", "Overall length of the element", None,
        quantities["length_mm"]
    )

    q_area = ifc_file.createIfcQuantityArea(
        "GrossSurfaceArea", "Total surface area", None,
        quantities["area_mm2"]
    )

    q_volume = ifc_file.createIfcQuantityVolume(
        "GrossVolume", "Total volume of the element", None,
        quantities["volume_mm3"]
    )

    q_weight = ifc_file.createIfcQuantityWeight(
        "GrossWeight", "Weight based on steel density 7850 kg/m3", None,
        quantities["weight_kg"]
    )

    # Create IfcElementQuantity set
    quantity_set = ifc_file.createIfcElementQuantity(
        ifcopenshell.guid.new(),
        owner_history,
        name,
        "Quantities computed from OCC BRepGProp",
        None,  # MethodOfMeasurement
        [q_length, q_area, q_volume, q_weight],
    )

    # Link to element via IfcRelDefinesByProperties
    ifc_file.createIfcRelDefinesByProperties(
        ifcopenshell.guid.new(),
        owner_history,
        "Quantity Assignment",
        None,
        [element],
        quantity_set,
    )

    return quantity_set


def attach_bolt_count(ifc_file, element, count, owner_history, name="BoltQuantities"):
    """
    Attach a bolt count quantity to an IfcFastener element.

    Args:
        ifc_file: ifcopenshell.file
        element: IfcFastener element
        count: Number of bolts
        owner_history: IfcOwnerHistory
        name: Name for the quantity set

    Returns:
        IfcElementQuantity entity
    """
    q_count = ifc_file.createIfcQuantityCount(
        "BoltCount", "Number of bolts in the array", None,
        float(count)
    )

    quantity_set = ifc_file.createIfcElementQuantity(
        ifcopenshell.guid.new(),
        owner_history,
        name,
        "Bolt group quantities",
        None,
        [q_count],
    )

    ifc_file.createIfcRelDefinesByProperties(
        ifcopenshell.guid.new(),
        owner_history,
        "Bolt Quantity Assignment",
        None,
        [element],
        quantity_set,
    )

    return quantity_set
