"""
ifc_base.py — IFC Project Hierarchy and Setup

Creates the mandatory IFC4 document structure:
    IfcProject → IfcSite → IfcBuilding → IfcBuildingStorey

All units are configured for MILLIMETRES to match Osdag's internal system.
"""

import ifcopenshell
import ifcopenshell.guid
import time
import os


def create_owner_history(ifc_file):
    """
    Create IfcOwnerHistory with application and person stubs.

    Returns:
        IfcOwnerHistory entity
    """
    # Person
    person = ifc_file.createIfcPerson(
        None, "Verma", "Yogesh", None, None, None, None, None
    )

    # Organization
    organization = ifc_file.createIfcOrganization(
        None, "FOSSEE IIT Bombay", "Osdag Project", None, None
    )

    # PersonAndOrganization
    person_org = ifc_file.createIfcPersonAndOrganization(person, organization, None)

    # Application
    application = ifc_file.createIfcApplication(
        organization, "1.0.0", "Osdag IFC Wrapper", "OsdagIFC"
    )

    # OwnerHistory
    owner_history = ifc_file.createIfcOwnerHistory(
        person_org,
        application,
        None,  # State
        "ADDED",  # ChangeAction
        None,  # LastModifiedDate
        person_org,  # LastModifyingUser
        application,  # LastModifyingApplication
        int(time.time()),  # CreationDate
    )

    return owner_history


def create_units(ifc_file):
    """
    Create IfcUnitAssignment configured for millimetres, degrees, and seconds.

    Osdag internally works in millimetres for all geometric dimensions.

    Returns:
        IfcUnitAssignment entity
    """
    # Length unit: MILLIMETRE
    length_unit = ifc_file.createIfcSIUnit(
        None, "LENGTHUNIT", "MILLI", "METRE"
    )

    # Area unit: SQUARE METRE (no prefix for area)
    area_unit = ifc_file.createIfcSIUnit(
        None, "AREAUNIT", None, "SQUARE_METRE"
    )

    # Volume unit: CUBIC METRE
    volume_unit = ifc_file.createIfcSIUnit(
        None, "VOLUMEUNIT", None, "CUBIC_METRE"
    )

    # Plane angle: RADIAN
    plane_angle = ifc_file.createIfcSIUnit(
        None, "PLANEANGLEUNIT", None, "RADIAN"
    )

    # Mass unit: KILOGRAM
    mass_unit = ifc_file.createIfcSIUnit(
        None, "MASSUNIT", "KILO", "GRAM"
    )

    # Time unit: SECOND
    time_unit = ifc_file.createIfcSIUnit(
        None, "TIMEUNIT", None, "SECOND"
    )

    unit_assignment = ifc_file.createIfcUnitAssignment(
        [length_unit, area_unit, volume_unit, plane_angle, mass_unit, time_unit]
    )

    return unit_assignment


def create_geometric_context(ifc_file):
    """
    Create the geometric representation context for 3D body models.

    Returns:
        tuple: (context_3d, body_subcontext)
    """
    # World coordinate system
    origin = ifc_file.createIfcCartesianPoint((0.0, 0.0, 0.0))
    z_axis = ifc_file.createIfcDirection((0.0, 0.0, 1.0))
    x_axis = ifc_file.createIfcDirection((1.0, 0.0, 0.0))
    world_cs = ifc_file.createIfcAxis2Placement3D(origin, z_axis, x_axis)

    # True north direction (Y-axis)
    true_north = ifc_file.createIfcDirection((0.0, 1.0, 0.0))

    # 3D context
    context_3d = ifc_file.createIfcGeometricRepresentationContext(
        "Model",  # ContextIdentifier
        "Model",  # ContextType
        3,  # CoordinateSpaceDimension
        1.0e-5,  # Precision
        world_cs,  # WorldCoordinateSystem
        true_north,  # TrueNorth
    )

    # Body sub-context for Brep representations
    body_subcontext = ifc_file.createIfcGeometricRepresentationSubContext(
        "Body",  # ContextIdentifier
        "Model",  # ContextType
        None,  # CoordinateSpaceDimension (inherited)
        None,  # Precision (inherited)
        None,  # WorldCoordinateSystem (inherited)
        None,  # TrueNorth (inherited)
        context_3d,  # ParentContext
        None,  # TargetScale
        "MODEL_VIEW",  # TargetView
        None,  # UserDefinedTargetView
    )

    return context_3d, body_subcontext


def create_spatial_hierarchy(ifc_file, owner_history):
    """
    Create the IFC spatial hierarchy:
        IfcSite → IfcBuilding → IfcBuildingStorey

    Returns:
        tuple: (site, building, storey)
    """
    # Site
    site_placement = _create_local_placement_at_origin(ifc_file)
    site = ifc_file.createIfcSite(
        ifcopenshell.guid.new(),
        owner_history,
        "Construction Site",
        "Default construction site for Osdag connection",
        None,  # ObjectType
        site_placement,
        None,  # Representation
        None,  # LongName
        "ELEMENT",  # CompositionType
        None, None, None, None, None,  # Lat/Long/Elevation/LandTitle/Address
    )

    # Building
    building_placement = _create_local_placement_at_origin(ifc_file, site_placement)
    building = ifc_file.createIfcBuilding(
        ifcopenshell.guid.new(),
        owner_history,
        "Steel Structure",
        "Building containing the steel connection",
        None,
        building_placement,
        None,
        None,
        "ELEMENT",
        None, None, None,
    )

    # Storey
    storey_placement = _create_local_placement_at_origin(ifc_file, building_placement)
    storey = ifc_file.createIfcBuildingStorey(
        ifcopenshell.guid.new(),
        owner_history,
        "Ground Floor",
        "Default storey at elevation 0.0",
        None,
        storey_placement,
        None,
        None,
        "ELEMENT",
        0.0,  # Elevation
    )

    # Aggregate relationships
    ifc_file.createIfcRelAggregates(
        ifcopenshell.guid.new(), owner_history,
        "Site to Building", None, site, [building]
    )
    ifc_file.createIfcRelAggregates(
        ifcopenshell.guid.new(), owner_history,
        "Building to Storey", None, building, [storey]
    )

    return site, building, storey


def _create_local_placement_at_origin(ifc_file, relative_to=None):
    """Helper to create an IfcLocalPlacement at origin."""
    origin = ifc_file.createIfcCartesianPoint((0.0, 0.0, 0.0))
    z_axis = ifc_file.createIfcDirection((0.0, 0.0, 1.0))
    x_axis = ifc_file.createIfcDirection((1.0, 0.0, 0.0))
    axis2 = ifc_file.createIfcAxis2Placement3D(origin, z_axis, x_axis)
    return ifc_file.createIfcLocalPlacement(relative_to, axis2)


def create_ifc_file(project_name="Osdag Connection", description="Structural Steel Connection"):
    """
    Create a complete IFC4 file with project hierarchy ready for populating.

    Args:
        project_name: Name for the IfcProject
        description: Description string

    Returns:
        dict with keys:
            'file': ifcopenshell.file object
            'owner_history': IfcOwnerHistory
            'project': IfcProject
            'site': IfcSite
            'building': IfcBuilding
            'storey': IfcBuildingStorey
            'context_3d': IfcGeometricRepresentationContext
            'body_context': IfcGeometricRepresentationSubContext
    """
    # Create IFC4 file
    ifc_file = ifcopenshell.file(schema="IFC4")

    # Owner history
    owner_history = create_owner_history(ifc_file)

    # Units
    unit_assignment = create_units(ifc_file)

    # Geometric contexts
    context_3d, body_context = create_geometric_context(ifc_file)

    # Project
    project = ifc_file.createIfcProject(
        ifcopenshell.guid.new(),
        owner_history,
        project_name,
        description,
        None, None, None,
        [context_3d],
        unit_assignment,
    )

    # Spatial hierarchy
    site, building, storey = create_spatial_hierarchy(ifc_file, owner_history)

    # Aggregate project to site
    ifc_file.createIfcRelAggregates(
        ifcopenshell.guid.new(), owner_history,
        "Project to Site", None, project, [site]
    )

    return {
        "file": ifc_file,
        "owner_history": owner_history,
        "project": project,
        "site": site,
        "building": building,
        "storey": storey,
        "context_3d": context_3d,
        "body_context": body_context,
    }
