"""Example: interior lighting operations.

Interior lighting is managed at the InteriorSpace granularity.  In the
COMcheck API schema, an interior lighting space is represented by the
``ActivityUse`` model, aliased as InteriorSpace.  Each InteriorSpace belongs
to a WholeBldgUse (building area) and carries exactly one InteriorLightingSpace
whose fixture[] holds the fixtures.

Fixtures themselves can be batch added/updated/removed via
update_fixtures_in_interior_space, matched by fixtureType (the
schema-documented uniqueness key for fixtures within a lighting space).
"""

import logging
import os
from dotenv import load_dotenv

from comcheck_api import (
    COMcheckClient,
    project_building_area_operations as ba_ops,
    project_interior_lighting_operations as il_ops,
)

from comcheck_api.defaults import (
    get_default_interior_space_template,
    get_default_building_area_template,
    get_default_fixture_template,
)
from comcheck_api.types.core_types import ActivityTypeOptions
from comcheck_api.utilities.common import export_to_json

# The project in your COMcheck account to work with. Replace this with one of
# your project ids (client.list_projects() lists them; use the "_id" field).
# This example saves its changes to that project.
PROJECT_ID = "your-project-id"

load_dotenv(override=True)
client = COMcheckClient()
client.set_api_key(os.getenv("COM_API_KEY") or "your-api-key-here")

# Fetch an existing project so changes can be saved back to the account.
# (update_project persists to the server; it requires a project that already
# exists there, so we start from a fetched project rather than a local
# template.)
project = client.get_project(PROJECT_ID)
if not project:
    raise ValueError("Project not found")
export_to_json(project, "interior_lighting_operations_before.json")


# ── Step 1: A building area must exist before adding interior spaces ──────────
area = get_default_building_area_template()
area.areaDescription = "Main Office 1"
project = ba_ops.add_building_area_to_project(project, area)
area_key = area.key
export_to_json(project, "interior_lighting_operations_after_add_building_area.json")
# Persist the new building area to the account.

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print(f"Building area added: {area.areaDescription!r} (key={area_key})")

# ── Step 2: Add an InteriorSpace with a fixture already populated ────────────
# 2x4 LED troffers, about one per 70 sq ft: 28 x 32 W = 896 W over 2,000 sq ft
# (0.45 W/sq ft, under an open office's allowance).
fixture = get_default_fixture_template()
fixture.description = "2x4 LED troffer"
# fixtureType is the fixture's identifier within the space and must be unique
# there (the template's "Fixture" would clash with the next one).
fixture.fixtureType = "Recessed LED"
fixture.fixtureWattage = 32.0  # W per fixture
fixture.quantity = 28

interior_space = get_default_interior_space_template()
interior_space.areaDescription = "Open Office"
# The template's activityType is only the website's first choice — set it.
# The space types offered depend on the project's energy code.
interior_space.activityType = ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN
interior_space.floorArea = 2000.0  # sq ft
# ceilingHeight (ft) is only used by some codes; the template leaves it at 0.
interior_space.interiorLightingSpace = interior_space.interiorLightingSpace.model_copy(
    deep=True, update={"fixture": [fixture]}
)

project = il_ops.add_interior_space_to_project(project, area_key, interior_space)
export_to_json(project, "interior_lighting_operations_after_add.json")

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print(f"InteriorSpace added: {interior_space.areaDescription!r}")

# ── Step 3: List all interior spaces in the building area ────────────────────
keys = il_ops.get_interior_space_keys_from_project(project, area_key)
print(f"Interior spaces in {area.areaDescription!r}: {keys}")

# ── Step 4: Update the InteriorSpace (change floor area) ────────────────────
project = il_ops.update_interior_space_in_project(
    project,
    area_key,
    "Open Office",
    {"floorArea": 2500.0},
)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("InteriorSpace updated: floorArea → 2500.0")

# Compare the space's allowed wattage (from its type, area and the project's
# energy code) with the installed fixtures.
allowed = client.calculate_interior_space_allowed_wattage(project, "Open Office")
print(f"Open Office allowed wattage: {allowed}; proposed: 28 x 32 W = 896 W")

# ── Step 5: Add a second fixture via the batch fixture operation ─────────────
# update_fixtures_in_interior_space matches fixtures by fixtureType — upserts
# either add a new fixture or replace an existing one with the same
# fixtureType, and remove_fixture_types deletes by fixtureType.  It handles
# the read-modify-write of interiorLightingSpace.fixture[] internally, so
# there's no need to fetch and merge the existing fixture list by hand.
new_fixture = get_default_fixture_template()
new_fixture.description = "Linear LED pendant"
new_fixture.fixtureType = "Pendant LED"
new_fixture.fixtureWattage = 40.0
new_fixture.quantity = 6

project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    upserts=[new_fixture],
)
project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("Second fixture added to Open Office")

# ── Step 6: Update the first fixture and remove the second, in one batch ─────
updated_fixture = get_default_fixture_template()
updated_fixture.description = "2x4 LED troffer"
updated_fixture.fixtureType = "Recessed LED"  # matches the fixture added in Step 2
# 34 troffers for the 2,500 sq ft from Step 4: 34 x 30 W = 1,020 W.
updated_fixture.fixtureWattage = 30.0
updated_fixture.quantity = 34

project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    upserts=[updated_fixture],
    remove_fixture_types=["Pendant LED"],
)
project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("Recessed LED updated to 34 x 30.0 W, Pendant LED removed")

# ── Step 7: Remove the InteriorSpace ─────────────────────────────────────────
project = il_ops.remove_interior_space_from_project(project, area_key, "Open Office")
project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("InteriorSpace removed: 'Open Office'")

keys = il_ops.get_interior_space_keys_from_project(project, area_key)
print(f"Remaining interior spaces: {keys}")
