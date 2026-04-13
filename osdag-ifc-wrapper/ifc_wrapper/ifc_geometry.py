"""
ifc_geometry.py — PythonOCC TopoDS_Shape to IFC4 IfcFacetedBrep Converter

Pipeline:
    TopoDS_Shape → BRepMesh_IncrementalMesh (tessellation)
    → TopExp_Explorer(FACE) → BRep_Tool.Triangulation
    → IfcCartesianPoint → IfcPolyLoop → IfcFaceOuterBound → IfcFace
    → IfcClosedShell → IfcFacetedBrep
    → IfcShapeRepresentation → IfcProductDefinitionShape
"""

from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopoDS import topods
from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopLoc import TopLoc_Location
from OCC.Core.gp import gp_Pnt

import ifcopenshell
import ifcopenshell.guid


def tessellate_shape(shape, linear_deflection=0.1, angular_deflection=0.5):
    """
    Tessellate a TopoDS_Shape into triangulated faces.

    Args:
        shape: OCC TopoDS_Shape object
        linear_deflection: Maximum distance between the original curve/surface
                          and the approximation. Smaller = more accurate but
                          larger files. 0.1mm is good for structural steel.
        angular_deflection: Maximum angle deviation in radians.

    Returns:
        list of faces, where each face is a list of triangles,
        and each triangle is a list of 3 (x, y, z) tuples.
    """
    # Perform tessellation
    mesh = BRepMesh_IncrementalMesh(shape, linear_deflection, False, angular_deflection)
    mesh.Perform()

    if not mesh.IsDone():
        raise RuntimeError("BRepMesh_IncrementalMesh failed to tessellate shape")

    faces_data = []

    # Iterate over all faces
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = topods.Face(explorer.Current())
        loc = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation(face, loc)

        if triangulation is None:
            explorer.Next()
            continue

        # Get transformation from location
        trsf = loc.Transformation()

        # Extract nodes
        nodes = []
        for i in range(1, triangulation.NbNodes() + 1):
            node = triangulation.Node(i)
            # Apply location transformation
            node.Transform(trsf)
            nodes.append((round(node.X(), 6), round(node.Y(), 6), round(node.Z(), 6)))

        # Extract triangles
        triangles = []
        for i in range(1, triangulation.NbTriangles() + 1):
            tri = triangulation.Triangle(i)
            n1, n2, n3 = tri.Get()
            # OCC uses 1-based indexing; our list is 0-based
            p1 = nodes[n1 - 1]
            p2 = nodes[n2 - 1]
            p3 = nodes[n3 - 1]

            # Skip degenerate triangles
            if p1 == p2 or p2 == p3 or p1 == p3:
                continue

            triangles.append([p1, p2, p3])

        if triangles:
            faces_data.append(triangles)

        explorer.Next()

    return faces_data


def shape_to_ifc_brep(ifc_file, shape, body_context, linear_deflection=0.1):
    """
    Convert a TopoDS_Shape to an IfcProductDefinitionShape via IfcFacetedBrep.

    This is the core conversion function that bridges PythonOCC and IFC.

    Args:
        ifc_file: ifcopenshell.file object
        shape: OCC TopoDS_Shape to convert
        body_context: IfcGeometricRepresentationSubContext for 'Body'
        linear_deflection: Tessellation quality parameter

    Returns:
        IfcProductDefinitionShape entity ready to assign to an IfcProduct
    """
    # Step 1: Tessellate
    faces_data = tessellate_shape(shape, linear_deflection)

    if not faces_data:
        raise ValueError("Shape produced no tessellation data — check if shape is valid")

    # Step 2: Build IFC face geometry
    ifc_faces = []

    # Cache for IfcCartesianPoint to reduce duplication
    point_cache = {}

    for face_triangles in faces_data:
        for triangle in face_triangles:
            # Create or reuse cartesian points
            ifc_points = []
            for pt in triangle:
                pt_key = pt  # tuple is hashable
                if pt_key not in point_cache:
                    point_cache[pt_key] = ifc_file.createIfcCartesianPoint(list(pt))
                ifc_points.append(point_cache[pt_key])

            # IfcPolyLoop defines the boundary of a triangular face
            poly_loop = ifc_file.createIfcPolyLoop(ifc_points)

            # IfcFaceOuterBound wraps the loop (Orientation=True means same sense)
            face_bound = ifc_file.createIfcFaceOuterBound(poly_loop, True)

            # IfcFace collects the bounds
            ifc_face = ifc_file.createIfcFace([face_bound])
            ifc_faces.append(ifc_face)

    if not ifc_faces:
        raise ValueError("No IFC faces generated from tessellation")

    # Step 3: IfcClosedShell → IfcFacetedBrep
    closed_shell = ifc_file.createIfcClosedShell(ifc_faces)
    faceted_brep = ifc_file.createIfcFacetedBrep(closed_shell)

    # Step 4: Wrap in representation
    shape_rep = ifc_file.createIfcShapeRepresentation(
        body_context,
        "Body",  # RepresentationIdentifier
        "Brep",  # RepresentationType
        [faceted_brep],
    )

    product_shape = ifc_file.createIfcProductDefinitionShape(
        None, None, [shape_rep]
    )

    return product_shape


def shapes_to_single_brep(ifc_file, shapes, body_context, linear_deflection=0.1):
    """
    Convert multiple TopoDS_Shapes into a single IfcProductDefinitionShape.

    Useful for compound components like bolt arrays that logically
    form a single IFC element.

    Args:
        ifc_file: ifcopenshell.file object
        shapes: list of OCC TopoDS_Shape objects
        body_context: IfcGeometricRepresentationSubContext
        linear_deflection: Tessellation quality

    Returns:
        IfcProductDefinitionShape
    """
    all_breps = []
    point_cache = {}

    for shape in shapes:
        faces_data = tessellate_shape(shape, linear_deflection)

        for face_triangles in faces_data:
            for triangle in face_triangles:
                ifc_points = []
                for pt in triangle:
                    pt_key = pt
                    if pt_key not in point_cache:
                        point_cache[pt_key] = ifc_file.createIfcCartesianPoint(list(pt))
                    ifc_points.append(point_cache[pt_key])

                poly_loop = ifc_file.createIfcPolyLoop(ifc_points)
                face_bound = ifc_file.createIfcFaceOuterBound(poly_loop, True)
                ifc_face = ifc_file.createIfcFace([face_bound])
                all_breps.append(ifc_face)

    if not all_breps:
        raise ValueError("No faces generated from any shapes")

    closed_shell = ifc_file.createIfcClosedShell(all_breps)
    faceted_brep = ifc_file.createIfcFacetedBrep(closed_shell)

    shape_rep = ifc_file.createIfcShapeRepresentation(
        body_context, "Body", "Brep", [faceted_brep]
    )

    return ifc_file.createIfcProductDefinitionShape(None, None, [shape_rep])
