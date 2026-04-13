"""
test_placement.py — Tests for IFC placement and coordinate system helpers.
"""

import pytest
import numpy as np
import ifcopenshell

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifc_wrapper.ifc_base import create_ifc_file
from ifc_wrapper.ifc_placement import (
    create_global_placement,
    create_local_placement,
    create_placement_from_osdag,
    create_ifc_axis2placement3d,
    numpy_to_ifc_point,
    numpy_to_ifc_direction,
)


@pytest.fixture
def ifc_data():
    """Create a fresh IFC file context for each test."""
    return create_ifc_file("Test Project", "Placement test")


class TestGlobalPlacement:
    """Tests for global axis convention."""

    def test_global_placement_at_origin(self, ifc_data):
        """Global placement should be at (0,0,0)."""
        f = ifc_data["file"]
        placement = create_global_placement(f)

        assert placement.is_a("IfcLocalPlacement")
        axis2 = placement.RelativePlacement
        origin = axis2.Location.Coordinates

        assert origin == (0.0, 0.0, 0.0)

    def test_global_z_up(self, ifc_data):
        """Global placement should have Z-up axis."""
        f = ifc_data["file"]
        placement = create_global_placement(f)

        axis2 = placement.RelativePlacement
        z_axis = axis2.Axis.DirectionRatios

        assert z_axis == (0.0, 0.0, 1.0), "Global axis must be Z-up"

    def test_global_x_right(self, ifc_data):
        """Global placement should have X-right reference direction."""
        f = ifc_data["file"]
        placement = create_global_placement(f)

        axis2 = placement.RelativePlacement
        x_axis = axis2.RefDirection.DirectionRatios

        assert x_axis == (1.0, 0.0, 0.0), "Global ref direction must be X-right"


class TestLocalPlacement:
    """Tests for local component placement."""

    def test_offset_placement(self, ifc_data):
        """Local placement with an offset should record the correct origin."""
        f = ifc_data["file"]
        origin = (100.0, 200.0, 50.0)

        placement = create_local_placement(f, origin)
        axis2 = placement.RelativePlacement
        coords = axis2.Location.Coordinates

        assert coords == origin

    def test_relative_placement(self, ifc_data):
        """Local placement relative to another should chain correctly."""
        f = ifc_data["file"]

        parent = create_global_placement(f)
        child = create_local_placement(
            f, (50.0, 0.0, 0.0), relative_to=parent
        )

        assert child.PlacementRelTo == parent

    def test_custom_axes(self, ifc_data):
        """Custom Z and X axes should be preserved."""
        f = ifc_data["file"]

        placement = create_local_placement(
            f,
            origin=(0.0, 0.0, 0.0),
            z_axis=(0.0, 1.0, 0.0),  # Y-up
            x_axis=(1.0, 0.0, 0.0),  # X-right
        )

        axis2 = placement.RelativePlacement
        assert axis2.Axis.DirectionRatios == (0.0, 1.0, 0.0)
        assert axis2.RefDirection.DirectionRatios == (1.0, 0.0, 0.0)


class TestOsdagPlacement:
    """Tests for mapping Osdag's origin/uDir/wDir to IFC placement."""

    def test_identity_placement(self, ifc_data):
        """Standard Osdag axes should produce identity-like IFC placement."""
        f = ifc_data["file"]

        osdag_origin = np.array([0.0, 0.0, 0.0])
        osdag_udir = np.array([1.0, 0.0, 0.0])
        osdag_wdir = np.array([0.0, 1.0, 0.0])

        placement = create_placement_from_osdag(
            f, osdag_origin, osdag_udir, osdag_wdir
        )

        axis2 = placement.RelativePlacement
        origin = axis2.Location.Coordinates

        assert origin == (0.0, 0.0, 0.0)

    def test_beam_placement_from_bbcad(self, ifc_data):
        """
        Replicate Osdag BBCoverPlateBoltedCAD beamLeft placement:
            origin = [0.0, 0.0, 0.0]
            uDir   = [1.0, 0.0, 0.0]
            wDir   = [0.0, 1.0, 0.0]
        """
        f = ifc_data["file"]

        placement = create_placement_from_osdag(
            f,
            np.array([0.0, 0.0, 0.0]),
            np.array([1.0, 0.0, 0.0]),
            np.array([0.0, 1.0, 0.0]),
        )

        axis2 = placement.RelativePlacement
        # Z should be cross(uDir, wDir) = cross([1,0,0], [0,1,0]) = [0,0,1]
        z = axis2.Axis.DirectionRatios
        assert abs(z[2] - 1.0) < 1e-6, f"Z-axis should be (0,0,1), got {z}"

    def test_plate_placement_axes(self, ifc_data):
        """
        Replicate Osdag plateAbvFlange placement:
            uDir = [0.0, 0.0, 1.0]
            wDir = [0.0, 1.0, 0.0]
        Cross product: [0,0,1] × [0,1,0] = [-1,0,0]
        """
        f = ifc_data["file"]

        placement = create_placement_from_osdag(
            f,
            np.array([0.0, 100.0, 200.0]),
            np.array([0.0, 0.0, 1.0]),
            np.array([0.0, 1.0, 0.0]),
        )

        axis2 = placement.RelativePlacement
        z = axis2.Axis.DirectionRatios
        # cross([0,0,1], [0,1,0]) = [-1,0,0]
        assert abs(z[0] - (-1.0)) < 1e-6, f"Z-axis should be (-1,0,0), got {z}"

    def test_offset_origin_preserved(self, ifc_data):
        """Component origin offset should be the IFC placement location."""
        f = ifc_data["file"]

        origin = np.array([150.5, -200.3, 75.0])
        placement = create_placement_from_osdag(
            f, origin,
            np.array([1.0, 0.0, 0.0]),
            np.array([0.0, 1.0, 0.0]),
        )

        axis2 = placement.RelativePlacement
        coords = axis2.Location.Coordinates

        assert abs(coords[0] - 150.5) < 1e-6
        assert abs(coords[1] - (-200.3)) < 1e-6
        assert abs(coords[2] - 75.0) < 1e-6


class TestHelperFunctions:
    """Tests for numpy conversion helpers."""

    def test_numpy_to_point(self, ifc_data):
        """numpy array should convert to IfcCartesianPoint."""
        f = ifc_data["file"]
        pt = numpy_to_ifc_point(f, np.array([1.0, 2.0, 3.0]))
        assert pt.Coordinates == (1.0, 2.0, 3.0)

    def test_numpy_to_direction(self, ifc_data):
        """numpy array should convert to normalized IfcDirection."""
        f = ifc_data["file"]
        d = numpy_to_ifc_direction(f, np.array([2.0, 0.0, 0.0]))
        ratios = d.DirectionRatios
        assert abs(ratios[0] - 1.0) < 1e-6
        assert abs(ratios[1]) < 1e-6

    def test_zero_vector_raises(self, ifc_data):
        """Zero vector should raise ValueError."""
        f = ifc_data["file"]
        with pytest.raises(ValueError):
            numpy_to_ifc_direction(f, np.array([0.0, 0.0, 0.0]))
