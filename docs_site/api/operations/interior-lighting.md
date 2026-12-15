# Interior Lighting Operations

Interior lighting spaces are stored in each building area's
`lighting.wholeBldgUse[].activityUse[]`, one `InteriorSpace` per space. Each
space holds one `InteriorLightingSpace`, whose `fixture[]` list holds its
fixtures.

```python
from comcheck_api import project_interior_lighting_operations as il_ops
```

## Key concepts

- **`InteriorSpace` is an alias of `ActivityUse`.** The schema name is
  `ActivityUse`. These operations use the `InteriorSpace` alias so it isn't
  confused with `ExteriorArea` (see the
  [Types Guide](../../types-guide.md#interior-lighting)).
- **Fixtures are batch-edited by `fixtureType`.** Use
  `update_fixtures_in_interior_space` to add, update, and/or remove fixtures
  on a space in one call — fixtures are matched by `fixtureType` (the
  schema-documented uniqueness key for fixtures within a lighting space),
  not `id`. You can still edit `interiorLightingSpace.fixture[]` directly
  and pass the whole `InteriorSpace` through `update_interior_space_in_project`
  if you prefer.
- **`InteriorSpace.key` is the parent building area's key.** The add
  operation sets it to `WholeBldgUse.key` for you.
- **`areaDescription` must be unique** within a building area's `activityUse[]`
  list. It is the identifier used by update and remove operations. Adding or
  renaming to a value already in use raises `ValueError`. The template is
  named `"Space 1"`, so give each space its own name; adding the template
  twice unchanged raises. If the value is empty, a unique one is generated
  with the prefix `"Space"`.
- **A building area must exist first.** Add one with
  [`add_building_area_to_project`](building-area.md).

## Operations

| Function | Description |
|---|---|
| `add_interior_space_to_project(project, building_area_key, new_interior_space)` | Add a new InteriorSpace to a building area |
| `update_interior_space_in_project(project, building_area_key, area_description, updates)` | Update an existing InteriorSpace (including its fixtures) |
| `update_fixtures_in_interior_space(project, building_area_key, area_description, upserts=[], remove_fixture_types=[])` | Batch add/update/remove fixtures, matched by `fixtureType` |
| `remove_interior_space_from_project(project, building_area_key, area_description)` | Remove an InteriorSpace and its fixtures |
| `get_interior_space_keys_from_project(project, building_area_key)` | List all interior spaces in a building area |

## Adding an InteriorSpace with fixtures

```python
from comcheck_api import (
    project_building_area_operations as ba_ops,
    project_interior_lighting_operations as il_ops,
)
from comcheck_api.defaults import (
    get_default_building_area_template,
    get_default_interior_space_template,
    get_default_fixture_template,
)
from comcheck_api.types import ActivityTypeOptions

# A building area must exist first
area = get_default_building_area_template()
project = ba_ops.add_building_area_to_project(project, area)
area_key = area.key

# Build the fixture. fixtureType is the required identifier (a description
# string); lightingType is optional and marked for deprecation.
fixture = get_default_fixture_template()
fixture.description = "Recessed LED"
fixture.fixtureType = "Recessed LED"
fixture.fixtureWattage = 20.0
fixture.quantity = 10

# Attach the fixture to the interior space before adding
interior_space = get_default_interior_space_template()
interior_space.areaDescription = "Open Office"
interior_space.activityType = ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN
interior_space.floorArea = 2000.0
interior_space.interiorLightingSpace = interior_space.interiorLightingSpace.model_copy(
    deep=True, update={"fixture": [fixture]}
)

project = il_ops.add_interior_space_to_project(project, area_key, interior_space)
```

## Updating an InteriorSpace

Pass only the fields you want to change — unchanged fields (including fixtures)
are preserved:

```python
project = il_ops.update_interior_space_in_project(
    project,
    area_key,
    "Open Office",
    {"floorArea": 2500.0},
)
```

## Batch adding, updating, and removing fixtures

`update_fixtures_in_interior_space` matches fixtures by `fixtureType` —
upserts either add a new fixture or replace an existing one with the same
`fixtureType`; `remove_fixture_types` deletes by `fixtureType`. It handles
the read-modify-write of `interiorLightingSpace.fixture[]` internally, so
there's no need to fetch and merge the existing fixture list by hand:

```python
new_fixture = get_default_fixture_template()
new_fixture.description = "Pendant LED"
new_fixture.fixtureType = "Pendant LED"
new_fixture.fixtureWattage = 35.0

project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    upserts=[new_fixture],
)
```

Update one fixture and remove another in the same call. An upsert replaces
the whole fixture, so set every field you want to keep: any field you leave
out gets the template's value (for example, `quantity` goes back to 1).

```python
updated_fixture = get_default_fixture_template()
updated_fixture.description = "Recessed LED"
updated_fixture.fixtureType = "Recessed LED"  # matches an existing fixture
updated_fixture.fixtureWattage = 24.0
updated_fixture.quantity = 40

project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    upserts=[updated_fixture],
    remove_fixture_types=["Pendant LED"],
)
```

Raises `ValueError` if two upserts share a `fixtureType`, or if a
`remove_fixture_types` entry doesn't match any current fixture.

To clear all fixtures, list every `fixtureType` in `remove_fixture_types`:

```python
project = il_ops.update_fixtures_in_interior_space(
    project,
    area_key,
    "Open Office",
    remove_fixture_types=["Recessed LED"],  # the remaining fixture
)
```

!!! warning "Dict updates replace nested objects"
    `update_interior_space_in_project` merges only the top level of a dict
    update. `{"interiorLightingSpace": {"fixture": []}}` replaces the whole
    lighting space, so its `description`, `allowanceType` and other fields
    are lost. To change a nested field this way, pass the full
    `interiorLightingSpace` with your change.

## Removing an InteriorSpace

```python
project = il_ops.remove_interior_space_from_project(project, area_key, "Open Office")
```

## Listing interior spaces

```python
keys = il_ops.get_interior_space_keys_from_project(project, area_key)
# [{"areaDescription": "Open Office", "activityType": ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN}, ...]
```

## Calculating allowed wattage (API)

Allowed wattage is calculated server-side via two `COMcheckClient` methods,
not the `il_ops` free functions above. Both send the whole project, so add
the interior spaces to the project first. The energy code defaults to
`project.control.code`; pass `energy_code=` to override it:

```python
# One InteriorSpace, selected by its areaDescription
result = client.calculate_interior_space_allowed_wattage(project, "Open Office")
# {"spaceAllowedWattage": 560}

# Every InteriorSpace in the project
results = client.calculate_interior_spaces_allowed_wattage(project)
# {"Open Office": 560, "Conference Room": 610} — keyed by areaDescription
```

These calls don't mutate the project or write the result onto
`allowedWattage` — they return the raw calculation payload for the caller to
use as needed.

See `examples/project_operations/interior_lighting_operations.py` and
`examples/client/allowed_wattage.py` for full walkthroughs.

## Related

- [Types Guide — Interior Lighting](../../types-guide.md#interior-lighting) — `InteriorSpace` (`ActivityUse`), `Fixture`, `ActivityTypeOptions`
- [Building Area](building-area.md) — interior spaces belong to a building area
- [Project Defaults](../defaults.md) — `get_default_interior_space_template`, `get_default_fixture_template`
- [COMcheckClient — Interior Lighting](../client.md#interior-lighting) — allowed wattage methods
