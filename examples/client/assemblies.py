"""Example of using COMcheck API client assembly u-value calculation."""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.defaults import (
    get_default_project_template,
    get_default_building_area_template,
    get_default_ag_wall_template,
    get_default_bg_wall_template,
    get_default_roof_template,
    get_default_floor_template,
)
from comcheck_api.project_operations import (
    project_building_area_operations,
    project_envelope_operations,
)
from comcheck_api.types.core_types import (
    BgWallTypeOptions,
    ConcreteDensityOptions,
    ConcreteThicknessOptions,
    EnergyCodeOptions,
    FloorTypeOptions,
    InsulationPositionOptions,
    OrientationOptions,
    RoofTypeOptions,
    WallTypeOptions,
)

# Initialize client
load_dotenv(override=True)
client = COMcheckClient()
api_key = os.getenv("COM_API_KEY") or "your-api-key-here"
client.set_api_key(api_key)

# Build a project with one of each calculated-u-value assembly. Only agWall,
# bgWall, roof, and floor receive calculated u-values (effectiveUFactor is
# agWall-only).
project = get_default_project_template()
project.control.code = EnergyCodeOptions.CEZ_90_1_2022

project = project_building_area_operations.add_building_area_to_project(
    project, get_default_building_area_template()
)
building_area_key = str(project.lighting.wholeBldgUse[0].key)

# The templates start blank. Set each assembly's type, area and insulation,
# and leave the U-factors for update_uvalues to calculate (it raises a
# ValueError for an assembly with no type).
ag_wall = get_default_ag_wall_template()
ag_wall.description = "Ext wall, steel stud"
ag_wall.wallType = WallTypeOptions.METAL_FRAME_16_AG_WALL
ag_wall.orientation = OrientationOptions.NORTH
ag_wall.grossArea = 2400.0  # sq ft
ag_wall.cavityRValue = 13.0
ag_wall.continuousRValue = 7.5

bg_wall = get_default_bg_wall_template()
bg_wall.description = "Basement wall"
bg_wall.wallType = BgWallTypeOptions.CONCRETE_BG_WALL
bg_wall.concreteDensity = ConcreteDensityOptions.int_95  # lb/ft3, medium weight
bg_wall.concreteThickness = ConcreteThicknessOptions.int_8  # in.
bg_wall.orientation = OrientationOptions.NORTH
bg_wall.grossArea = 1200.0  # sq ft
bg_wall.wallHeight = 10.0  # ft
bg_wall.wallHeightBelowGrade = 8.0  # ft
bg_wall.continuousRValue = 10.0

roof = get_default_roof_template()
roof.description = "Roof"
roof.roofType = RoofTypeOptions.ABOVE_DECK_ROOF
roof.grossArea = 10000.0  # sq ft
roof.continuousRValue = 30.0

floor = get_default_floor_template()
floor.description = "Slab on grade"
floor.floorType = FloorTypeOptions.UNHEATED_SLAB_ON_GRADE
floor.grossArea = 400.0  # slab perimeter in ft (100 ft x 100 ft slab)
floor.continuousRValue = 10.0
floor.depthOfInsulation = 2  # ft of perimeter insulation
floor.insulationPosition = InsulationPositionOptions.VERTICAL

project = project_envelope_operations.add_ag_wall_to_project(
    project, building_area_key, ag_wall
)
project = project_envelope_operations.add_bg_wall_to_project(
    project, building_area_key, bg_wall
)
project = project_envelope_operations.add_roof_to_project(
    project, building_area_key, roof
)
project = project_envelope_operations.add_floor_to_project(
    project, building_area_key, floor
)


def print_uvalues(label: str) -> None:
    print(f"\n{label}")
    for kind, items in [
        ("agWall", project.envelope.agWall),
        ("bgWall", project.envelope.bgWall),
        ("roof", project.envelope.roof),
        ("floor", project.envelope.floor),
    ]:
        for item in items:
            print(
                f"  {kind:7} {item.assemblyType!r:30} "
                f"effectiveUFactor={getattr(item, 'effectiveUFactor', None)} "
                f"propUValue={item.propUValue}"
            )


# Example: Calculate assembly u-values and update the project in place.
# (start_run_simulation calls this automatically; call it directly when you
# want refreshed u-values outside the simulation flow.)
print_uvalues("Before update_uvalues:")
project = client.update_uvalues(project)
print_uvalues("After update_uvalues:")
