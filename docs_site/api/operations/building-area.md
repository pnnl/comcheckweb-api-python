# Building Area Operations

Building areas are stored in `lighting.wholeBldgUse[]`, one `WholeBldgUse`
per area. A building area is the parent of envelope components, interior
lighting spaces, and energy credits, so add one before adding any of those.

```python
from comcheck_api import project_building_area_operations as ba_ops
```

## Key concepts

- **Building areas are identified by `key`.** Update and remove operations
  find a building area by its `key`. Other components point to it through
  `bldgUseKey` (envelope components, energy credits). Interior spaces use
  `key` instead.
- **`areaDescription` must be unique** within `lighting.wholeBldgUse[]`. The
  check is case-sensitive. Adding or renaming an area to a description that's
  already used raises a `ValueError`. This applies on every path to the list,
  including `lighting.append_subcomponent` and `update_subcomponent_list`.
- **A building area added without a `key` gets a UUID one.** Adding an area
  whose `key` is already used raises a `ValueError`.
- **References must point at an existing area.** Every envelope component's
  `bldgUseKey` must match a building area `key`. Energy credits may also use
  `None` for a project-wide credit. `validate_project` reports mismatches
  (error type `building_area_reference`), and the envelope update operations
  reject a `bldgUseKey` that matches no area.
- **Use the default template for new areas.**
  `get_default_building_area_template()` returns an area with a new unique
  `key` and `areaDescription` every time you call it.
- **`powerDensity` is given by the backend.** The lighting power density
  (W/ft²) follows from `wholeBldgType` and the energy code, so you don't need
  to set it. The template leaves it at 0.
- **`interiorLightingSpace` is filled in for you.** If it's `None` when you
  add the area, it's set from the default template.
- **Removing a building area also removes its interior lighting spaces,
  their fixtures, and its energy credits** (`efficiencyPackages` entries with
  a matching `bldgUseKey`). If envelope
  components still use the area, the removal raises a `ValueError` listing
  them, unless you pass `cascade=True`, which removes those components too (as
  COMcheck Web does).

## Operations

| Function | Description |
|---|---|
| `add_building_area_to_project(project, new_building_area)` | Add a new building area |
| `update_building_area_in_project(project, building_area_key, updates)` | Update an existing building area |
| `remove_building_area_from_project(project, building_area_key, cascade=False)` | Remove a building area with its interior lighting spaces, fixtures and energy credits; with `cascade=True`, also its envelope components |
| `get_building_area_keys_from_project(project)` | List the `key` and `areaDescription` of all building areas |

## Adding a building area

```python
from comcheck_api.defaults import get_default_building_area_template
from comcheck_api.types import WholeBuildingTypeOptions

area = get_default_building_area_template()
area.areaDescription = "Office Area"
area.wholeBldgType = WholeBuildingTypeOptions.WHOLE_BUILDING_OFFICE
area.floorArea = 10000.0

project = ba_ops.add_building_area_to_project(project, area)
area_key = area.key
```

## Updating a building area

Pass only the fields you want to change. Fields you don't pass keep their
values:

```python
project = ba_ops.update_building_area_in_project(
    project,
    area_key,
    {"floorArea": 12000.0, "areaDescription": "Office Area - Level 1"},
)
```

Raises `ValueError` if `building_area_key` is not found, if the new
`areaDescription` already belongs to another building area, or if the update
changes the `key` while envelope components or energy credits still use it.

## Removing a building area

```python
project = ba_ops.remove_building_area_from_project(project, area_key)
```

The area's interior lighting spaces and their fixtures are stored inside the
area, so they're removed with it, and so are its energy credits. Project-wide
energy credits (`bldgUseKey` of `None`) and fixture schedules are kept.

This raises a `ValueError` if envelope components (roofs, walls, floors,
windows, doors, skylights) still use the area; the message lists them. To
remove them along with the area, as COMcheck Web does:

```python
project = ba_ops.remove_building_area_from_project(project, area_key, cascade=True)
```

With `cascade=True`, a removed wall or roof takes its nested windows, doors and
skylights with it, and nested items of the area inside another area's wall or
roof are removed too.

To see what uses an area beforehand:

```python
from comcheck_api.utilities.building_area_references import (
    find_building_area_references,
)

for ref in find_building_area_references(project, area_key):
    print(ref.path, ref.identifier)  # e.g. envelope.agWall.0 Ext Wall:Ext Wall 1
```

## Listing building areas

```python
keys = ba_ops.get_building_area_keys_from_project(project)
# [{"key": "3f2c...", "areaDescription": "Office Area"}, ...]
```

See `examples/project_operations/building_area_operations.py` for a full walkthrough.

## Related

- [Types Guide — Building Area](../../types-guide.md#building-area) — `WholeBldgUse`, `WholeBuildingTypeOptions`
- [Envelope](envelope.md), [Interior Lighting](interior-lighting.md), [Credits](credits.md) — components that belong to a building area
- [Project Defaults](../defaults.md) — `get_default_building_area_template`
