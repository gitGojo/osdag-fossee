"""
ifc_placement.py — Coordinate System and Placement Helpers

Handles the creation of IfcLocalPlacement entities for each component,
mapping from Osdag's numpy-based origin/direction arrays to IFC axis systems.

Convention:
    Global: Origin (0,0,0), Z-up, X-right (matching Osdag's OCC coordinate system)
    Local:  Each component placed relative to the assembly origin using the
            origin/uDir/wDir arrays from the Osdag CAD classes.
"""

import numpy as np
import ifcopenshell
import ifcopenshell.guid


def numpy_to_ifc_point(ifc_file, np_array):
    """
    Convert a numpy array [x, y, z] to an IfcCartesianPoint.

    Args:
        ifc_file: ifcopenshell.file
        np_array: numpy array of shape (3,)

    Returns:
        IfcCartesianPoint
    """
    coords = [float(np_array[0]), float(np_array[1]), float(np_array[2])]
    return ifc_file.createIfcCartesianPoint(coords)


def numpy_to_ifc_direction(ifc_file, np_array):
    """
    Convert a numpy array [x, y, z] to an IfcDirection.

    The array is normalized before conversion.

    Args:
        ifc_file: ifcopenshell.file
        np_array: numpy array of shape (3,)

    Returns:
        IfcDirection
    """
    norm = np.linalg.norm(np_array)
    if norm < 1e-10:
        raise ValueError(f"Cannot normalize near-zero vector: {np_array}")
    normalized = np_array / norm
    coords = [float(normalized[0]), float(normalized[1]), float(normalized[2])]
    return ifc_file.createIfcDirection(coords)


def create_ifc_axis2placement3d(ifc_file, origin=None, z_axis=None, x_axis=None):
    """
    Create an IfcAxis2Placement3D from optional origin and axis vectors.

    Args:
        ifc_file: ifcopenshell.file
        origin: (x,y,z) tuple or numpy array, defaults to (0,0,0)
        z_axis: (x,y,z) tuple or numpy array for the Z/vertical axis, defaults to (0,0,1)
        x_axis: (x,y,z) tuple or numpy array for the X/reference axis, defaults to (1,0,0)

    Returns:
        IfcAxis2Placement3D
    """
    if origin is None:
        origin = [0.0, 0.0, 0.0]
    if z_axis is None:
        z_axis = [0.0, 0.0, 1.0]
    if x_axis is None:
        x_axis = [1.0, 0.0, 0.0]

    # Convert whatever iterable it is into a list of floats
    origin = [float(x) for x in origin]
    z_axis = [float(x) for x in z_axis]
    x_axis = [float(x) for x in x_axis]

    ifc_origin = ifc_file.createIfcCartesianPoint(origin)
    ifc_z = ifc_file.createIfcDirection(z_axis)
    ifc_x = ifc_file.createIfcDirection(x_axis)

    return ifc_file.createIfcAxis2Placement3D(ifc_origin, ifc_z, ifc_x)


def create_global_placement(ifc_file, relative_to=None):
    """
    Create a global placement at origin with Z-up convention.

    This is the assembly-level placement. All components are placed
    relative to this.

    Args:
        ifc_file: ifcopenshell.file
        relative_to: Optional parent IfcLocalPlacement

    Returns:
        IfcLocalPlacement at (0,0,0) with Z-up
    """
    axis2 = create_ifc_axis2placement3d(ifc_file)
    return ifc_file.createIfcLocalPlacement(relative_to, axis2)


def create_local_placement(ifc_file, origin, z_axis=None, x_axis=None, relative_to=None):
    """
    Create an IfcLocalPlacement from Osdag component placement parameters.

    Osdag CAD classes use:
        - origin:  numpy array [x, y, z] — the component's local origin
        - uDir:    numpy array [x, y, z] — a reference direction (used for orientation)
        - wDir:    numpy array [x, y, z] — another reference direction

    The mapping to IFC is:
        - IFC Z-axis (Axis): typically (0,0,1) unless the component is rotated
        - IFC X-axis (RefDirection): derived from Osdag's orientation vectors

    Args:
        ifc_file: ifcopenshell.file
        origin: numpy array or tuple (x, y, z) — component origin in mm
        z_axis: numpy array or tuple for the local Z-axis, default (0,0,1)
        x_axis: numpy array or tuple for the local X-axis, default (1,0,0)
        relative_to: parent IfcLocalPlacement (usually the global/storey placement)

    Returns:
        IfcLocalPlacement
    """
    if z_axis is None:
        z_axis = [0.0, 0.0, 1.0]
    if x_axis is None:
        x_axis = [1.0, 0.0, 0.0]

    axis2 = create_ifc_axis2placement3d(ifc_file, origin, z_axis, x_axis)
    return ifc_file.createIfcLocalPlacement(relative_to, axis2)


def create_placement_from_osdag(ifc_file, osdag_origin, osdag_udir, osdag_wdir,
                                 relative_to=None):
    """
    Create an IfcLocalPlacement directly from Osdag's placement convention.

    Osdag components are placed using:
        - origin: numpy.array([x, y, z])  — insertion point
        - uDir:   numpy.array([x, y, z])  — first reference direction
        - wDir:   numpy.array([x, y, z])  — second reference direction (often along member axis)

    We map:
        - IFC origin = osdag_origin
        - IFC Z-axis = cross(uDir, wDir) normalized (the normal axis)
        - IFC X-axis = uDir normalized

    Args:
        ifc_file: ifcopenshell.file
        osdag_origin: numpy array [x,y,z]
        osdag_udir: numpy array [x,y,z] — component's U direction
        osdag_wdir: numpy array [x,y,z] — component's W direction
        relative_to: parent placement

    Returns:
        IfcLocalPlacement
    """
    origin = [float(x) for x in osdag_origin]

    # Compute Z-axis as cross product of uDir × wDir
    u = np.array(osdag_udir, dtype=float)
    w = np.array(osdag_wdir, dtype=float)
    z = np.cross(u, w)

    z_norm = np.linalg.norm(z)
    if z_norm < 1e-10:
        # uDir and wDir are parallel — fall back to default Z-up
        z = np.array([0.0, 0.0, 1.0])
    else:
        z = z / z_norm

    # Normalize u for x-axis
    u_norm = np.linalg.norm(u)
    if u_norm > 1e-10:
        u = u / u_norm
    else:
        u = np.array([1.0, 0.0, 0.0])

    z_axis = [float(x) for x in z]
    x_axis = [float(x) for x in u]

    axis2 = create_ifc_axis2placement3d(ifc_file, origin, z_axis, x_axis)
    return ifc_file.createIfcLocalPlacement(relative_to, axis2)
