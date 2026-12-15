# Renewable Energy Operations

Renewable energy is managed at the **project level** through the
`ComBuilding.renewable` singleton. The `Renewable` object carries:

- `renewableException` — the user's exception selection
- Sizing scalars — `numberOfFloors`, `largestThreeFloorArea`, `roofAreaForRenewable`,
  `requiredCapacity`, `proposedCapacity`
- `renewableSystem[]` — list of on-site renewable systems
- Off-site fields — `requiredOffsiteRenewableEnergy`, `proposedOffsiteRenewableEnergy`,
  and `offsiteRenewableProcurement[]`

```python
from comcheck_api import project_renewable_operations as rn_ops
```

## Key concepts

- **Exception and systems coexist.** Setting a renewable exception does **not**
  preclude adding on-site renewable systems, and vice versa — the two can
  coexist on the same project.
- **Off-site procurement confirmation.** Off-site renewable procurement is
  **not** always present. Before adding any `offsiteRenewableProcurement[]`
  entry, confirm with the user that the project actually uses off-site
  procurement.
- **`description` must be unique** within `renewable.renewableSystem[]` and
  `renewable.offsiteRenewableProcurement[]`. It is the identifier used by
  update and remove operations. Adding or renaming to a value already in use
  raises `ValueError`. The templates are named `"Renewable System"` and
  `"Offsite Procurement"`, so give each item its own name; adding a template
  twice unchanged raises. If the value is empty, a unique one is generated
  with the same prefix.

## Energy codes

!!! warning "Renewables are only supported by some energy codes"
    Renewable inputs are only supported by IECC 2024 (including Appendix C/F),
    ASHRAE 90.1-2022, and any code based on them. Earlier codes don't support
    renewables, and their renewable-capacity results aren't meaningful.

These operations don't check `control.code`. The package also doesn't clear
renewable inputs when you change the energy code. If you switch a project to a
code that doesn't support renewables, remove its renewable systems, off-site
procurement, and exception yourself.

## Operations

| Function | Description |
|---|---|
| `set_renewable_exception_in_project(project, renewable_exception)` | Set the renewable exception (rejects `NoneType_None`) |
| `update_renewable_in_project(project, updates)` | Update scalar fields on the renewable singleton |
| `add_renewable_system_to_project(project, new_renewable_system)` | Add a new on-site renewable system |
| `update_renewable_system_in_project(project, renewable_system_description, updates)` | Update an existing renewable system |
| `remove_renewable_system_from_project(project, renewable_system_description)` | Remove a renewable system |
| `get_renewable_system_keys_from_project(project)` | List all renewable systems in the project |
| `add_offsite_renewable_procurement_to_project(project, new_procurement)` | Add a new offsite renewable procurement |
| `update_offsite_renewable_procurement_in_project(project, procurement_description, updates)` | Update an existing offsite renewable procurement |
| `remove_offsite_renewable_procurement_from_project(project, procurement_description)` | Remove an offsite renewable procurement |
| `get_offsite_renewable_procurement_keys_from_project(project)` | List all offsite renewable procurements |

## Setting the renewable exception

```python
from comcheck_api.types import RenewableExceptionOptions

project = rn_ops.set_renewable_exception_in_project(
    project, RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD
)
```

`NoneType_None` is rejected with a `ValueError`. A raw string raises a
`TypeError` — always use the enum.

The renewable capacity depends on the exception, so after changing it call
the renewable-capacity API. `COMcheckClient.set_renewable_exception` does
both: it sets the exception, calls `renewable_capacity`, and updates the
project in place (only if the API call succeeds):

```python
project = client.set_renewable_exception(
    project, RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD
)
print(project.renewable.requiredCapacity, project.renewable.proposedCapacity)
```

## Adding an on-site renewable system

```python
from comcheck_api.defaults import get_default_renewable_system_template
from comcheck_api.types import (
    RenewableSystemTypeOptions,
    RenewableSystemCapacityUnitOptions,
)

renewable_system = get_default_renewable_system_template()
renewable_system.description = "Rooftop Solar"
renewable_system.renewableSystemType = RenewableSystemTypeOptions.RENEWABLE_SYSTEM_TYPE_SOLAR
renewable_system.renewableSystemCapacity = 50000.0
renewable_system.renewableSystemCapacityUnit = RenewableSystemCapacityUnitOptions.RENEWABLE_SYSTEM_UNIT_WATT

project = rn_ops.add_renewable_system_to_project(project, renewable_system)
```

## Updating a renewable system

Pass only the fields you want to change — unchanged fields are preserved:

```python
project = rn_ops.update_renewable_system_in_project(
    project,
    "Rooftop Solar",
    {"renewableSystemCapacity": 75000.0},
)
```

## Adding offsite renewable procurement

!!! note
    Off-site renewable procurement is **not** always present. Confirm with the
    user that the project actually uses off-site procurement before calling
    this function.

```python
from comcheck_api.defaults import get_default_offsite_renewable_procurement_template
from comcheck_api.types import OffsiteRenewableProcurementType

offsite_procurement = get_default_offsite_renewable_procurement_template()
offsite_procurement.description = "Wind PPA"
offsite_procurement.offsiteRenewableProcurementType = OffsiteRenewableProcurementType.OFFSITE_RENEWABLE_PROCUREMENT_PHYSICAL_AGREEMENT
offsite_procurement.offsiteRenewableEnergy = 100000.0  # kWh

project = rn_ops.add_offsite_renewable_procurement_to_project(project, offsite_procurement)
```

## Updating scalar fields

Only user-writable scalar fields may be updated via
`update_renewable_in_project`: `numberOfFloors` and, when the project has
more than 3 floors, `largestThreeFloorArea`. Engine-calculated fields
(`requiredCapacity`, `proposedCapacity`, `requiredOffsiteRenewableEnergy`,
`proposedOffsiteRenewableEnergy`), the API-calculated `roofAreaForRenewable`,
and list fields (`renewableSystem`, `offsiteRenewableProcurement`) are
rejected with a `ValueError`:

```python
project = rn_ops.update_renewable_in_project(project, {"numberOfFloors": 2})
```

### Largest three floor area

How `largestThreeFloorArea` is set depends on `numberOfFloors`:

- **3 floors or fewer**: it is the total building area floor area (the sum of
  `lighting.wholeBldgUse[].floorArea`), calculated by `area_for_renewable`.
  Setting it through `update_renewable_in_project` raises a `ValueError`.
- **More than 3 floors**: you provide it. It can't exceed the total building
  area floor area, or `update_renewable_in_project` raises a `ValueError`.
  The check also runs when you raise `numberOfFloors` above 3 with a stored
  value already in place.

```python
project = rn_ops.update_renewable_in_project(
    project, {"numberOfFloors": 5, "largestThreeFloorArea": 30000.0}
)
```

## Removing renewable systems and procurements

```python
project = rn_ops.remove_renewable_system_from_project(project, "Rooftop Solar")
project = rn_ops.remove_offsite_renewable_procurement_from_project(project, "Wind PPA")
```

## Listing renewable systems and procurements

```python
renewable_systems = rn_ops.get_renewable_system_keys_from_project(project)
# [{"description": "Rooftop Solar", "renewableSystemType": "RENEWABLE_SYSTEM_TYPE_SOLAR", ...}]

offsite_procurements = rn_ops.get_offsite_renewable_procurement_keys_from_project(project)
# [{"description": "Wind PPA", "offsiteRenewableProcurementType": "...", ...}]
```

## Renewable calculations (API)

Two `COMcheckClient` methods call the COMcheck Web API to calculate renewable
values from the full project. Neither one depends on the energy code being
in the request path. The server reads `control.code` from the project.

### Renewable areas

`area_for_renewable` calculates `largestThreeFloorArea` and
`roofAreaForRenewable` from the project's envelope and geometry, writes them
onto `project.renewable`, and returns the same project. It follows the same
pattern as `update_uvalues`:

```python
project = client.area_for_renewable(project)
print(project.renewable.largestThreeFloorArea, project.renewable.roofAreaForRenewable)
```

### Renewable capacity

`renewable_capacity` calculates the required vs. proposed renewable capacity
and off-site renewable energy, writes them onto `project.renewable`, and
returns the same project:

```python
project = client.renewable_capacity(project)
```

| API value | Written to `project.renewable` |
| --- | --- |
| `requiredRenewableCapacity` | `requiredCapacity` |
| `proposedRenewableCapacity` | `proposedCapacity` |
| `requiredOffsiteRenewableProcurementEnergy` | `requiredOffsiteRenewableEnergy` |
| `proposedOffsiteRenewableProcurementEnergy` | `proposedOffsiteRenewableEnergy` |

Any value the engine does not produce is set to `None`. The endpoint also
returns a `renewableComplianceStatus`, but the project model has no field for
it, so it is not written back.

See `examples/project_operations/renewable_operations.py` and
`examples/client/renewable.py` for full walkthroughs.

## Related

- [Types Guide — Renewable](../../types-guide.md#renewable) — `Renewable`, `RenewableSystem`, `OffsiteRenewableProcurement`
- [Credits](credits.md) — on-site renewable energy credits
- [Project Defaults](../defaults.md) — `get_default_renewable_system_template`, `get_default_offsite_renewable_procurement_template`
- [COMcheckClient — Renewable Energy](../client.md#renewable-energy) — `area_for_renewable`, `renewable_capacity`, `set_renewable_exception`
