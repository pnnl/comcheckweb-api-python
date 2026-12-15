# Project Defaults

Functions that return deep copies of pre-configured default templates for
projects and building components. Each call returns a new copy, so customize
it freely and pass it to the matching `add_*` operation.

## What the templates are for

A template holds **starting values** for a component. It is not a finished
component: most type fields start as "unknown" or "unspecified" and most
numbers as 0 or `None`, and you are expected to replace them with the
project's values.

Work in this order:

1. Set `description` (or the component's identifier).
2. Set the **type fields** — equipment type, fuel, plant type, compliance
   method.
3. Set the **fields that depend on them** (see the tables below). **Nothing
   changes automatically** when you set a type, so a value you leave at its
   default keeps that default even when it no longer fits the type you chose.
4. Set the sizes, capacities and efficiencies of the actual equipment.
   Proposed efficiencies must be the installed equipment's ratings.

```python
from comcheck_api import project_envelope_operations
from comcheck_api.defaults import get_default_roof_template
from comcheck_api.types import RoofTypeOptions

roof = get_default_roof_template()
roof.roofType = RoofTypeOptions.ABOVE_DECK_ROOF
roof.grossArea = 8000.0
roof.continuousRValue = 30.0
project = project_envelope_operations.add_roof_to_project(
    project, building_area_key=area_key, new_roof=roof
)
```

## Project

::: comcheck_api.defaults.get_default_project_template
    options:
      heading_level: 3

## Building Area

Pass to `add_building_area_to_project`. Each call gets a fresh `key` and a unique `areaDescription`.

Set `wholeBldgType` and `floorArea` (ft²). Leave `powerDensity` at 0: the
backend gives the lighting power density (W/ft²) from the building type and
the energy code, so you don't need to set it.

See [Building Area operations](operations/building-area.md).

::: comcheck_api.defaults.get_default_building_area_template
    options:
      heading_level: 3

## Envelope

Pass to the matching `add_*_to_project` function in `project_envelope_operations`. `add_thermal_bridge_to_project` is the exception: it takes the thermal bridge values as arguments (`psi_factor`, `thermal_bridge_length`, ...) rather than a `ThermalBridge`. The thermal bridge template lists those fields, all unset.

See [Envelope operations](operations/envelope.md).

The envelope templates start **blank**, apart from a construction type:

- Almost every field is `None`, including the area and R-values, with an
  unspecified orientation.
- Each template starts with the most common construction type in
  submitted projects:

  | Template | Type |
  |---|---|
  | Roof | `ABOVE_DECK_ROOF` |
  | Above-grade wall | `WOOD_FRAME_16_AG_WALL` |
  | Below-grade wall | `CONCRETE_BG_WALL`, with `concreteDensity` 95 (medium weight) and `concreteThickness` 6 |
  | Floor | `UNHEATED_SLAB_ON_GRADE`, with `insulationPosition` `NO_INSULATION` |
  | Door | `INSUL_METAL_DOOR` |
  | Window | `METAL` frame, `windowOpenType` `NON_OPERABLE_WINDOW` |
  | Skylight | `METAL` frame, `curbType` `CURB_SKYLIGHT` |

  Change it to the project's type. With no insulation entered, the
  calculated U-factors are those of uninsulated assemblies. The window and
  skylight templates have no glazing type: their U-factor, SHGC and VT are
  the product's ratings, which you enter. VT must be greater than 0.
- No name: `assemblyType` is `""`, so each `add_*_to_project` call
  generates a unique one (`"Roof:Roof 1"`, `"Roof:Roof 2"`, …). Set a name
  yourself, with or without the category in front; see
  [Naming components](operations/envelope.md#naming-components-assemblytype).
- No building area: `bldgUseKey` is `""`, and the `add_*_to_project`
  operations set it to the building area you pass.
- The basement wall's `grossArea`, `wallHeight` and `wallHeightBelowGrade`
  are 0 rather than `None`, because the model requires numbers for them. The
  window and skylight templates use 0 for areas and R-values.
- No U-factor, SHGC or VT: `propUValue`, `effectiveUFactor`, `propShgc`,
  `propVt`, `preAltPropUval` and `preAltPropShgc` are `None`, as are the
  thermal bridge's `psiFactor` and `chiFactor`. A 0 would describe a perfect
  assembly and pass compliance, so these stay unset until you enter or
  calculate them.
- No exemption or allowance claimed.

Set the project's values before checking compliance.
`client.update_uvalues(project)` raises a `ValueError`, without calling the
API, when the engine would return no U-factor or a U-factor of 0:

- an above-grade wall, below-grade wall, roof or floor with no type;
- a below-grade wall with a `wallHeight` of 0 (the template's value, so set
  it);
- a slab-on-grade floor with no `insulationPosition` (use `NO_INSULATION` for
  an uninsulated slab).

It doesn't calculate U-factors for the "other" types (`OTHER_AG_WALL`,
`OTHER_BG_WALL`, `OTHER_ROOF`, `OTHER_FLOOR`): enter `propUValue` for those
yourself.

### Fields that depend on each other

| Component | When you set… | Also set or check |
|---|---|---|
| Project | `control.code` | For IECC-based codes, including state codes based on IECC such as `CEZ_VT` and `CEZ_FL`, set `envelope.airBarrierComplianceType` to how the air barrier is verified: `AIR_BARRIER_OPTION_MATERIAL_PERM`, `AIR_BARRIER_OPTION_ASSEMBLY_PERM` or `AIR_BARRIER_OPTION_LEAKAGE_TEST`. The template's is `AIR_BARRIER_OPTION_UNKNOWN`. COMcheck Web doesn't ask for it in climate zone 2B, for North Carolina or Denver IECC 2021, or for 90.1 codes. Under IECC 2024 the engine doesn't evaluate the envelope without it: `check_UA_compliance` returns an empty envelope result. `check_UA_compliance` and `generate_report` emit a `UserWarning` while it's unset for these codes. |
| Project | `control.code`, `projectType` | For codes based on 90.1-2013 (90.1-2013 to 2022 and state codes based on them, such as `CEZ_MN`), the envelope result of a new construction or addition (unless `control.complianceMode` is `PRESCRIPTIVE`) comes from the envelope simulation, not from the report or compliance check. Run it yourself before `client.generate_report`: `session_id = client.start_run_simulation(project)`, then `result = client.wait_for_simulation_result(session_id)` (a few minutes), and copy `performanceRating` and `energyCreditPerformanceRating` from `result` onto the project. It returns the result for a project that doesn't comply too, and raises `COMCheckSimulationError` on an error; see [Outcomes](simulation.md#outcomes). `"SUCCESS"` doesn't mean the envelope complies: a negative rating means it costs more to run than the baseline. A rating of 0 is a real result: shortfalls under 0.5% are given as 0. The template's are `None`; without them the report shows "Envelope TBD: Compliance results are out of date", and `generate_report` emits a `UserWarning`. The envelope performance energy credits (90.1-2022, IECC 2024 and Vermont 2024) also come from the simulation, from `energyCreditPerformanceRating`; for IECC 2024-based codes that's the only rating it calculates. Other IECC codes don't use it: their envelope result is calculated from the U-factors. See [When to run the simulation](simulation.md#when-to-run-the-simulation). See `examples/client/simulation.py`. |
| Wall, roof, floor | The type (`wallType`, `roofType`, `floorType`) or the R-values | `propUValue` (and `effectiveUFactor` for above-grade walls) are calculated from them — call `client.update_uvalues(project)` after changing them instead of entering a U-factor. |
| Floor | `floorType` | For slab-on-grade floors, `grossArea` is the **slab perimeter in ft**, `propUValue` is an F-factor, and `insulationPosition` is required (`NO_INSULATION` for an uninsulated slab; without it the engine calculates an F-factor of 0); `depthOfInsulation` is a code (1–4 = ft of perimeter insulation, 93–99 = fully insulated). |
| Below-grade wall | `wallType` | `wallHeight` and `wallHeightBelowGrade` (ft, both required), and for concrete or masonry walls `concreteDensity` (lb/ft³: 85, 95, 115, 135 or 144) and `concreteThickness` (in., 3–12). The template starts at 95 and 6. `wallHeight` starts at 0, and with a height of 0 the engine calculates a U-factor of 0, so `update_uvalues` raises until you set it. |
| Roof | `highAlbedoRoofReqType` | The template leaves it `None`. Choosing a cool-roof requirement needs `solarReflectance`, `solarReflectanceIndex` or `thermalEmittance`; choosing an exemption claims it — only do so if the roof qualifies. |
| Window, door, skylight | `frameType`, `glazingType`, `doorType` | `propUValue`, `propShgc` and `propVt` are the product's rated values — enter them from the product data (NFRC). They start as `None`. |

### Units

| Component | Field | Unit |
|---|---|---|
| All assemblies | `grossArea` | ft² (slab perimeter in ft for slab-on-grade floors; walls include their windows and doors) |
| Wall, roof, floor | `cavityRValue`, `continuousRValue` | h·ft²·°F/Btu |
| All assemblies | `propUValue`, `effectiveUFactor` | Btu/(h·ft²·°F) (F-factor in Btu/(h·ft·°F) for slabs) |
| Window, skylight | `propShgc`, `propVt` | Fraction (0–1) |
| Window | `propProjectionFactor` | Overhang depth ÷ window height |
| Below-grade wall | `wallHeight`, `wallHeightBelowGrade` | ft |
| Thermal bridge | `psiFactor` / `chiFactor`, `thermalBridgeLength` | Btu/(h·ft·°F) / Btu/(h·°F), ft |

::: comcheck_api.defaults.get_default_roof_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_ag_wall_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_bg_wall_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_floor_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_window_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_door_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_skylight_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_thermal_bridge_template
    options:
      heading_level: 3

## Interior Lighting

Pass the interior space to `add_interior_space_to_project`. Fixtures go in `interiorLightingSpace.fixture[]` or through `update_fixtures_in_interior_space`; the same fixture template is used for [exterior lighting](#exterior-lighting).

See [Interior Lighting operations](operations/interior-lighting.md).

### Fields that depend on each other

| Component | When you set… | Also set or check |
|---|---|---|
| Interior space | `activityType` | `floorArea` (ft², at least 1). The space's lighting power density and internal load follow from the type: `powerDensity` and `internalLoad` are calculated from it, and the engine works out the allowance from the type and area (`client.calculate_interior_space_allowed_wattage`). Leave them unset. |
| Interior space | `project.control.code` | `ceilingHeight` (ft) — only some codes use it; leave it at 0 otherwise. The space types offered also depend on the code. |
| Fixture | `fixtureType` | Must be unique within the lighting space: fixtures are matched by it, so two fixtures left at the template's "Fixture" replace each other. Then set `fixtureWattage` (W per fixture) and `quantity`. |

The template's `activityType` (bank activity) is a placeholder, not a
suggestion — always set it.

### Units

| Component | Field | Unit |
|---|---|---|
| Interior space | `floorArea`, `allowanceFloorArea` | ft² |
| Interior space | `ceilingHeight`, `rcrPerimeter`, `rcrFloorToWorkplaneHeight`, `rcrWorkplaneToLuminaireHeight` | ft |
| Interior space | `powerDensity` | W/ft² (calculated) |
| Fixture | `fixtureWattage` | W per fixture |
| Lighting space | `preAltTotalWattage`, `postAltTotalWattage` | W |

::: comcheck_api.defaults.get_default_interior_space_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_fixture_template
    options:
      heading_level: 3

## Exterior Lighting

Pass to `add_exterior_area_to_project`. Use `get_default_fixture_template` (above) for its fixtures.

See [Exterior Lighting operations](operations/exterior-lighting.md).

### Fields that depend on each other

| Component | When you set… | Also set or check |
|---|---|---|
| Project | — | `lighting.exteriorLightingZoneType` with `set_exterior_lighting_zone_type_in_project` (a warning is raised while it's unspecified). The allowances depend on the zone. |
| Exterior area | `exteriorType` | `useQuantity`, in that type's unit — e.g. ft² for a parking area, ft of door width for a main entry, machines for an ATM. Set `isTradable` to whether that type is tradable; the template's is `True`, which is right for its parking area. Compliance checks and the report use the right value for the type whatever you set, but COMcheck Web's exterior lighting page splits its tradable and non-tradable totals by the saved value. Don't fill in `quantityUnits`: the backend works it out from `exteriorType`. `powerDensity` (the allowance per unit) is calculated from the type, code and zone — leave it at 0. |
| Fixture | `fixtureType` | Unique within the area; then `fixtureWattage` (W per fixture) and `quantity`. |

!!! note
    An exterior-use API call that returns `isTradable` and `quantityUnits`
    for each exterior type is planned but not released yet. Until then, set
    `isTradable` yourself. Don't save `None`: COMcheck Web can't open a
    project whose `isTradable` is null.

!!! note
    There is no API call for exterior allowed wattage yet; one is planned.
    For now, the exterior lighting allowance and compliance are shown only in
    COMcheck Web and in the report (`client.generate_report`).

### Units

| Component | Field | Unit |
|---|---|---|
| Exterior area | `useQuantity` | The type's unit (ft², ft of door width, …) |
| Exterior area | `powerDensity` | W per unit (calculated) |
| Fixture | `fixtureWattage` | W per fixture |

::: comcheck_api.defaults.get_default_exterior_area_template
    options:
      heading_level: 3

## Mechanical

Pass to `add_hvac_system_to_project`, `add_fan_system_to_project`, `add_fan_to_fan_system`, `add_hvac_plant_to_project`, and `add_water_heater_to_project`. Give each one a unique `description` — mechanical components are identified by it.

See [Mechanical operations](operations/mechanical.md).

### Fields that depend on each other

Set the type field, then check every field in its row. Units in particular
change with the type, so a default number can silently mean something else.

| Component | When you set… | Also set or check |
|---|---|---|
| HVAC system | `coolingEquipment` | `condenser`, `coolingEquipCapacity` (kBtu/h by default, tons for some system types), `propCoolingEquipEfficiency`, and `propCoolingEquipEfficiencyPartial` (part-load efficiency) when the equipment has one. For a heat pump, also `heatPump`. For packaged terminal units, also set the zoning fields (`zone`, …). Check which efficiencies apply with `client.calculate_hvac_system_efficiency`: a `partLoadEfficiencyUnits` (e.g. IEER) means the part-load efficiency is checked, against `minPartLoadEfficiency`, so it must be greater than 0. The template's is 0. For some equipment, such as a rooftop unit under 90.1-2022, it's the only cooling efficiency checked. |
| HVAC system | `heatingEquipment` | `fuel`, `heatingEquipCapacity` (kBtu/h), `propHeatingEquipEfficiency`. For a heat pump, also `heatPump`. |
| HVAC system | `economizer` | `economizerException` when there is no economizer. Whether one is required depends on capacity and climate — check with `client.validate_hvac_system_economizer`. |
| Fan system | `complyMethod` | Nameplate HP method: each fan's `nameplateHp` (HP, the motor's rated HP from its nameplate). Brake HP method: also each fan's `designBrakeHp` (bhp at design conditions). `brakeHp` (maximum bhp) and `maxNameplateHp` (largest motor allowed) are calculated from `designBrakeHp` — don't enter them. `client.update_project` fills them in when it saves the project, and `client.update_fan_maximum_allowable_hp` does it without saving. The compliance check and report don't calculate them: a fan without them fails ("Nameplate HP is greater than max nameplate hp"). They're only used by this method, and only this method takes pressure drop credits (`hasPressureDropCredits`). |
| Fan | `fanType`, `fanVolumeType` | `volume` (cfm), `nameplateHp` (HP), and `fanEfficiency` (the fan's FEI — the template's 0 fails the fan efficiency check, e.g. "Fan energy index must be 1.00 or higher"). |
| Pressure drop credit | `type` | `cfm` (cfm; the credit is 0 without it). `designCredit` is filled in for types with a fixed value, and is 0.0 for the others. Some types need one more input, listed in `PRESSURE_DROP_CREDIT_INPUTS`: `designCredit` (the device's pressure drop) for exhaust treatment, evaporative coolers, biosafety cabinets, MERV 16+ and gas-phase filters; `verticalDuctLength` for high-rise laboratory exhaust; `recoveryEffectiveness` for heat recovery devices. If it isn't set, it's 0.0 and a `UserWarning` says so. |
| Plant | `plantType` | Set `systemType` to the same value. Heating plant: `heatingPlant`, `boilerFuel`, `boilerDraftType`, `heatingPlantCapacity` (kBtu/h), `propHeatingPlantEfficiency`. Cooling plant: `coolingPlant`, `chiller`, `condenser`, `heatRejection`, `coolingPlantCapacity` (**tons**, not kBtu/h), `propCoolingPlantEfficiency`. The template is a heating plant; its heating fields stay set if you switch the type. |
| Water heater | `fuelType` | `inputRating` — **kBtu/h for gas or oil, kW for electric**; the template's 75 would mean 75 kW for an electric heater. `propSwhEquipEfficiency` — standby loss for electric, % Et otherwise. |
| Water heater | `swhSystemType` | `storageCapacity` (gallons; small for instantaneous heaters), `swhSystemSubType`. |
| Water heater | `poolSystem` | `heatPumpPoolHeater` (only used for pool systems). |

`client.calculate_hvac_system_efficiency`, `calculate_plant_efficiency` and
`calculate_water_heater_efficiency` return the required efficiency **and its
units** for the type you set, which tells you what `prop…Efficiency` should be
measured in.

### Units

| Component | Field | Unit |
|---|---|---|
| HVAC system | `coolingEquipCapacity` | kBtu/h (tons for some system types) |
| HVAC system | `heatingEquipCapacity` | kBtu/h |
| HVAC system | `propCoolingEquipEfficiency`, `propCoolingEquipEfficiencyPartial`, `propHeatingEquipEfficiency` | Depends on the equipment (e.g. SEER, IEER, % Et, % AFUE, COP) — see the `…EfficiencyUnits` returned by `calculate_hvac_system_efficiency` |
| HVAC system | `supplyFanHp`, `returnFanHp`, `totalFanHp`, `supplyStaticPressure` | Deprecated — leave at 0 |
| Fan | `volume` | cfm |
| Fan | `nameplateHp` (motor nameplate HP), `designBrakeHp` (bhp at design conditions), `brakeHp` (maximum bhp, brake HP method, calculated), `maxNameplateHp` (max motor nameplate HP, calculated) | HP |
| Fan | `fanEfficiency` | FEI in current codes (FEG in older ones such as IECC 2015) — a ratio, not % |
| Fan | `totalFanEfficiency`, `fanDesignEfficiency` | % |
| Pressure drop credit | `cfm` | cfm |
| Pressure drop credit | `designCredit` | in. w.c. (the device's pressure drop) |
| Pressure drop credit | `verticalDuctLength` | ft |
| Pressure drop credit | `recoveryEffectiveness` | Fraction (0–1) |
| Plant | `heatingPlantCapacity` | kBtu/h |
| Plant | `coolingPlantCapacity` | tons |
| Plant | `propHeatingPlantEfficiency`, `propCoolingPlantEfficiency`, `propCoolingPlantEfficiencyPartial` | Depends on the plant — see `calculate_plant_efficiency` |
| Plant | `leavingChilledWaterTemperature`, `enteringCondenserWaterTemperature`, `evaporatorLeavingTemperature`, `condenserLeavingTemperature` | °F (calculated by the engine) |
| Plant | `condenserFlowRate` | gpm/ton (calculated by the engine) |
| Water heater | `inputRating` | kBtu/h for gas or oil, kW for electric |
| Water heater | `storageCapacity` | gallons |
| Water heater | `propSwhEquipEfficiency` | Standby loss for electric, % Et otherwise |

::: comcheck_api.defaults.get_default_hvac_system_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_fan_system_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_fan_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_hvac_plant_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_water_heater_template
    options:
      heading_level: 3

## Credits

There is no credit template — build an `EfficiencyPackage` with the credit `type` directly and pass it to `add_energy_credit_to_project`.

See [Credits operations](operations/credits.md).

## Renewable Energy

Pass to `add_renewable_system_to_project` and `add_offsite_renewable_procurement_to_project`.

See [Renewable Energy operations](operations/renewable-energy.md).

| Field | Unit |
|---|---|
| `renewableSystemCapacity` | Set by `renewableSystemCapacityUnit`: W (the template) or Btu/h |
| `offsiteRenewableEnergy` | kWh per year |
| `Renewable.largestThreeFloorArea`, `roofAreaForRenewable` | ft² |
| `Renewable.requiredCapacity`, `proposedCapacity` | W (calculated) |
| `Renewable.requiredOffsiteRenewableEnergy`, `proposedOffsiteRenewableEnergy` | kWh (calculated) |

The capacity and off-site energy start at 0 — enter the project's values.

::: comcheck_api.defaults.get_default_renewable_system_template
    options:
      heading_level: 3

::: comcheck_api.defaults.get_default_offsite_renewable_procurement_template
    options:
      heading_level: 3
