"""Examples of using envelope operations with the COMcheck API."""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.project_operations import project_envelope_operations
from comcheck_api.defaults import (
    get_default_roof_template,
    get_default_ag_wall_template,
    get_default_window_template,
)
from comcheck_api.types.core_types import (
    FenestrationFrameTypeOptions,
    GlazingTypeOptions,
    OrientationOptions,
    RoofTypeOptions,
    ThermalBridgeCategoryOptions,
    ThermalBridgeComplianceTypeOptions,
    ThermalBridgeTypeOptions,
    WallTypeOptions,
)

# The project in your COMcheck account to work with. Replace this with one of
# your project ids (client.list_projects() lists them; use the "_id" field).
# This example saves its changes to that project.
PROJECT_ID = "your-project-id"

# Initialize client
load_dotenv(override=True)
api_key = os.getenv("COM_API_KEY")
if not api_key:
    raise ValueError("COM_API_KEY environment variable is not set")

client = COMcheckClient()
client.set_api_key(api_key)

# Get a project to work with
project = client.get_project(PROJECT_ID)
if not project:
    raise ValueError("Project not found")

if not project.lighting or not project.lighting.wholeBldgUse:
    raise ValueError("Project has no wholeBldgUse")
building_area_key = str(project.lighting.wholeBldgUse[0].key)

# The assemblies below are a one-story office: a 10,000 sq ft roof and a north
# wall 120 ft long and 20 ft high with 20% glazing. The templates start blank:
# set the type, area, insulation and (for windows and doors) the rated
# performance values for the actual building.

# Example 1: Add a roof
new_roof = get_default_roof_template()
new_roof.description = "Roof over office"
new_roof.roofType = RoofTypeOptions.ABOVE_DECK_ROOF  # insulation entirely above deck
new_roof.grossArea = 10000.0  # sq ft
new_roof.cavityRValue = 0.0
new_roof.continuousRValue = 30.0  # R-30 continuous insulation board
updated_project = project_envelope_operations.add_roof_to_project(
    project, building_area_key, new_roof
)
# update_project is synchronous and returns the refreshed project. Reassign
# `project` so the next example builds on the saved state instead of the stale
# copy fetched above (otherwise each update would overwrite the previous one).
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

# Example 2: Add an above-grade wall
new_ag_wall = get_default_ag_wall_template()
new_ag_wall.description = "North wall"
new_ag_wall.wallType = WallTypeOptions.METAL_FRAME_16_AG_WALL  # steel studs 16 in. o.c.
new_ag_wall.orientation = OrientationOptions.NORTH
new_ag_wall.grossArea = 2400.0  # sq ft, 120 ft x 20 ft, including the windows
new_ag_wall.cavityRValue = 13.0  # R-13 batts between the studs
new_ag_wall.continuousRValue = 7.5  # R-7.5 continuous insulation
updated_project = project_envelope_operations.add_ag_wall_to_project(
    project, building_area_key, new_ag_wall
)
# The wall's U-factor is calculated from its type and R-values; refresh it
# instead of entering one.
updated_project = client.update_uvalues(updated_project)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

# Example 3: Add a window to a wall
# Window U-factor, SHGC and VT are the product's NFRC-rated values.
new_window = get_default_window_template()
new_window.description = "North storefront glazing"
new_window.frameType = FenestrationFrameTypeOptions.METAL_W_THERMAL_BREAK
new_window.glazingType = GlazingTypeOptions.DOUBLE_PANE_LOWE
new_window.orientation = OrientationOptions.NORTH
new_window.grossArea = 480.0  # sq ft, 20% of the wall
new_window.propUValue = 0.36  # Btu/(h·ft2·°F)
new_window.propShgc = 0.36
new_window.propVt = 0.5
new_window.propProjectionFactor = 0.0  # no overhang
if not project.envelope or not project.envelope.agWall:
    raise ValueError("Project has no agWall")
ag_wall = project.envelope.agWall[-1]  # the wall added in Example 2
updated_project = project_envelope_operations.add_window_to_project(
    project, building_area_key, new_window, ag_wall
)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

# Example 4: Add a thermal bridge
# The floor slab edge where it meets the wall, along the wall's 120 ft length.
updated_project = project_envelope_operations.add_thermal_bridge_to_project(
    project,
    building_area_key,
    project.envelope.agWall[-1],
    thermal_bridge_type=ThermalBridgeTypeOptions.THERMAL_BRIDGE_FLOOR_TO_WALL_INTERSECTION,
    thermal_bridge_category=ThermalBridgeCategoryOptions.THERMAL_BRIDGE_LINEAR,
    thermal_bridge_compliance_type=ThermalBridgeComplianceTypeOptions.THERMAL_BRIDGE_PRESCRIPTIVE,
    psi_factor=0.177,  # Btu/(h·ft·°F)
    thermal_bridge_length=120.0,  # ft
)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

wall = project.envelope.agWall[-1]
print(
    f"{wall.description}: U-{wall.propUValue}, "
    f"{len(wall.window)} window(s), {len(wall.thermalBridge)} thermal bridge(s)"
)
