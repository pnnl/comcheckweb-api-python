# Envelope Operations

Envelope components are stored under `ComBuilding.envelope`. Roofs, above-
and below-grade walls, and floors sit in `envelope.roof[]`, `agWall[]`,
`bgWall[]`, and `floor[]`. Windows, doors, skylights, and thermal bridges
are nested inside their parent wall or roof.

```python
from comcheck_api import project_envelope_operations as env_ops
```

## Key concepts

- **Roofs, walls, and floors belong to a building area.** Pass the building
  area's `key` as `building_area_key` when you add one. It's written to the
  component's `bldgUseKey`.
- **Windows and doors go on a wall, and skylights go on a roof.** Pass the
  parent as `wall=` (an `AgWall` or `BgWall`) or `roof=`. A parent is
  required for non-alteration projects, and its `bldgUseKey` must match
  `building_area_key`. In alteration projects (`ProjectTypeOptions.ALTERATION`)
  these components are added without a parent, directly to
  `envelope.window[]`, `envelope.door[]`, or `envelope.skylight[]`.
- **Thermal bridges belong to an above-grade wall.** They can't exist
  without a parent.
- **Components are identified by `assemblyType`.** It's the component's
  name, written as `"<category>:<name>"` (e.g. `"Ext Wall:North Wall"`).
  Update and remove operations find a component by it. Window, door, and
  skylight operations search every wall or roof, so you don't pass the
  parent. See [Naming components](#naming-components-assemblytype).
- **A building area must exist first.** Add one with
  [`add_building_area_to_project`](building-area.md).
- **Set the air barrier option for IECC-based codes.**
  `envelope.airBarrierComplianceType` starts as `AIR_BARRIER_OPTION_UNKNOWN`.
  While it is, `check_UA_compliance` and `generate_report` emit a
  `UserWarning` for a project with envelope components under an IECC-based
  code. See [Project Defaults](../defaults.md#fields-that-depend-on-each-other)
  for the options.

## Naming components (`assemblyType`)

Every roof, wall, floor, window, door and skylight has an `assemblyType`.
It's the component's name and its ID. It has two parts, separated by the
first colon:

```text
Ext Wall:North Wall
└──┬───┘ └───┬────┘
category    name
```

The **category** says what kind of component it is, and it's fixed for
each list. The **name** is yours to choose.

| Component | List | Category | Example | Generated |
|---|---|---|---|---|
| Roof | `envelope.roof` | `Roof` | `"Roof:Main Roof"` | `"Roof:Roof 1"` |
| Above-grade wall | `envelope.agWall` | `Ext Wall` | `"Ext Wall:North Wall"` | `"Ext Wall:Ext Wall 1"` |
| Below-grade wall | `envelope.bgWall` | `Basement` | `"Basement:East Basement"` | `"Basement:Basement 1"` |
| Floor | `envelope.floor` | `Floor` | `"Floor:Slab"` | `"Floor:Floor 1"` |
| Window | on a wall | `Window` | `"Window:North Window"` | `"Window:Window 1"` |
| Door | on a wall | `Door` | `"Door:Main Entrance"` | `"Door:Door 1"` |
| Skylight | on a roof | `Skylight` | `"Skylight:Atrium"` | `"Skylight:Skylight 1"` |

You don't have to write the category yourself. When you add a component:

- **Leave `assemblyType` empty** (the templates do) and a name is
  generated: the category, then a number (the "Generated" column).
- **Give just the name** (`"North Wall"`) and the category is added:
  `"Ext Wall:North Wall"`.
- **Give the full value** (`"Ext Wall:North Wall"`) and it's kept as is.
- **A value with another category** (`"Roof:North Wall"` on a wall) raises
  `ValueError`. So does a name that contains a colon, unless you write the
  category in front of it: `"Ext Wall:North: Upper"`.

Renaming works the same way:
`update_ag_wall_in_project(project, "Ext Wall:North Wall", {"assemblyType": "South Wall"})`
renames the wall to `"Ext Wall:South Wall"`.

An `assemblyType` must be unique. Roofs, walls and floors must be unique
within their own list. Windows, doors and skylights must be unique across
the whole project, because their operations look for them on every wall
and roof. Adding or renaming to a name that's already used raises
`ValueError`.

Update and remove operations take the **full** value, category included:

```python
wall = get_default_ag_wall_template()
wall.assemblyType = "North Wall"
project = env_ops.add_ag_wall_to_project(project, area_key, wall)

print(project.envelope.agWall[-1].assemblyType)  # Ext Wall:North Wall
project = env_ops.update_ag_wall_in_project(
    project, "Ext Wall:North Wall", {"grossArea": 2000.0}
)
```

To find a generated name, read it from the returned project, e.g.
`project.envelope.roof[-1].assemblyType`.

## Operations

| Function | Description |
|---|---|
| `add_roof_to_project(project, building_area_key, new_roof)` | Add a roof to a building area |
| `update_roof_in_project(project, roof_assembly_type, updates)` | Update an existing roof |
| `remove_roof_from_project(project, roof_assembly_type)` | Remove a roof |
| `add_ag_wall_to_project(project, building_area_key, new_ag_wall)` | Add an above-grade wall to a building area |
| `update_ag_wall_in_project(project, ag_wall_assembly_type, updates)` | Update an existing above-grade wall |
| `remove_ag_wall_from_project(project, ag_wall_assembly_type)` | Remove an above-grade wall |
| `add_bg_wall_to_project(project, building_area_key, new_bg_wall)` | Add a below-grade wall to a building area |
| `update_bg_wall_in_project(project, bg_wall_assembly_type, updates)` | Update an existing below-grade wall |
| `remove_bg_wall_from_project(project, bg_wall_assembly_type)` | Remove a below-grade wall |
| `add_floor_to_project(project, building_area_key, new_floor)` | Add a floor to a building area |
| `update_floor_in_project(project, floor_assembly_type, updates)` | Update an existing floor |
| `remove_floor_from_project(project, floor_assembly_type)` | Remove a floor |
| `add_window_to_project(project, building_area_key, new_window, wall=None)` | Add a window to a wall |
| `update_window_in_project(project, window_assembly_type, updates)` | Update an existing window |
| `remove_window_from_project(project, window_assembly_type)` | Remove a window |
| `add_door_to_project(project, building_area_key, new_door, wall=None)` | Add a door to a wall |
| `update_door_in_project(project, door_assembly_type, updates)` | Update an existing door |
| `remove_door_from_project(project, door_assembly_type)` | Remove a door |
| `add_skylight_to_project(project, building_area_key, new_skylight, roof=None)` | Add a skylight to a roof |
| `update_skylight_in_project(project, skylight_assembly_type, updates)` | Update an existing skylight |
| `remove_skylight_from_project(project, skylight_assembly_type)` | Remove a skylight |
| `add_thermal_bridge_to_project(project, building_area_key, ag_wall, ...)` | Add a thermal bridge to an above-grade wall |

## Adding roofs, walls, and floors

The templates start blank: no name, no area, no insulation and no U-factor.
Each has a construction type (`roofType`, `wallType` or `floorType`, for
example `WOOD_FRAME_16_AG_WALL` and `ABOVE_DECK_ROOF`); change it to the
project's. Set the type, area and
R-values, then let `client.update_uvalues(project)` calculate the U-factors.
It raises a `ValueError` for a wall, roof or floor with no type, a
below-grade wall with a `wallHeight` of 0, and a slab-on-grade floor with no
`insulationPosition`. See
[Project Defaults](../defaults.md#envelope) for the starting values.

```python
from comcheck_api.defaults import (
    get_default_roof_template,
    get_default_ag_wall_template,
    get_default_floor_template,
)
from comcheck_api.types import (
    FloorTypeOptions,
    OrientationOptions,
    RoofTypeOptions,
    WallTypeOptions,
)

area_key = project.lighting.wholeBldgUse[0].key

roof = get_default_roof_template()
roof.assemblyType = "Main Roof"  # stored as "Roof:Main Roof"
roof.roofType = RoofTypeOptions.ABOVE_DECK_ROOF
roof.grossArea = 10000.0  # ft2
roof.continuousRValue = 30.0
project = env_ops.add_roof_to_project(project, area_key, roof)

wall = get_default_ag_wall_template()
wall.assemblyType = "North Wall"  # stored as "Ext Wall:North Wall"
wall.wallType = WallTypeOptions.METAL_FRAME_16_AG_WALL
wall.orientation = OrientationOptions.NORTH
wall.grossArea = 2400.0  # ft2, including windows and doors
wall.cavityRValue = 13.0
wall.continuousRValue = 7.5
project = env_ops.add_ag_wall_to_project(project, area_key, wall)

floor = get_default_floor_template()
# no assemblyType: the name is generated, e.g. "Floor:Floor 1"
floor.floorType = FloorTypeOptions.UNHEATED_SLAB_ON_GRADE
floor.grossArea = 400.0  # slab perimeter in ft
project = env_ops.add_floor_to_project(project, area_key, floor)

project = client.update_uvalues(project)
```

`add_bg_wall_to_project` works the same way with
`get_default_bg_wall_template()`. The template's `wallHeight` (total wall
height) and `wallHeightBelowGrade` are 0, so set them before calling
`update_uvalues`, which raises `ValueError` for a below-grade wall whose
`wallHeight` is 0.

## Adding windows, doors, and skylights

Pass the parent component from the project as `wall=` or `roof=`:

```python
from comcheck_api.defaults import (
    get_default_window_template,
    get_default_door_template,
    get_default_skylight_template,
)
from comcheck_api.types import FenestrationFrameTypeOptions, OrientationOptions

north_wall = next(
    w for w in project.envelope.agWall if w.assemblyType == "Ext Wall:North Wall"
)
main_roof = next(
    r for r in project.envelope.roof if r.assemblyType == "Roof:Main Roof"
)

window = get_default_window_template()
window.assemblyType = "North Window"  # stored as "Window:North Window"
window.frameType = FenestrationFrameTypeOptions.METAL_W_THERMAL_BREAK
window.orientation = OrientationOptions.NORTH
window.grossArea = 480.0  # ft2
window.propUValue = 0.36  # the product's rated values
window.propShgc = 0.36
window.propVt = 0.5
project = env_ops.add_window_to_project(project, area_key, window, wall=north_wall)

door = get_default_door_template()
project = env_ops.add_door_to_project(project, area_key, door, wall=north_wall)

skylight = get_default_skylight_template()
project = env_ops.add_skylight_to_project(project, area_key, skylight, roof=main_roof)
```

The window template starts as a non-operable window
(`windowOpenType` `NON_OPERABLE_WINDOW`) with a `METAL` frame, and the
skylight template as a curbed skylight (`CURB_SKYLIGHT`) with a `METAL`
frame; change them to match the product.

Raises `ValueError` if the parent is missing in a non-alteration project, if
its `bldgUseKey` doesn't match `building_area_key`, or if a window's
`windowOpenType` is `None`. `update_window_in_project` also rejects a
`windowOpenType` of `None`.

## Adding a thermal bridge

`add_thermal_bridge_to_project` takes the thermal bridge inputs as keyword
arguments instead of a model:

```python
from comcheck_api.types import ThermalBridgeTypeOptions

project = env_ops.add_thermal_bridge_to_project(
    project,
    area_key,
    north_wall,
    thermal_bridge_type=ThermalBridgeTypeOptions.THERMAL_BRIDGE_OTHER,
    psi_factor=0.2,
    thermal_bridge_length=100.0,
)
```

| Argument | Default |
|---|---|
| `thermal_bridge_type` | `ThermalBridgeTypeOptions.THERMAL_BRIDGE_OTHER` |
| `thermal_bridge_category` | `ThermalBridgeCategoryOptions.THERMAL_BRIDGE_UNCATEGORIZED` |
| `thermal_bridge_compliance_type` | `ThermalBridgeComplianceTypeOptions.THERMAL_BRIDGE_NON_PRESCRIPTIVE` |
| `psi_factor`, `chi_factor`, `thermal_bridge_length` | `0.0` |
| `number_of_points` | `0` |

Raises `ValueError` if the wall isn't in the project or its `bldgUseKey`
doesn't match `building_area_key`.

## Updating components

Pass only the fields you want to change. Fields you don't pass keep their
values:

```python
project = env_ops.update_roof_in_project(
    project, "Roof:Main Roof", {"grossArea": 8000.0}
)
project = env_ops.update_window_in_project(
    project, "Window:North Window", {"grossArea": 250.0}
)
```

Updates raise `ValueError` if no component with that `assemblyType` is
found, or if `updates` sets `bldgUseKey` to a key that matches no building
area.

## Removing components

```python
project = env_ops.remove_window_from_project(project, "Window:North Window")
project = env_ops.remove_ag_wall_from_project(project, "Ext Wall:North Wall")
```

Removing a wall or roof also removes the windows, doors, skylights, and
thermal bridges on it. Removes raise `ValueError` if no component with that
`assemblyType` is found.

## Calculating U-values (API)

`COMcheckClient.update_uvalues` sends the project `location` and the envelope
assembly lists (`agWall`, `bgWall`, `roof`, `floor`, `door`, `window`,
`skylight`) to the COMcheck Web API's bulk U-value endpoint as
`{"location": ..., "agWall": [...], "roof": [...], ...}`. The location is required because the
required U-values depend on the climate zone, so set `project.location`
(`state`, `city`, `climateZone`) first. It writes the calculated U-values back onto the matching `agWall`, `bgWall`,
`roof`, and `floor` components (matched by `assemblyType`). It updates the
project in place and returns it:

```python
project = client.update_uvalues(project)
print(project.envelope.agWall[0].propUValue)
```

See `examples/project_operations/envelope_operations.py` for a full walkthrough.

## Related

- [Types Guide — Envelope Components](../../types-guide.md#envelope-components) — `Roof`, `AgWall`, `BgWall`, `Floor`, `Window`, `Door`, `Skylight`, `ThermalBridge`
- [Building Area](building-area.md) — add the parent building area first
- [Project Defaults](../defaults.md) — default templates for every envelope component
- [COMcheckClient — Envelope](../client.md#envelope) — `update_uvalues`
