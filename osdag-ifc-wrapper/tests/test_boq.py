"""
test_boq.py — Tests for Bill of Quantities computation and IFC attachment.

Uses known-geometry shapes (unit cube, etc.) to verify volume, area,
weight, and IfcElementQuantity attachment.
"""

import pytest
import math
import ifcopenshell

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_geometry import shape_to_ifc_brep
from ifc_wrapper.ifc_quantities import (
    compute_volume,
    compute_surface_area,
    compute_weight_kg,
    compute_length,
    compute_bounding_box,
    compute_all_quantities,
    attach_quantities,
    attach_bolt_count,
    STEEL_DENSITY,
)


@pytest.fixture
def ifc_data():
    """Create a fresh IFC file context for each test."""
    return create_ifc_file("Test Project", "BoQ test")


@pytest.fixture
def unit_cube():
    """Create a 100x100x100 mm cube (volume = 1e6 mm³)."""
    return BRepPrimAPI_MakeBox(100.0, 100.0, 100.0).Shape()


@pytest.fixture
def rectangular_plate():
    """Create a 200x100x10 mm plate."""
    return BRepPrimAPI_MakeBox(200.0, 100.0, 10.0).Shape()


class TestVolumeComputation:
    """Tests for volume calculation from TopoDS_Shape."""

    def test_unit_cube_volume(self, unit_cube):
        """100mm cube should have volume = 1,000,000 mm³."""
        vol = compute_volume(unit_cube)
        assert abs(vol - 1e6) < 1.0, f"Expected 1e6, got {vol}"

    def test_plate_volume(self, rectangular_plate):
        """200x100x10 plate should have volume = 200,000 mm³."""
        vol = compute_volume(rectangular_plate)
        assert abs(vol - 200000.0) < 1.0, f"Expected 200000, got {vol}"


class TestSurfaceAreaComputation:
    """Tests for surface area calculation."""

    def test_unit_cube_area(self, unit_cube):
        """100mm cube: 6 faces × 100×100 = 60,000 mm²."""
        area = compute_surface_area(unit_cube)
        assert abs(area - 60000.0) < 10.0, f"Expected 60000, got {area}"

    def test_plate_area(self, rectangular_plate):
        """200x100x10 plate: 2×(200×100 + 200×10 + 100×10) = 46,000 mm²."""
        area = compute_surface_area(rectangular_plate)
        expected = 2 * (200 * 100 + 200 * 10 + 100 * 10)
        assert abs(area - expected) < 10.0, f"Expected {expected}, got {area}"


class TestWeightComputation:
    """Tests for weight calculation using steel density."""

    def test_unit_cube_weight(self, unit_cube):
        """
        Weight = Volume × Density × 1e-9
        = 1e6 mm³ × 7850 kg/m³ × 1e-9 m³/mm³
        = 7.85 kg
        """
        weight = compute_weight_kg(unit_cube)
        expected = 1e6 * STEEL_DENSITY * 1e-9  # 7.85 kg
        assert abs(weight - expected) < 0.01, f"Expected {expected}, got {weight}"

    def test_plate_weight(self, rectangular_plate):
        """200x100x10 plate weight = 0.2×0.1×0.01 m³ × 7850 = 1.57 kg."""
        weight = compute_weight_kg(rectangular_plate)
        expected = 200000.0 * STEEL_DENSITY * 1e-9  # 1.57 kg
        assert abs(weight - expected) < 0.01, f"Expected {expected}, got {weight}"


class TestBoundingBox:
    """Tests for bounding box computation."""

    def test_cube_bbox(self, unit_cube):
        """Bounding box of 100mm cube at origin."""
        bb = compute_bounding_box(unit_cube)
        assert abs(bb["dx"] - 100.0) < 0.1
        assert abs(bb["dy"] - 100.0) < 0.1
        assert abs(bb["dz"] - 100.0) < 0.1

    def test_plate_length(self, rectangular_plate):
        """Longest dimension of 200x100x10 should be ~200mm."""
        length = compute_length(rectangular_plate)
        assert abs(length - 200.0) < 1.0


class TestAllQuantities:
    """Tests for the aggregate quantity computation."""

    def test_all_quantities_keys(self, unit_cube):
        """compute_all_quantities should return all required keys."""
        q = compute_all_quantities(unit_cube)
        assert "volume_mm3" in q
        assert "area_mm2" in q
        assert "weight_kg" in q
        assert "length_mm" in q
        assert "bounding_box" in q


class TestIfcQuantityAttachment:
    """Tests for attaching quantities to IFC elements."""

    def test_attach_quantities_to_beam(self, ifc_data, unit_cube):
        """Quantities should be attached as IfcElementQuantity."""
        f = ifc_data["file"]
        oh = ifc_data["owner_history"]
        storey = ifc_data["storey"]
        body_ctx = ifc_data["body_context"]

        # Create a simple beam element
        product_shape = shape_to_ifc_brep(f, unit_cube, body_ctx)
        placement = f.createIfcLocalPlacement(
            storey.ObjectPlacement,
            f.createIfcAxis2Placement3D(
                f.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                f.createIfcDirection((0.0, 0.0, 1.0)),
                f.createIfcDirection((1.0, 0.0, 0.0)),
            )
        )

        beam = f.createIfcBeam(
            ifcopenshell.guid.new(), oh,
            "Test Beam", None, None,
            placement, product_shape, None, "BEAM"
        )

        # Attach quantities
        qset = attach_quantities(f, beam, unit_cube, oh)

        assert qset is not None
        assert qset.is_a("IfcElementQuantity")

        # Verify quantity values exist
        quantities = qset.Quantities
        names = [q.Name for q in quantities]
        assert "GrossLength" in names
        assert "GrossSurfaceArea" in names
        assert "GrossVolume" in names
        assert "GrossWeight" in names

    def test_attach_bolt_count(self, ifc_data):
        """Bolt count should be attached as IfcQuantityCount."""
        f = ifc_data["file"]
        oh = ifc_data["owner_history"]
        storey = ifc_data["storey"]

        placement = f.createIfcLocalPlacement(
            storey.ObjectPlacement,
            f.createIfcAxis2Placement3D(
                f.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                f.createIfcDirection((0.0, 0.0, 1.0)),
                f.createIfcDirection((1.0, 0.0, 0.0)),
            )
        )

        fastener = f.createIfcFastener(
            ifcopenshell.guid.new(), oh,
            "Test Bolt Group", None, None,
            placement, None, None, "NOTDEFINED"
        )

        qset = attach_bolt_count(f, fastener, 12, oh)

        assert qset is not None
        q = qset.Quantities[0]
        assert q.Name == "BoltCount"
        assert q.CountValue == 12.0

    def test_ifc_file_with_quantities_serializes(self, ifc_data, unit_cube):
        """IFC file with quantities should serialize correctly."""
        f = ifc_data["file"]
        oh = ifc_data["owner_history"]
        storey = ifc_data["storey"]
        body_ctx = ifc_data["body_context"]

        product_shape = shape_to_ifc_brep(f, unit_cube, body_ctx)
        placement = f.createIfcLocalPlacement(
            storey.ObjectPlacement,
            f.createIfcAxis2Placement3D(
                f.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                f.createIfcDirection((0.0, 0.0, 1.0)),
                f.createIfcDirection((1.0, 0.0, 0.0)),
            )
        )

        beam = f.createIfcBeam(
            ifcopenshell.guid.new(), oh,
            "Test Beam", None, None,
            placement, product_shape, None, "BEAM"
        )

        attach_quantities(f, beam, unit_cube, oh)

        # Should serialize without error
        ifc_string = f.to_string()
        assert "IFCELEMENTQUANTITY" in ifc_string
        assert "GrossVolume" in ifc_string
