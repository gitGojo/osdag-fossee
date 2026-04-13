"""
test_geometry.py — Tests for OCC-to-IFC geometry conversion pipeline.

Uses synthetic OCC shapes (boxes, cylinders) to verify the tessellation
and IfcFacetedBrep construction without depending on the full Osdag environment.
"""

import pytest
import ifcopenshell

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCC.Core.gp import gp_Pnt

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import tessellate_shape, shape_to_ifc_brep, shapes_to_single_brep


@pytest.fixture
def ifc_data():
    """Create a fresh IFC file context for each test."""
    return create_ifc_file("Test Project", "Geometry test")


@pytest.fixture
def box_shape():
    """Create a simple 100x200x50 mm box."""
    return BRepPrimAPI_MakeBox(100.0, 200.0, 50.0).Shape()


@pytest.fixture
def cylinder_shape():
    """Create a cylinder with radius 10mm, height 50mm."""
    return BRepPrimAPI_MakeCylinder(10.0, 50.0).Shape()


class TestTessellation:
    """Tests for the tessellate_shape function."""

    def test_box_produces_faces(self, box_shape):
        """A box should tessellate into non-empty face data."""
        faces_data = tessellate_shape(box_shape)
        assert len(faces_data) > 0, "Box should produce at least one tessellated face"

    def test_box_has_triangles(self, box_shape):
        """Each face should contain triangles (3 vertices each)."""
        faces_data = tessellate_shape(box_shape)
        for face_triangles in faces_data:
            for triangle in face_triangles:
                assert len(triangle) == 3, "Each triangle must have exactly 3 vertices"
                for vertex in triangle:
                    assert len(vertex) == 3, "Each vertex must be (x, y, z)"

    def test_cylinder_produces_faces(self, cylinder_shape):
        """A cylinder should produce tessellation data."""
        faces_data = tessellate_shape(cylinder_shape)
        assert len(faces_data) > 0

    def test_no_degenerate_triangles(self, box_shape):
        """Tessellation should not produce degenerate (zero-area) triangles."""
        faces_data = tessellate_shape(box_shape)
        for face_triangles in faces_data:
            for tri in face_triangles:
                p1, p2, p3 = tri
                assert p1 != p2, "Degenerate triangle: p1 == p2"
                assert p2 != p3, "Degenerate triangle: p2 == p3"
                assert p1 != p3, "Degenerate triangle: p1 == p3"

    def test_finer_tessellation(self, box_shape):
        """Finer tessellation should produce >= as many triangles."""
        coarse = tessellate_shape(box_shape, linear_deflection=1.0)
        fine = tessellate_shape(box_shape, linear_deflection=0.01)

        coarse_count = sum(len(f) for f in coarse)
        fine_count = sum(len(f) for f in fine)

        # For a box, counts may be equal since faces are planar
        assert fine_count >= coarse_count


class TestIfcBrepConversion:
    """Tests for the shape_to_ifc_brep function."""

    def test_box_to_brep(self, ifc_data, box_shape):
        """Converting a box should produce a valid IfcProductDefinitionShape."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        product_shape = shape_to_ifc_brep(f, box_shape, body_ctx)

        assert product_shape is not None
        assert product_shape.is_a("IfcProductDefinitionShape")

        # Check representations
        reps = product_shape.Representations
        assert len(reps) == 1
        assert reps[0].RepresentationIdentifier == "Body"
        assert reps[0].RepresentationType == "Brep"

    def test_brep_has_faceted_brep(self, ifc_data, box_shape):
        """The shape representation should contain an IfcFacetedBrep."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        product_shape = shape_to_ifc_brep(f, box_shape, body_ctx)
        rep = product_shape.Representations[0]
        items = rep.Items

        assert len(items) == 1
        assert items[0].is_a("IfcFacetedBrep")

    def test_faceted_brep_has_faces(self, ifc_data, box_shape):
        """The IfcFacetedBrep should have a ClosedShell with faces."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        product_shape = shape_to_ifc_brep(f, box_shape, body_ctx)
        brep = product_shape.Representations[0].Items[0]
        shell = brep.Outer

        assert shell.is_a("IfcClosedShell")
        assert len(shell.CfsFaces) > 0, "ClosedShell must have faces"

    def test_cylinder_to_brep(self, ifc_data, cylinder_shape):
        """Cylinder should also convert successfully."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        product_shape = shape_to_ifc_brep(f, cylinder_shape, body_ctx)
        assert product_shape is not None

    def test_ifc_file_is_valid(self, ifc_data, box_shape):
        """The generated IFC file should be serializable to string."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]
        oh = ifc_data["owner_history"]
        storey = ifc_data["storey"]

        product_shape = shape_to_ifc_brep(f, box_shape, body_ctx)

        # Create a test element
        placement = f.createIfcLocalPlacement(
            storey.ObjectPlacement,
            f.createIfcAxis2Placement3D(
                f.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                f.createIfcDirection((0.0, 0.0, 1.0)),
                f.createIfcDirection((1.0, 0.0, 0.0)),
            )
        )

        test_beam = f.createIfcBeam(
            ifcopenshell.guid.new(), oh,
            "Test Beam", None, None,
            placement, product_shape, None, "BEAM"
        )

        # Should not raise
        ifc_string = f.to_string()
        assert len(ifc_string) > 0
        assert "IFC4" in ifc_string


class TestMultiShapeConversion:
    """Tests for shapes_to_single_brep function."""

    def test_multiple_boxes(self, ifc_data):
        """Multiple boxes should combine into a single brep."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        shapes = [
            BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape(),
            BRepPrimAPI_MakeBox(gp_Pnt(20, 0, 0), gp_Pnt(30, 10, 10)).Shape(),
        ]

        product_shape = shapes_to_single_brep(f, shapes, body_ctx)
        assert product_shape is not None
        assert product_shape.is_a("IfcProductDefinitionShape")

    def test_empty_shapes_raises(self, ifc_data):
        """Empty shape list should raise ValueError."""
        f = ifc_data["file"]
        body_ctx = ifc_data["body_context"]

        with pytest.raises(ValueError):
            shapes_to_single_brep(f, [], body_ctx)
