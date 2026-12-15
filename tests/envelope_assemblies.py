"""Complete example envelope assemblies for tests.

The envelope templates start blank, so tests that send
assemblies to the API (U-values, simulation) build them here. Each assembly is
consistent: its U-factor is what the engine calculates for its type and
R-values, and it claims no exemption or allowance.
"""

from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_bg_wall_template,
    get_default_floor_template,
    get_default_roof_template,
)
from comcheck_api.types.core_types import AgWall, BgWall, Floor, Roof


def example_roof() -> Roof:
    """Above-deck roof, 6,000 ft2, R-37 continuous insulation (U-0.026)."""
    data = get_default_roof_template().model_dump(mode="python")
    data.update(
        roofType="ABOVE_DECK_ROOF",
        grossArea=6000,
        continuousRValue=37,
        propUValue=0.026,
    )
    return Roof.model_validate(data)


def example_ag_wall() -> AgWall:
    """Metal-frame 24 in. wall, 4,800 ft2, R-20 cavity + R-10 continuous (U-0.048)."""
    data = get_default_ag_wall_template().model_dump(mode="python")
    data.update(
        wallType="METAL_FRAME_24_AG_WALL",
        orientation="NORTH",
        grossArea=4800,
        cavityRValue=20,
        continuousRValue=10,
        propUValue=0.048,
        effectiveUFactor=0.048,
    )
    return AgWall.model_validate(data)


def example_bg_wall() -> BgWall:
    """Concrete basement wall, 3,000 ft2, 9 ft high (6 ft below grade), R-20 + R-10."""
    data = get_default_bg_wall_template().model_dump(mode="python")
    data.update(
        wallType="CONCRETE_BG_WALL",
        orientation="NORTH",
        grossArea=3000,
        wallHeight=9,
        wallHeightBelowGrade=6,
        concreteDensity=95,
        concreteThickness=6,
        furringType="WOOD_FURRING",
        cavityRValue=20,
        continuousRValue=10,
        propUValue=0.037,
    )
    return BgWall.model_validate(data)


def example_floor() -> Floor:
    """Heated slab-on-grade, 320 ft perimeter, R-15 vertical insulation 4 ft deep."""
    data = get_default_floor_template().model_dump(mode="python")
    data.update(
        floorType="HEATED_SLAB_ON_GRADE",
        grossArea=320,  # slab perimeter in ft
        continuousRValue=15,
        depthOfInsulation=4,
        insulationPosition="VERTICAL",
        propUValue=0.72,  # F-factor
    )
    return Floor.model_validate(data)
