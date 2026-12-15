---
name: comcheck-api
description: Use this skill when the user is writing Python code that uses
  the comcheck_api package to build COMcheck project JSON, run compliance
  simulations against the PNNL COMcheck Web API, or work with envelope
  or building-area operations. Triggers on imports of `comcheck_api`,
  mentions of COMcheck/ASHRAE 90.1/IECC compliance, or requests to
  validate building energy code compliance.
---

# COMcheck API Python Package Skill

## When to use this skill

Triggers:
- The user imports `comcheck_api` or asks for help with it.
- The user mentions COMcheck, ASHRAE 90.1, IECC, or commercial building
  energy code compliance.
- The user wants to build, update, or run a simulation on a COMcheck
  project from Python.

## Core concepts

- **Single entry point**: `COMcheckClient` is the only client class
  users instantiate. Construct with `api_key=...`. The client does
  **not** auto-read any environment variable — read it yourself and
  pass it: `COMcheckClient(api_key=os.environ["COM_API_KEY"])`.
- **Project shape**: a project is a `ComBuilding` Pydantic model with
  lowercase top-level fields: `project` (metadata), `location`,
  `envelope`, `lighting` (which contains `wholeBldgUse[]` — the
  building areas), `hvac`, `swhSystem` (water heaters),
  `renewable`, `efficiencyPackages` (energy credits), and `control`
  (energy code). No `Project`/`Control` PascalCase aliases exist.
  The shared `fixtureSchedule[]` exists on the model but has **no
  operation functions** — leave it at template defaults. All other
  mutable areas have dedicated modules.
- **Operation modules (functional)**: all mutations go through free
  functions that take a `ComBuilding` and return a new `ComBuilding`:
  - `project_building_area_operations` — `WholeBldgUse` items
  - `project_envelope_operations` — roofs, walls, floors, windows, doors, skylights, thermal bridges
  - `project_interior_lighting_operations` — `ActivityUse` items, aliased as `InteriorSpace` (interior lighting spaces + fixtures)
  - `project_exterior_lighting_operations` — `ExteriorUse` items, aliased as `ExteriorArea`, + zone type
  - `project_mechanical_operations` — HVAC systems, fan systems (with fans), plants, water heaters
  - `project_renewable_operations` — renewable exception, on-site systems, off-site procurement
  - `project_credit_operations` — energy credits (`EfficiencyPackage` items) per building area, multiplier exception, core and shell credit
- **Envelope items attach to a building-area key**: every
  `add_*_to_project` envelope function takes
  `(project, building_area_key, new_component)`. Look up the key
  with `ba_ops.get_building_area_keys_from_project(project)` first.
  Default projects have **no** building areas — add one with
  `ba_ops.add_building_area_to_project(...)` before any envelope
  work.
- **Defaults**: `comcheck_api.defaults` has `get_default_*_template()`
  functions that return Pydantic models filled with sensible defaults.
  Always start from these.
- **Simulation flow is async**: `start_run_simulation` returns a
  session ID; `wait_for_simulation_result(session_id, timeout=900,
  interval=5)` waits and returns the server's result unchanged. It
  returns for `"SUCCESS"` and for a project that doesn't comply
  (`"FAILED"` with exactly `SIMULATION_NOT_COMPLIANT_MESSAGE`,
  "Compliance check failed"), and raises `COMCheckSimulationError` on any
  other `"FAILED"`. `"SUCCESS"` doesn't mean it complies: check
  `performanceRating` (0 or more passes). It's the envelope simulation
  (90.1 Appendix C), for 90.1- and IECC 2024-based codes only. See `comcheck_api.types.SimulationStatus`
  for known lifecycle values (the catalog isn't exhaustive — only
  the terminal pair is guaranteed stable).
- **U-values are calculated server-side**: `update_uvalues(project)`
  sends `{"location": ..., "agWall": [...], "roof": [...], ...}` (location is required — the climate zone
  drives the required u-values), fetches the proposed/effective u-values, and
  writes
  them back onto the matching `agWall`, `bgWall`, `roof`, and `floor`
  assemblies (only these get calculated u-values; `effectiveUFactor`
  is `agWall`-only). `start_run_simulation` calls this automatically,
  so you rarely call it directly — use it only when you need refreshed
  u-values on a project outside the simulation flow.
- **Interior lighting allowed wattage is also calculated server-side**:
  `calculate_interior_space_allowed_wattage(project, area_description)` and
  `calculate_interior_spaces_allowed_wattage(project)` send the whole
  project; the single form picks the interior space by its
  `areaDescription`, which must already exist in the project. The energy code
  defaults to `project.control.code` (override with `energy_code=`). Neither
  method mutates the project or writes to `allowedWattage`; both return the
  raw calculation payload (`{"spaceAllowedWattage": ...}` for the single
  form, `{areaDescription: wattage, ...}` for the list form).
- **Renewable areas and capacity are calculated server-side**:
  `area_for_renewable(project)` writes `largestThreeFloorArea` and
  `roofAreaForRenewable` onto `project.renewable`;
  `renewable_capacity(project)` writes `requiredCapacity`,
  `proposedCapacity`, `requiredOffsiteRenewableEnergy`, and
  `proposedOffsiteRenewableEnergy`. Both mutate and return the same
  project, like `update_uvalues`. Both send the full project; the energy
  code comes from `project.control.code`.
- **Changing the renewable exception changes the capacity**: use
  `client.set_renewable_exception(project, exception)`, which sets the
  exception and calls `renewable_capacity` in one step (the project is only
  changed if the API call succeeds). If you use
  `rn_ops.set_renewable_exception_in_project` directly, call
  `client.renewable_capacity(project)` right after.
- **`largestThreeFloorArea` depends on `numberOfFloors`**: with 3 floors or
  fewer it is the total building area floor area and `area_for_renewable`
  calculates it (setting it via `update_renewable_in_project` raises). With
  more than 3 floors **ask the user for it** and set it with
  `update_renewable_in_project(project, {"numberOfFloors": n,
  "largestThreeFloorArea": area})`; it can't exceed the sum of
  `lighting.wholeBldgUse[].floorArea`, or the op raises `ValueError`.
- **Energy credits are calculated server-side**:
  `calculate_energy_credits(project)` returns an `EnergyCreditResult`
  (`energyCredits[]` per building area and credit type, `proposed`,
  `required`, renewable and load management totals, `warnings`,
  `userAlerts`, and a derived `passes`). Unlike the renewable methods it
  does **not** modify the project.
  `calculate_single_energy_credit(project, building_area_key, energy_credit)`
  returns the same result for one `EfficiencyPackage` as if it were the only
  credit (the other credits are dropped from a copy; `proposed` is that
  credit's value). Use it when asked how much one
  credit is worth.

## Quick start

```python
import os

from comcheck_api import COMcheckClient
from comcheck_api.defaults import get_default_project_template

# Client does NOT auto-read COM_API_KEY — pass it in.
client = COMcheckClient(api_key=os.environ["COM_API_KEY"])

# Build a project from a default template
project = get_default_project_template()
project.project.projectTitle = "5,000 sqft office in Seattle"

# Run a simulation
session_id = client.start_run_simulation(project)

# Wait for the result: returned when it finishes or doesn't comply,
# COMCheckSimulationError on an error
result = client.wait_for_simulation_result(session_id)
print(result["performanceRating"])
```

## Conventions (do)

- Use `get_default_*_template()` to start any new component, then
  customize. Don't construct `ComBuilding` from scratch.
- Use the operation modules (e.g.,
  `env_ops.add_ag_wall_to_project(project, area_key, wall)`) to
  mutate project structure. Don't manipulate nested dicts directly.
- For envelope items, look up the building-area key first via
  `ba_ops.get_building_area_keys_from_project(project)`. The key
  goes between `project` and the new component in every
  `add_*_to_project` envelope call.
- Set enum-typed fields (`orientation`, `wallType`, `code`, etc.)
  with members from the matching `*Options` enum imported from
  `comcheck_api.types` — not raw strings, which trigger
  Pydantic serialization warnings.
- Pass `api_key=` explicitly to `COMcheckClient(...)`. The SDK does
  **not** auto-load any env var — read it yourself:

  ```python
  from dotenv import load_dotenv
  load_dotenv()
  client = COMcheckClient(api_key=os.environ["COM_API_KEY"])
  ```

  `client.set_api_key(api_key)` is the equivalent post-construction
  setter. Users get a Personal Access Token from the COMcheck Web
  site (Settings → Developer Setting); see the
  [GitHub README](https://github.com/pnnl/comcheckweb-api-python#1-obtain-an-api-key)
  or the
  [Getting Started page](https://pnnl.github.io/comcheckweb-api-python/getting-started/)
  for the full walkthrough.
- Wrap network calls in try/except and catch `COMCheckHTTPError`,
  `COMCheckConnectionError`, `COMCheckValidationError`,
  `COMCheckSimulationError`. A project ID that doesn't exist, or that the
  user can't access, raises `COMCheckHTTPError` with status `403`.
- The package uses `httpx`, not `requests`.

## Conventions (don't)

- Don't construct project JSON by hand — use templates + operation
  functions.
- Don't suggest `requests` — the SDK is `httpx`-based.
- Don't import private modules (anything starting with `_`).
- Don't poll faster than every 5 seconds (`interval` below 5), and don't
  write your own polling loop — use `wait_for_simulation_result`.
- Don't put the API key in source code; use env var or argument.
- Don't use `comcheck_api.managers.*` (e.g. `AgWallListManager`,
  `RoofListManager`). Those are internal list-mutation helpers; they
  bypass the validation logic in the operation modules. Always go
  through `project_envelope_operations` and
  `project_building_area_operations` instead.
- Don't add, update, or remove `fixtureSchedule[]` — no operations
  exist for it yet. The `COMcheckClient` user methods (`list_projects`,
  `get_project`, `update_project`, `update_uvalues`, `start_run_simulation`,
  `wait_for_simulation_result`, `get_simulation_status`,
  `get_simulation_result`, `set_api_key`)
  are fully supported and fine to use. The compliance/report client
  methods (`check_UA_compliance`, `check_requirements`,
  `generate_report`) are also fully supported, as are the allowed-wattage
  methods (`calculate_interior_space_allowed_wattage`,
  `calculate_interior_spaces_allowed_wattage`), the renewable methods
  (`area_for_renewable`, `renewable_capacity`, `set_renewable_exception`),
  `calculate_energy_credits` / `calculate_single_energy_credit`, and the
  mechanical methods (`calculate_hvac_system_efficiency`,
  `validate_hvac_system_economizer`, `calculate_plant_efficiency`,
  `calculate_water_heater_efficiency`, `calculate_fan_pressure_drop_credit`,
  `check_fan_system_compliance`, `calculate_fan_maximum_allowable_hp`,
  `update_fan_system_compliance`, `update_fan_pressure_drop_credits`,
  `update_fan_maximum_allowable_hp`). If asked for an
  unsupported mutation area, tell the user it's not implemented and
  offer building-area / envelope / lighting / mechanical / renewable / credits / simulation instead.
  `comcheck_api.list_operations()` enumerates the `building_area`,
  `envelope`, `interior_lighting`, `exterior_lighting`, `mechanical`,
  `credits`, and `renewable` groups.

## Common patterns

### Adding a building area, then an above-grade wall

`get_default_project_template()` starts with **zero building
areas** — add one before attaching any envelope component.

```python
from comcheck_api import (
    project_envelope_operations as env_ops,
    project_building_area_operations as ba_ops,
)
from comcheck_api.defaults import (
    get_default_building_area_template,
    get_default_ag_wall_template,
)
from comcheck_api.types import OrientationOptions, WallTypeOptions

# 1. Add the building area (no areas exist by default).
area = get_default_building_area_template()
area.areaDescription = "Open office"
# Set wholeBldgType and floorArea. powerDensity is given by the backend; leave it at 0.
project = ba_ops.add_building_area_to_project(project, area)

# 2. Look up its key.
area_key = ba_ops.get_building_area_keys_from_project(project)[0]["key"]

# 3. Attach the wall to that area. Envelope templates start blank (the wall
#    starts as WOOD_FRAME_16_AG_WALL, with no area, insulation or U-factor).
wall = get_default_ag_wall_template()
wall.description = "South wall"
wall.wallType = WallTypeOptions.METAL_FRAME_16_AG_WALL
wall.orientation = OrientationOptions.SOUTH   # use the enum, not "SOUTH"
wall.grossArea = 4800.0                        # field is grossArea, not area
wall.cavityRValue = 13.0
project = env_ops.add_ag_wall_to_project(project, area_key, wall)
```

### Listing the user's projects and updating one

```python
projects = client.list_projects()
target = next(p for p in projects if p["name"] == "My office")  # key is "name", not "title"
project_obj = client.get_project(target["_id"])     # note the underscore
project_obj.project.projectTitle = "My office (revised)"
client.update_project(project_id=target["_id"], project_data=project_obj)
```

`list_projects()` returns **raw, untyped dicts** straight from the API
(no TypedDict enforces the shape). Each entry looks like:
`{"_id", "name", "energyCode", "status", "sharing", "ownedByMe",
"lastUpdated"}`. The display name is under `"name"` — there is **no
`"title"` key** (matching on `"title"` silently fails with
`StopIteration`/`KeyError`).

`get_project(project_id, mode="json")` returns a raw dict instead of
a `ComBuilding` model — handy when you just need the JSON shape.

### Waiting for a simulation with a timeout

```python
from comcheck_api import COMCheckSimulationError

session_id = client.start_run_simulation(project)
try:
    result = client.wait_for_simulation_result(
        session_id, timeout=600, interval=10
    )
except COMCheckSimulationError as error:  # a simulation error, not a rating
    print(f"Simulation error: {error}")
except TimeoutError:
    print(f"Simulation {session_id} didn't finish in 10 minutes")
else:
    project.performanceRating = result["performanceRating"]
    project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
```

### Adding interior lighting (InteriorSpace + fixtures)

Interior lighting lives under `wholeBldgUse[i].activityUse[]`.  Use
`project_interior_lighting_operations`.  Fixtures are batch-edited via
`update_fixtures_in_interior_space`, matched by `fixtureType` (the
schema-documented uniqueness key for fixtures within a lighting space, not
`id`).

```python
from comcheck_api import project_interior_lighting_operations as il_ops
from comcheck_api.defaults import get_default_interior_space_template, get_default_fixture_template
from comcheck_api.types.core_types import ActivityTypeOptions

# fixtureType is the required identifier (a description string); lightingType
# is optional and marked for deprecation, so leave it unset.
fixture = get_default_fixture_template()
fixture.description = "Recessed LED"
fixture.fixtureType = "Recessed LED"
fixture.fixtureWattage = 20.0
fixture.quantity = 10

interior_space = get_default_interior_space_template()
interior_space.areaDescription = "Open Office"
interior_space.activityType = ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN
interior_space.interiorLightingSpace = interior_space.interiorLightingSpace.model_copy(
    deep=True, update={"fixture": [fixture]}
)
project = il_ops.add_interior_space_to_project(project, area_key, interior_space)

# Update a field — fixtures are preserved unless you also pass interiorLightingSpace
project = il_ops.update_interior_space_in_project(
    project, area_key, "Open Office", {"floorArea": 2500.0}
)

# Batch add/update/remove fixtures in one call, matched by fixtureType
new_fixture = get_default_fixture_template()
new_fixture.fixtureType = "Pendant LED"
new_fixture.fixtureWattage = 35.0
project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    upserts=[new_fixture],
    remove_fixture_types=["Recessed LED"],
)

# Remove
project = il_ops.remove_interior_space_from_project(project, area_key, "Open Office")

# Allowed wattage is calculated server-side via COMcheckClient, not il_ops.
# Pass the whole project and the space's areaDescription; the energy code
# defaults to project.control.code.
result = client.calculate_interior_space_allowed_wattage(project, "Open Office")
# {"spaceAllowedWattage": 560}
results = client.calculate_interior_spaces_allowed_wattage(project)
# {"Open Office": 560, ...} — every space, keyed by areaDescription
```

### Adding exterior lighting (ExteriorArea + zone type)

Exterior lighting lives under `lighting.exteriorUse[]`.  Set a real zone type
first, then add `ExteriorArea` items with fixtures inline.

```python
from comcheck_api import project_exterior_lighting_operations as el_ops
from comcheck_api.defaults import get_default_exterior_area_template, get_default_fixture_template
from comcheck_api.types.core_types import ExteriorLightingZoneTypeOptions, ExteriorUseTypeOptions

# Must set zone type before exterior compliance can be evaluated.
# EXT_ZONE_UNSPECIFIED raises ValueError; a raw string raises TypeError.
project = el_ops.set_exterior_lighting_zone_type_in_project(
    project, ExteriorLightingZoneTypeOptions.EXT_ZONE_NEIGHBORHOOD_BUS_DISTRICT
)

fixture = get_default_fixture_template()
fixture.description = "Parking LED"
fixture.fixtureType = "Parking LED"
fixture.fixtureWattage = 150.0
fixture.quantity = 8

exterior_area = get_default_exterior_area_template()
exterior_area.areaDescription = "Main Parking Area"
exterior_area.exteriorType = ExteriorUseTypeOptions.EXTERIOR_PARKING_AREA
exterior_area.exteriorLightingSpace = exterior_area.exteriorLightingSpace.model_copy(
    deep=True, update={"fixture": [fixture]}
)
project = el_ops.add_exterior_area_to_project(project, exterior_area)

# Adding while zone is EXT_ZONE_UNSPECIFIED emits UserWarning (not an error)
project = el_ops.update_exterior_area_in_project(
    project, "Main Parking Area", {"useQuantity": 6000.0}
)

# Batch add/update/remove fixtures in one call, matched by fixtureType
new_fixture = get_default_fixture_template()
new_fixture.fixtureType = "Entrance LED"
new_fixture.fixtureWattage = 80.0
project = el_ops.update_fixtures_in_exterior_area(
    project, "Main Parking Area", upserts=[new_fixture]
)

project = el_ops.remove_exterior_area_from_project(project, "Main Parking Area")
```

### Checking compliance/requirements and generating a report

These are synchronous (no polling). All three take a `ComBuilding`
directly.

```python
# Per-category compliance status
compliance = client.check_UA_compliance(project)
if compliance["mandatoryRequirementsMet"]:
    ...

# Applicable requirements
requirements = client.check_requirements(project)

# PDF report — returns {url, expires, fileName}. The url is a short-lived
# presigned S3 URL (expires within minutes); don't cache it.
report = client.generate_report(project)

# Download the PDF (saves using the server fileName; default dir is ~/Downloads)
report = client.generate_report(project, download=True)
report = client.generate_report(project, download=True, download_dir="./out")

# Toggle report sections (all default to True)
report = client.generate_report(
    project, envelope=True, intlighting=True, extlighting=False, mechanical=True
)

# Use backstop compliance (defaults to False)
report = client.generate_report(project, use_backstop_compliance=True)
```

`generate_report` deliberately does **not** open a browser — it's a
library, so it returns metadata and lets the caller decide
(`webbrowser.open(report["url"])`).

### Adding renewable energy systems

Renewable requirements only apply under some energy codes, but the
operations don't check `control.code` and you don't need to either. The API
decides whether the code uses renewable data, and renewable inputs on other
codes do no harm. Exception
and on-site systems coexist — setting an exception doesn't preclude adding
renewable systems. **Confirm with the user before adding off-site
procurement** (not always present on projects).

```python
from comcheck_api import project_renewable_operations as rn_ops
from comcheck_api.defaults import (
    get_default_renewable_system_template,
    get_default_offsite_renewable_procurement_template,
)
from comcheck_api.types import (
    RenewableExceptionOptions,
    RenewableSystemTypeOptions,
    RenewableSystemCapacityUnitOptions,
    OffsiteRenewableProcurementType,
)

# 1. Set a renewable exception (coexists with systems). This also refreshes
#    the renewable capacity from the API.
project = client.set_renewable_exception(
    project, RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_NONE
)

# 1b. More than 3 floors: largestThreeFloorArea comes from the user and can't
#     exceed the total building area floor area
# project = rn_ops.update_renewable_in_project(
#     project, {"numberOfFloors": 5, "largestThreeFloorArea": 30000.0}
# )

# 2. Add an on-site renewable system
renewable_system = get_default_renewable_system_template()
renewable_system.description = "Rooftop Solar"
renewable_system.renewableSystemType = RenewableSystemTypeOptions.RENEWABLE_SYSTEM_TYPE_SOLAR
renewable_system.renewableSystemCapacity = 50000.0
renewable_system.renewableSystemCapacityUnit = RenewableSystemCapacityUnitOptions.RENEWABLE_SYSTEM_UNIT_WATT
project = rn_ops.add_renewable_system_to_project(project, renewable_system)

# 3. Only add off-site procurement if confirmed with the user
# offsite_procurement = get_default_offsite_renewable_procurement_template()
# offsite_procurement.description = "Wind PPA"
# offsite_procurement.offsiteRenewableProcurementType = (
#     OffsiteRenewableProcurementType.OFFSITE_RENEWABLE_PROCUREMENT_PHYSICAL_AGREEMENT
# )
# offsite_procurement.offsiteRenewableEnergy = 100000.0  # kWh
# project = rn_ops.add_offsite_renewable_procurement_to_project(project, offsite_procurement)

# 4. Calculate renewable areas and capacity (written onto project.renewable)
project = client.area_for_renewable(project)
project = client.renewable_capacity(project)
```

### Adding mechanical systems

Mechanical operations cover HVAC systems, fan systems, HVAC plants, and service
water heating. The `hvac` singleton can be `MISSING` and is created automatically
on add. Fan systems link to HVAC systems via a UUID (`fanSystemKey`) that is
set by the library — use `assign_fan_system_to_hvac_system` to create the link
by description.

```python
from comcheck_api import project_mechanical_operations as mech_ops
from comcheck_api.defaults import (
    get_default_hvac_system_template,
    get_default_fan_system_template,
    get_default_fan_template,
    get_default_hvac_plant_template,
    get_default_water_heater_template,
)

# 1. Add an HVAC system
hvac_system = get_default_hvac_system_template()
hvac_system.description = "Rooftop Unit 1"
hvac_system.quantity = 2
project = mech_ops.add_hvac_system_to_project(project, hvac_system)

# 2. Add a fan system
fan_system = get_default_fan_system_template()
fan_system.description = "Supply Fan 1"
project = mech_ops.add_fan_system_to_project(project, fan_system)

# 3. Add a fan to the fan system
fan = get_default_fan_template()
fan.description = "Fan 1"
fan.nameplateHp = 7.5
fan.designBrakeHp = 5.0  # brake HP method: needed for update_fan_maximum_allowable_hp
project = mech_ops.add_fan_to_fan_system(project, "Supply Fan 1", fan)

# 4. Assign the fan system to the HVAC system (by description, not UUID)
project = mech_ops.assign_fan_system_to_hvac_system(
    project, "Rooftop Unit 1", "Supply Fan 1"
)

# 5. Add a plant
plant = get_default_hvac_plant_template()  # hot water boiler, 100 kBtu/hr
plant.description = "Boiler 1"
project = mech_ops.add_hvac_plant_to_project(project, plant)

# 6. Add a water heater (swhSystem is top-level, not under hvac)
water_heater = get_default_water_heater_template()
water_heater.description = "Water Heater 1"
project = mech_ops.add_water_heater_to_project(project, water_heater)
```

**Fan system keys**: the library sets a new UUID on `fanSystemKey` when you add
a fan system if it's empty or already used. You cannot update `fanSystemKey`
directly — use `assign_fan_system_to_hvac_system` or `remove_fan_system_from_project`
(which clears `fanSystemKey` on referencing HVAC systems).

### Calculating mechanical requirements (server-side)

`mech_ops` only edits the project. Efficiency requirements, economizer
checks, and fan calculations come from `COMcheckClient`. There are two kinds:

- **Lookups** take a single model (or a list) plus an explicit `energy_code`
  and return results without touching the project.
- **Write-backs** take the project and a fan system `description`, and write
  the calculated values onto that fan system in place.

```python
from comcheck_api.types.core_types import (
    CondenserTypeOptions,
    CoolingEquipmentTypeOptions,
    FanSystemPressureDropCredits,
    FuelTypeOptions,
    HeatingEquipmentTypeOptions,
    SWHFuelTypeOptions,
    SWHSystemTypeOptions,
)

energy_code = str(project.control.code)  # required: these lookups don't read the project

# HVAC efficiency — results keyed by description. Pass a list for several
# systems in one call (descriptions must be unique).
hvac_system = get_default_hvac_system_template()
hvac_system.description = "Rooftop Unit 1"
hvac_system.coolingEquipment = CoolingEquipmentTypeOptions.ROOFTOP_PACKAGE_UNIT
hvac_system.condenser = CondenserTypeOptions.AIR_COOLED
hvac_system.coolingEquipCapacity = 80.0      # kBtu/hr
hvac_system.heatingEquipment = HeatingEquipmentTypeOptions.CENTRAL_FURNACE
hvac_system.fuel = FuelTypeOptions.GAS
hvac_system.heatingEquipCapacity = 100.0     # kBtu/hr
eff = client.calculate_hvac_system_efficiency(hvac_system, energy_code)
# {"Rooftop Unit 1": HVACSystemEfficiency(minHeatingEfficiency=81.0, heatingEfficiencyUnits="% Et", ...)}

# Economizer check for one system — an EconomizerValidation (not keyed)
check = client.validate_hvac_system_economizer(hvac_system, energy_code)
# check.complies, check.coolCapLimitNoEconomizer, check.coolCapNoReqLimit

# Plant and water heater efficiency — keyed by description, like HVAC.
# Every lookup needs a non-empty description; the templates leave it blank.
plant_eff = client.calculate_plant_efficiency(plant, energy_code)
water_heater = get_default_water_heater_template()
water_heater.description = "Water Heater 1"
water_heater.swhSystemType = SWHSystemTypeOptions.STORAGE_WATER_HEATER
water_heater.fuelType = SWHFuelTypeOptions.GAS
swh_eff = client.calculate_water_heater_efficiency(water_heater, energy_code)

# Fan calculations — lookups
credit = FanSystemPressureDropCredits(
    type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
    cfm=1000.0,  # the credit scales with airflow; it is 0 without cfm
)
value = client.calculate_fan_pressure_drop_credit(credit, energy_code)  # float
max_hp = client.calculate_fan_maximum_allowable_hp(fan, energy_code)    # float; needs fan.designBrakeHp > 0

# Fan calculations — write-backs onto project.hvac.fanSystem (by description)
project = client.update_fan_system_compliance(project, "Supply Fan 1")      # complies, complianceMessage, ...
project = client.update_fan_pressure_drop_credits(project, "Supply Fan 1")  # credit.pressureDropCredit
project = client.update_fan_maximum_allowable_hp(project, "Supply Fan 1")   # fan.brakeHp, fan.maxNameplateHp
```

- Build the input models from the default templates and set enum fields with
  the enum classes; the field types are strict, so made-up strings like
  `"NATURAL_GAS"` fail validation before any request is sent.
- `update_fan_maximum_allowable_hp` only applies to fan systems whose
  `complyMethod` is `FAN_SYSTEM_MOTOR_BRAKE_HP`; for any other method it
  warns and changes nothing. It calculates each fan's `brakeHp` (maximum
  BHP) and `maxNameplateHp` from `designBrakeHp` (BHP at system design
  conditions); neither needs to be entered. Fans without a
  `designBrakeHp` above 0 are skipped. Call it before checking a brake HP fan
  system's compliance: compliance fails until `brakeHp` is set.
- `update_fan_pressure_drop_credits` skips credits whose `type` is unset or
  `PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED`.

**Mechanical requirements**: not supported by this package. `requirementAnswer`
on HVAC systems, plants, and water heaters can't be set through the
update operations. Tell the user to save the project and fill out the mechanical
requirements on [COMcheck Web](https://comcheck.energycode.pnl.gov/). Don't try
to work around this.

### Adding energy credits

Energy credits apply to IECC 2021+, ASHRAE 90.1-2022, and state codes
based on them; each code family has its own credit type enum
(`EfficiencyPackageTypeOptions`, `IECC2024EnergyCreditTypeOptions`,
`VT2024EnergyCreditTypeOptions`, ...). Pick credit types matching
`project.control.code`. A building area holds at most one credit per type.

```python
from comcheck_api import project_credit_operations as cr_ops
from comcheck_api.types.core_types import (
    EfficiencyPackage,
    IECC2024EnergyCreditTypeOptions as Credit,
)

area_key = ba_ops.get_building_area_keys_from_project(project)[0]["key"]
project = cr_ops.add_energy_credit_to_project(
    project,
    area_key,
    EfficiencyPackage(
        type=Credit.EFF_PACKAGE_ENERGY_CREDIT_IECC2024_REDUCE_AIR_INFILTRATION,
        airInfiltration=0.25,
        airInfiltrationMeasurementType="AIR_INFILTRATION_MEASUREMENT_75PA",
    ),
)

result = client.calculate_energy_credits(project)  # project is not modified
print(result.required, result.proposed, result.passes)

# How much one credit is worth on its own (no need to add it first)
single = client.calculate_single_energy_credit(
    project, area_key,
    EfficiencyPackage(type=Credit.EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_FENESTRATION),
)
print(single.proposed, single.warnings)
```

## Gotchas

- **Field names are lowercase camelCase**, not PascalCase.
  `project.project.projectTitle`, `project.control.code`,
  `project.lighting.wholeBldgUse[0].areaDescription`. There is no
  `Project`, `Control`, `WholeBldgUse` (top-level), or `.title`.
- **AG/BG wall area field is `grossArea`**, not `area`. Same for
  roofs/floors/windows/doors. Setting `.area` silently does nothing
  because Pydantic models reject unknown attributes only in strict
  mode.
- **Use enum members for typed fields**: `OrientationOptions.NORTH`,
  `WallTypeOptions.WOOD_FRAME_16_AG_WALL`,
  `EnergyCodeOptions.CEZ_90_1_2022`. Setting them to raw strings
  works at runtime but emits `PydanticSerializationUnexpectedValue`
  warnings every time the model serializes.
- **There is no `STEEL_FRAME` wall type — steel framing maps to
  `METAL_FRAME_*`.** `WallTypeOptions` members are `WOOD_FRAME_16/24`,
  `METAL_FRAME_16/24`, `METAL_WALL_WO_TB`, `METAL_BLDG`, `CONCRETE`,
  `MASONRY`, `OTHER` (each suffixed `_AG_WALL`). A user asking for a
  "steel-frame wall" wants `WallTypeOptions.METAL_FRAME_16_AG_WALL`
  (or `_24_`).
- **`COMcheckClient(api_key=...)` does not auto-read env vars.** No
  `COM_API_KEY` fallback exists in `__init__`. Pass it explicitly.
- **`SimulationStatus` is a known-values catalog, not an exhaustive
  contract.** The server may emit lifecycle values not yet in the
  enum (e.g. `EVALUATING` was added in a later version). The
  `status` field comes back as a plain `str` so unknown values
  don't crash polling. Only `SUCCESS` and `FAILED` are guaranteed
  terminal — break/raise on those, keep polling for everything
  else (don't enumerate non-terminals).
- **A 500 from `start_run_simulation` usually means bad project
  data, not a server outage.** All HTTP errors surface as the same
  `COMCheckHTTPError` — there is no validation-specific exception, so
  a payload the engine rejects (e.g. a malformed shape like assigning
  a list to an object field, or project state the engine won't
  accept) comes back as a bare HTTP 500, indistinguishable from a
  real outage. To tell them apart, simulate a fresh
  `get_default_project_template()` project: if that succeeds, the 500
  is your project data, not the server. Inspect
  `COMCheckHTTPError.status_code` / `.response_data` for detail.

## When you need more detail

- For the authoritative list of what's implemented → call
  `comcheck_api.list_operations()`. Only operations it returns are
  supported.
- For envelope assemblies (roof, walls, floor, windows, doors,
  skylights, thermal bridges) → read `reference/operations.md`.
- For mechanical efficiency, economizer, and fan calculations → read the
  "Mechanical calculations" table in `reference/operations.md`.
- For Pydantic model field-level details → read `reference/types.md`.
- For the simulation start/poll/fetch flow → read
  `reference/simulation.md`.
- For compliance checks, requirements, and PDF report generation →
  read `reference/compliance.md`.
- To validate generated code against a mocked client → run
  `scripts/validate_code.py`.
