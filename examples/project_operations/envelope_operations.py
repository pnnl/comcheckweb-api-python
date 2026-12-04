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
from comcheck_api.types.core_types import Roof, ThermalBridgeTypeOptions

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

# Example 1: Add a roof
new_roof = get_default_roof_template()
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
updated_project = project_envelope_operations.add_ag_wall_to_project(
    project, building_area_key, new_ag_wall
)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

# Example 3: Add a window to a wall
new_window = get_default_window_template()
if not project.envelope or not project.envelope.agWall:
    raise ValueError("Project has no agWall")
ag_wall = project.envelope.agWall[0]
updated_project = project_envelope_operations.add_window_to_project(
    project, building_area_key, new_window, ag_wall
)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")

# Example 4: Add a thermal bridge
updated_project = project_envelope_operations.add_thermal_bridge_to_project(
    project,
    building_area_key,
    ag_wall,
    thermal_bridge_type=ThermalBridgeTypeOptions.THERMAL_BRIDGE_OTHER,
)
project = client.update_project(PROJECT_ID, updated_project)
if not project:
    raise ValueError("Project not found after update")
