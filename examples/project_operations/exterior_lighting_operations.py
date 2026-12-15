"""Example: exterior lighting operations.

Exterior lighting is managed at the ExteriorArea granularity.  In the COMcheck
API schema, an exterior lighting area is represented by the ``ExteriorUse``
model, aliased as ExteriorArea.  Each ExteriorArea lives directly under
lighting.exteriorUse[] (no parent building area needed) and carries exactly
one ExteriorLightingSpace whose fixture[] holds the fixtures.

Fixtures themselves can be batch added/updated/removed via
update_fixtures_in_exterior_area, matched by fixtureType (the
schema-documented uniqueness key for fixtures within a lighting space).

Zone type
---------
Before exterior compliance can be evaluated, set a real exterior lighting zone
type on the project.  Adding an ExteriorArea while the zone is still
EXT_ZONE_UNSPECIFIED emits a warning — call
set_exterior_lighting_zone_type_in_project to fix it.
"""

import logging
import os
from dotenv import load_dotenv

from comcheck_api import (
    COMcheckClient,
    project_exterior_lighting_operations as el_ops,
)
from comcheck_api.defaults import (
    get_default_exterior_area_template,
    get_default_fixture_template,
)
from comcheck_api.types.core_types import (
    ExteriorLightingZoneTypeOptions,
    ExteriorUseTypeOptions,
)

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


# ── Step 1: Set the exterior lighting zone type ───────────────────────────────
# Must be set to a real zone before exterior compliance can be evaluated.
project = el_ops.set_exterior_lighting_zone_type_in_project(
    project, ExteriorLightingZoneTypeOptions.EXT_ZONE_NEIGHBORHOOD_BUS_DISTRICT
)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print(f"Zone type set: {project.lighting.exteriorLightingZoneType}")

# ── Step 2: Add an ExteriorArea with a fixture already populated ─────────────
# A 25-space lot (about 8,000 sq ft) lit by two 100 W LED pole lights: 200 W.
fixture = get_default_fixture_template()
fixture.description = "LED area light, pole mounted"
# fixtureType is the fixture's identifier within the area and must be unique
# there (the template's "Fixture" would clash with the next one).
fixture.fixtureType = "Parking LED"
fixture.fixtureWattage = 100.0  # W per fixture
fixture.quantity = 2

exterior_area = get_default_exterior_area_template()
exterior_area.areaDescription = "Main Parking Area"
exterior_area.exteriorType = ExteriorUseTypeOptions.EXTERIOR_PARKING_AREA
exterior_area.useQuantity = 8000.0  # sq ft
exterior_area.exteriorLightingSpace = exterior_area.exteriorLightingSpace.model_copy(
    deep=True, update={"fixture": [fixture]}
)

project = el_ops.add_exterior_area_to_project(project, exterior_area)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print(f"ExteriorArea added: {exterior_area.areaDescription!r}")

# ── Step 2b: Add an entrance, whose units differ from the template's ────────
# A main entry is measured in feet of door width, not square feet.
# A main entry is tradable, like the template's parking area, so isTradable
# stays True. Set it to False for a non-tradable type (an ATM, a building
# facade, ...): compliance and the report use the right value anyway, but
# COMcheck Web's exterior lighting page uses the saved one. quantityUnits isn't
# set: the backend works it out from exteriorType.
entry_fixture = get_default_fixture_template()
entry_fixture.description = "LED downlight in entry canopy"
entry_fixture.fixtureType = "Entry downlight"
entry_fixture.fixtureWattage = 15.0
entry_fixture.quantity = 2

entrance = get_default_exterior_area_template()
entrance.areaDescription = "Main Entrance"
entrance.exteriorType = ExteriorUseTypeOptions.EXTERIOR_MAIN_ENTRY
entrance.useQuantity = 6.0  # a 6 ft double door
entrance.exteriorLightingSpace = entrance.exteriorLightingSpace.model_copy(
    deep=True, update={"fixture": [entry_fixture]}
)
project = el_ops.add_exterior_area_to_project(project, entrance)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print(f"ExteriorArea added: {entrance.areaDescription!r}")

# ── Step 3: List all exterior areas ───────────────────────────────────────────
keys = el_ops.get_exterior_area_keys_from_project(project)
print(f"Exterior areas: {keys}")

# ── Step 4: Update the ExteriorArea (change quantity) ────────────────────────
project = el_ops.update_exterior_area_in_project(
    project,
    "Main Parking Area",
    {"useQuantity": 9000.0},
)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("ExteriorArea updated: useQuantity → 9000.0")

# ── Step 5: Add a second fixture via the batch fixture operation ─────────────
# update_fixtures_in_exterior_area matches fixtures by fixtureType — upserts
# either add a new fixture or replace an existing one with the same
# fixtureType, and remove_fixture_types deletes by fixtureType.  It handles
# the read-modify-write of exteriorLightingSpace.fixture[] internally, so
# there's no need to fetch and merge the existing fixture list by hand.
new_fixture = get_default_fixture_template()
new_fixture.description = "LED wall pack on building"
new_fixture.fixtureType = "Wall pack LED"
new_fixture.fixtureWattage = 30.0
new_fixture.quantity = 2

project = el_ops.update_fixtures_in_exterior_area(
    project,
    "Main Parking Area",
    upserts=[new_fixture],
)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("Second fixture added to Main Parking Area")

# ── Step 6: Update the first fixture and remove the second, in one batch ─────
# Three poles for the larger 9,000 sq ft lot.
updated_fixture = get_default_fixture_template()
updated_fixture.description = "LED area light, pole mounted"
updated_fixture.fixtureType = "Parking LED"  # matches the fixture added in Step 2
updated_fixture.fixtureWattage = 90.0
updated_fixture.quantity = 3

project = el_ops.update_fixtures_in_exterior_area(
    project,
    "Main Parking Area",
    upserts=[updated_fixture],
    remove_fixture_types=["Wall pack LED"],
)

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("Parking LED updated to 3 x 90.0 W, Wall pack LED removed")

# ── Step 7: Remove the ExteriorArea ──────────────────────────────────────────
project = el_ops.remove_exterior_area_from_project(project, "Main Parking Area")

project = client.update_project(PROJECT_ID, project)
if not project:
    raise ValueError("Project not found after update")
print("ExteriorArea removed: 'Main Parking Area'")

keys = el_ops.get_exterior_area_keys_from_project(project)
print(f"Remaining exterior areas: {keys}")
