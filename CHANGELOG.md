# Changelog

All notable changes to this project are documented in this file.

## [3.0.0] - 2026-12-15

### Changed (breaking)
- The COMcheck Web API requires comcheck-api 3.0.0 or later. Requests from older versions that send `x-client-version` (2.0.0 and later) are rejected with HTTP 400 (`_tag` `OUTDATED_CLIENT`, raised as `COMCheckHTTPError`) asking you to upgrade: `pip install --upgrade comcheck-api`
- `ServiceWaterHeatingSystem.heatPumpPoolHeater` and `FanSystem.hasPressureDropCredits` are typed `bool | None`; the `HeatPumpPoolHeater` and `HasPressureDropCredits` enums (`int_0` / `int_1`) are removed. Use `True` / `False`. The schema defined `heatPumpPoolHeater` as both a boolean and a 0/1 enum, so no non-null value was valid
- `COMcheckClient.calculate_interior_space_allowed_wattage(project, area_description, energy_code=None)` now takes the whole project and the `areaDescription` of the interior space, instead of an `InteriorSpace` and an energy code. It sends the project to `POST /{energyCode}/activity-use/allowed-wattage?areaDescription=...`. The energy code defaults to `project.control.code`
- `COMcheckClient.calculate_interior_spaces_allowed_wattage(project, energy_code=None)` now takes the whole project instead of a list of `InteriorSpace` objects and returns allowed wattage for every interior space in it. The energy code defaults to `project.control.code`
- `COMCheckApiService.interior_space_allowed_wattage(project_data, energy_code, area_description)` and `COMCheckApiService.interior_spaces_allowed_wattage(project_data, energy_code)` send the whole project
- `COMcheckClient.update_uvalues` now sends `project.location` and only the envelope assembly lists (`agWall`, `bgWall`, `roof`, `floor`, `door`, `window`, `skylight`) to `POST /{energyCode}/assemblies/uvalues`, as `{"location": ..., "agWall": [...], ...}`; the other envelope settings are no longer sent. The endpoint requires the location because the required u-values depend on the climate zone
- `COMCheckApiService.assemblies_uvalue(uvalue_data, energy_code)`: the first parameter is renamed from `envelope_data`; it is the `{"location": ..., "agWall": [...], ...}` body
- Every `add_*` and `update_*` project operation raises `ValueError` when its result has a duplicate or empty identifier (`assemblyType`, `areaDescription`, `description`) that the project didn't have before. This covers identifiers changed through `updates` (e.g. `update_exterior_area_in_project(project, "Lot 2", {"areaDescription": "Lot 1"})`), nested lists replaced by a full-model update (a wall whose windows reuse another window's ID), identifiers cleared to `None` or `""`, and an `add_*` whose caller-supplied identifier is already used elsewhere in the project (a window added to one wall with the ID of a window on another wall). Windows, doors and skylights must be unique across the whole project, because the operations find them anywhere in it; other items within their own list. Duplicates already present in loaded project data don't block unrelated updates
- Adding a list item whose identifier (`assemblyType`, `description`, `areaDescription`, `key`, ...) matches an existing item now raises `ValueError` instead of silently replacing the identifier with a generated one. An identifier is still generated when the item has none. Duplicates already present in loaded project data are kept as before
- Building areas (`lighting.wholeBldgUse`) get a UUID `key` when added without one, and duplicate keys or `areaDescription`s are rejected on every path that adds or updates the list, including `append_subcomponent` and `update_subcomponent_list`, not just `add_building_area_to_project`
- `remove_building_area_from_project(project, key, cascade=False)` raises `ValueError` listing the envelope components (roofs, walls, floors, windows, doors, skylights) that still use the building area, instead of leaving them pointing at an area that no longer exists. Pass `cascade=True` to remove those components with it, as COMcheck Web does. The area's interior lighting spaces, their fixtures and its energy credits are always removed with it
- `update_building_area_in_project` raises `ValueError` when the update changes the area's `key` while envelope components or energy credits still use it
- The envelope `update_*_in_project` operations raise `ValueError` when `updates` sets `bldgUseKey` to a key that matches no building area
- `validate_project` also reports every envelope component and energy credit whose `bldgUseKey` matches no `lighting.wholeBldgUse[].key` (error type `building_area_reference`). A project-wide energy credit (`bldgUseKey` of `None`) is fine. Schema errors are reported as before, and the reference check only runs once the schema check passes
- `COMcheckClient.update_fan_maximum_allowable_hp` now applies to `FAN_SYSTEM_MOTOR_BRAKE_HP` fan systems instead of `FAN_SYSTEM_MOTOR_NAMEPLATE_HP` ones, and writes both `brakeHp` and `maxNameplateHp` onto each fan. `brakeHp` (maximum BHP) is calculated from `designBrakeHp` (BHP at system design conditions); only `designBrakeHp` is sent, with `brakeHp` as 0, so a stored `brakeHp` doesn't change the result. These values are only used by the brake HP method, which fails compliance until `brakeHp` is set; for a nameplate HP fan system the method now warns and changes nothing. Fans with `designBrakeHp` 0 are skipped
- `calculate_fan_maximum_allowable_hp` and `update_fan_maximum_allowable_hp` raise `COMCheckAPIError` when the response has no `brakeHp`. The maximum-allowable-hp endpoint now returns it with `maxNameplateHp`
- `update_fan_in_fan_system` also clears `maxNameplateHp` when `brakeHp` changes, since the motor size is calculated from it
- `update_fan_in_fan_system` resets `brakeHp` to 0 when `designBrakeHp` changes, so the value calculated from the old `designBrakeHp` isn't kept. `brakeHp` is calculated by `update_fan_maximum_allowable_hp` and doesn't need to be entered
- The envelope templates (roof, walls, floor, window, door, skylight) have an `assemblyType` of `""` instead of a fixed name such as `"Roof:Default Roof"`, so each `add_*_to_project` call generates a unique one (`"Roof:Roof 1"`, `"Roof:Roof 2"`, ...). Adding two unedited templates no longer raises a duplicate-identifier error
- An envelope `assemblyType` given on an add or a rename without its category gets it: `"North Wall"` on an above-grade wall becomes `"Ext Wall:North Wall"`. A value with another category (`"Roof:North Wall"` on a wall) raises `ValueError`. The categories are `Roof`, `Ext Wall`, `Basement`, `Floor`, `Window`, `Door` and `Skylight`

### Fixed
- Generated above-grade wall names start with the `Ext Wall:` category (`"Ext Wall:Ext Wall 1"`) instead of `"AgWall:Ext Wall 1"`, matching the wall template and the other envelope categories
- `add_window_to_project`, `add_door_to_project` and `add_skylight_to_project` add the item to the project's own wall or roof, found by the `assemblyType` of the `wall=` / `roof=` object, and change nothing else on it. They used to write the passed object back over the project's wall or roof, so a wall fetched before an earlier add lost what was added since: adding a door after a window with the same wall object removed the window. A wall or roof that isn't in the project raises `ValueError`
- `update_fixtures_in_interior_space` and `update_fixtures_in_exterior_area` work on a space saved with `interiorLightingSpace` or `exteriorLightingSpace` set to `null`: the space gets the default lighting space, as when it is added, and then the fixtures. They used to fail with an `AttributeError`
- `COMcheckClient.update_uvalues` no longer overwrites the U-factor of `OTHER_AG_WALL`, `OTHER_BG_WALL`, `OTHER_ROOF` and `OTHER_FLOOR` assemblies with 0. For these types the U-factor is entered by the user, and the endpoint returns 0 for them, which would make the assembly pass compliance
- The roof, above-grade wall, floor, window and door templates no longer share one `bldgUseKey`. It was a random UUID generated once at import, so every copy had the same key, which matches no building area; a template put into a project without an `add_*_to_project` operation was reported by `validate_project`. The templates now have `bldgUseKey` of `""`, like the skylight and below-grade wall templates, and the `add_*_to_project` operations set it to the building area as before
- `add_thermal_bridge_to_project` can add more than one thermal bridge to a wall again: since the duplicate-ID check, a second new bridge failed with `ThermalBridge with id '<MISSING>' already exists`, because an unset id counted as an identifier. Unset identifiers are now ignored by the check, and the thermal bridge template no longer carries an id generated once at import (every copy had the same one); the backend assigns ids on save
- `calculate_interior_space_allowed_wattage` and `calculate_interior_spaces_allowed_wattage` work on saved projects: the endpoints rejected the numeric project `id` from `get_project` (HTTP 400, "Expecting BigIntFromString at 0.id"), so the id is now sent as a string, as the renewable calls already do
- `lookup_type()` no longer exposes pydantic's `MISSING` sentinel: a field whose default is `MISSING` now reports `default` as `None` (so the result can be passed to `json.dumps`, and `model_dump_json()` always includes `default`), and its `type` no longer lists `<MISSING>` (e.g. `Union[AltExemptTypeOptions, None]`). Only introspection changes: models still leave `MISSING` fields out of the project JSON
- `add_window_to_project`, `add_door_to_project` and `add_skylight_to_project` no longer change the project passed in: they used to append the new item to the caller's wall or roof object, which is usually part of that project
- IDs generated by the `add_*_to_project` operations (for example `"AgWall:Ext Wall 2"`) now depend only on the project being changed. The ID registry used to be shared by the whole process, so in a server handling many projects one project's IDs pushed up the numbering in every other project, and the shared state was not safe across threads. Each operation now builds its registry from the IDs already in its project, nested items included, so a new ID is also unique across the whole project, not just within its list. `append_subcomponent` called directly on a model still uses the process-wide registry
- Projects whose `renewable` section is `null` (legacy projects saved before COMcheck Web had renewables) now load; the section is filled with the default `Renewable` values instead of failing `ComBuilding` validation
- `update_uvalues` no longer raises when the API returns `null` for `propUValue` or `effectiveUFactor`; the existing value is kept
- Projects whose saved data has `null` for an optional field that the schema types as non-nullable now load; the field is treated as not set (`MISSING`) and left out when the project is sent back. The API returns `null` for inputs that were never set, so a project with a pressure drop credit saved without `designCredit` (e.g. by `add_pressure_drop_credit_to_fan_system` with only `type` and `cfm`) failed `ComBuilding` validation in `get_project` and `update_project`. Required fields, and optional fields whose type already allows `None`, are unchanged
- `validate_hvac_system_economizer` no longer fails on the API's response: the endpoint returns the validation fields directly in `data`, not keyed by system description, so the client used to try to parse the first field value (e.g. `"0.0"`) as the result. Both shapes are accepted now. The field is renamed `EconomizerValidation.coolCapLimitNoEconomizer`, the name the API sends (was `coolingCapLimitNoEconomizer`, which was never filled in)
- `check_fan_system_compliance` and `update_fan_system_compliance` no longer fail with a server error (500) for a fan system without a `fanSystemKey`, such as one from `get_default_fan_system_template()` or `FanSystem(...)` that was not added with `add_fan_system_to_project`. The endpoint requires the key, so the client sends a generated one when it is missing, without changing the fan system
- `get_default_water_heater_template()` leaves `heatPumpPoolHeater` unset (`None`) instead of `0`, which `calculate_water_heater_efficiency` rejected with a 400. The other template values are unchanged. The Project Defaults docs now explain what the templates are for and which fields depend on the type fields you set
- `HVACPlant.evaporatorLeavingTemperature` no longer has a minimum of 0, so projects with a negative engine-derived value (e.g. a low-temperature chiller plant at −19 °F) load
- Projects with fields that the backend allows but the schema rejected now load: `null` roof `solarReflectance`, `solarReflectanceIndex` and `thermalEmittance` (now optional and nullable); energy credit `percentageLightingLoadManagement`, `heatingEnergyRecoveryRatio` and `coolingEnergyRecoveryRatio` above 1 and `storageRatio` outside 0.5–4 (limits removed); negative window, door and skylight `propProjectionFactor` (minimum removed).
- `BgWall.wallHeight` and `wallHeightBelowGrade` must be 0 or more. The schema spelled the constraint `min` instead of `minimum`, so negative heights, which give a wrong u-factor, were accepted
- `area_for_renewable`, `renewable_capacity` and `set_renewable_exception` work on projects loaded with `get_project`: the renewable endpoints reject a numeric project `id`, so it's sent as a string
- `calculate_fan_pressure_drop_credit` and `check_fan_system_compliance` leave `null` credit inputs (e.g. a stored `designCredit: null`) out of the request; the API failed with a 500 on them

### Added
- `comcheck_api.utilities.identifier_guard`: `identifier_problems(project)` lists duplicate and empty identifiers, `require_no_new_identifier_problems(before, after)` and the `guard_project_ids` decorator used by the add and update operations (it runs them with a project-scoped ID registry, then checks their result)
- `comcheck_api.utilities.id_registry`: `IdRegistry`, `id_registry_scope()` (use a separate registry for a block of code, per thread or async task), `registry_for_project(project)` and `has_active_scope()`
- `comcheck_api.utilities.building_area_references`: `find_building_area_references(project, key)`, `find_orphaned_building_area_references(project)` and `iter_building_area_references(project)` list what refers to building areas through `bldgUseKey`
- Docs and AI skill note that mechanical requirements (`requirementAnswer`) are not supported and must be filled out on COMcheck Web
- Renewable energy operations module (`project_renewable_operations`) for managing on-site renewable systems and off-site procurement
- `set_renewable_exception_in_project` — set the renewable exception on a project
- `update_renewable_in_project` — update scalar fields on the renewable singleton
- `add_renewable_system_to_project` / `update_renewable_system_in_project` / `remove_renewable_system_from_project` — manage on-site renewable systems
- `get_renewable_system_keys_from_project` — list all renewable systems in a project
- `add_offsite_renewable_procurement_to_project` / `update_offsite_renewable_procurement_in_project` / `remove_offsite_renewable_procurement_from_project` — manage offsite renewable procurement
- `get_offsite_renewable_procurement_keys_from_project` — list all offsite renewable procurements
- `get_default_renewable_system_template` and `get_default_offsite_renewable_procurement_template` default templates
- `COMcheckClient.area_for_renewable` — calculate `largestThreeFloorArea` and `roofAreaForRenewable` via `POST /renewable/area-for-renewable` and write them onto `project.renewable`
- `COMcheckClient.renewable_capacity` — calculate required/proposed renewable capacity and off-site renewable energy via `POST /renewable/renewable-capacity` and write them onto `project.renewable`
- `COMCheckApiService.area_for_renewable` and `COMCheckApiService.renewable_capacity` service methods
- `COMcheckClient.set_renewable_exception` — set the renewable exception and refresh renewable capacity via `POST /renewable/renewable-capacity` in one call; the project is only changed if the API call succeeds
- `update_renewable_in_project` accepts `largestThreeFloorArea` when `numberOfFloors` is greater than 3, and rejects values larger than the total building area floor area (sum of `lighting.wholeBldgUse[].floorArea`). With 3 floors or fewer it stays API-calculated and is rejected
- `examples/client/renewable.py` example
- `RenewableSystem` and `OffsiteRenewableProcurement` added to `MODEL_TO_ID_INFO` with auto-generated descriptions
- Mechanical operations module (`project_mechanical_operations`) for managing HVAC systems, fan systems, HVAC plants, and water heaters
- `add_hvac_system_to_project` / `update_hvac_system_in_project` / `remove_hvac_system_from_project` — manage HVAC systems
- `assign_fan_system_to_hvac_system` — assign a fan system to an HVAC system by description (copies the UUID into `fanSystemKey`)
- `get_hvac_system_keys_from_project` — list all HVAC systems with their fan system links
- `add_fan_system_to_project` / `update_fan_system_in_project` / `remove_fan_system_from_project` — manage fan systems
- `get_fan_system_keys_from_project` — list all fan systems
- `add_fan_to_fan_system` / `update_fan_in_fan_system` / `remove_fan_from_fan_system` — manage fans within fan systems
- `add_pressure_drop_credit_to_fan_system` / `update_pressure_drop_credit_in_fan_system` / `remove_pressure_drop_credit_from_fan_system` — manage a fan system's pressure drop credits by `type`
- `add_hvac_plant_to_project` / `update_hvac_plant_in_project` / `remove_hvac_plant_from_project` — manage HVAC plants
- `get_hvac_plant_keys_from_project` — list all HVAC plants
- `add_water_heater_to_project` / `update_water_heater_in_project` / `remove_water_heater_from_project` — manage water heaters
- `get_water_heater_keys_from_project` — list all water heaters
- Automatic `fanSystemKey` UUID generation and validation for fan systems
- `HVACSystemListManager`, `FanSystemListManager`, `HVACPlantListManager`, `WaterHeaterListManager` in `comcheck_api.managers.components.mechanical`
- `HVACSystem`, `FanSystem`, `Fan`, `HVACPlant`, `ServiceWaterHeatingSystem` added to `MODEL_TO_ID_INFO` with auto-generated descriptions ("HVAC System", "Fan System", "Fan", "Plant", "Water Heater")
- `get_default_hvac_system_template`, `get_default_fan_system_template`, `get_default_fan_template`, `get_default_hvac_plant_template`, and `get_default_water_heater_template` default templates for mechanical systems
- Mechanical API calls on `COMcheckClient` (`POST /{energyCode}/mechanical/...`): `calculate_water_heater_efficiency`, `calculate_hvac_system_efficiency`, `validate_hvac_system_economizer`, `calculate_plant_efficiency`, `calculate_fan_pressure_drop_credit`, `check_fan_system_compliance`, `calculate_fan_maximum_allowable_hp`
- `COMcheckClient.update_fan_system_compliance` and `COMcheckClient.update_fan_pressure_drop_credits` — calculate fan system compliance / pressure drop credits and write them onto the project's fan system
- Matching `COMCheckApiService` service methods, and `WaterHeaterEfficiency`, `HVACSystemEfficiency`, `EconomizerValidation`, `PlantEfficiency`, `FanSystemComplianceResult` result types
- `examples/client/mechanical.py` and `examples/project_operations/mechanical_operations.py` examples
- Energy credit operations module (`project_credit_operations`) for managing energy credits (`efficiencyPackages`) per building area
- `add_energy_credit_to_project` / `update_energy_credit_in_project` / `remove_energy_credit_from_project` — manage a building area's energy credits
- `get_energy_credit_keys_from_project` — list the energy credits in a project
- `set_energy_credit_multiplier_exception_in_project` and `set_core_and_shell_credit_in_project` — set the project-level credit fields
- `COMcheckClient.calculate_energy_credits` — calculate proposed and required energy credits via `POST /update-energy-credits`, returning an `EnergyCreditResult`
- `COMcheckClient.calculate_single_energy_credit` — calculate the credits one energy credit earns for a building area when it is the only credit selected (runs on a copy of the project)
- `COMCheckApiService.update_energy_credits` service method
- `EnergyCreditResult`, `BuildingAreaCredit`, and `EnergyCreditMessage` response models
- `examples/client/credits.py` example
- Schema: Vermont 2024 credit types (`VT2024EnergyCreditTypeOptions`), all eight `EnergyCreditMultiplierException` values, and the `EfficiencyPackage` inputs read by the IECC 2024 / Vermont 2024 credits (`onSiteRenewableCapacity`, `airInfiltrationMeasurementType`, `demandResponseSignal`, `demandResponseRequired`, `ventilationShiftIncluded`, `sumOfGuestRoomFloorAreaWithKitchens`, `sumOfTotalGuestRoomFloorArea`, `tsprProposed`, `tsprTarget`, `tsprReference`, `tsprMpf`)

### Changed
- The renewable system template starts as an unspecified system, `RENEWABLE_SYSTEM_TYPE_UNSPECIFIED` named "Renewable System" (was solar, "Solar PV"); set `renewableSystemType`
- The envelope templates (`get_default_roof_template`, `get_default_ag_wall_template`, `get_default_bg_wall_template`, `get_default_floor_template`, `get_default_window_template`, `get_default_door_template`, `get_default_skylight_template`, `get_default_thermal_bridge_template`) start blank instead of being complete example assemblies: almost every field `None`, an unspecified orientation, and no exemption or allowance. The roof, above-grade wall, below-grade wall, floor and door templates have an assembly type: `ABOVE_DECK_ROOF`, `WOOD_FRAME_16_AG_WALL`, `CONCRETE_BG_WALL` (`concreteDensity` 95, `concreteThickness` 6), `UNHEATED_SLAB_ON_GRADE` (`insulationPosition` `NO_INSULATION`) and `INSUL_METAL_DOOR` (`perfDataType` `PERF_TYPE_OTHER`). The window and skylight templates have no frame or glazing type. The below-grade wall's `grossArea`, `wallHeight` and `wallHeightBelowGrade` are 0, because the model requires numbers for them. The U-factor, SHGC and VT fields (`propUValue`, `effectiveUFactor`, `propShgc`, `propVt`, `preAltPropUval`, `preAltPropShgc`, and the thermal bridge's `psiFactor` and `chiFactor`) are `None` rather than 0, since a 0 would describe a perfect assembly and pass compliance. Set the project's values before checking compliance
- `COMcheckClient.update_uvalues` (and `start_run_simulation`, which calls it) raises `ValueError`, without calling the API, for an above-grade wall, below-grade wall, roof or floor with no type, a below-grade wall with a `wallHeight` of 0, and a slab-on-grade floor with no `insulationPosition`. The endpoint returned no U-factor for an assembly with no type, and a U-factor of 0 for the other two, which would pass compliance
- The Project Defaults docs list the envelope fields that depend on each other and their units (a slab's `grossArea` is its perimeter in ft); the envelope docs and examples set each assembly's type, area and insulation and recalculate U-factors with `update_uvalues`
- The interior space, fixture and exterior area templates now hold blank starting values: a space starts at 0 sq ft and 0 ft ceiling height (was 1000 sq ft, 9 ft) with a placeholder space type, a fixture is "Fixture", LED, 0 W, quantity 1 (was 32 W "Fixture 1"), and an exterior area has a `useQuantity` of 0 (was 1000) and no `isTradable` or `quantityUnits` (were `True` and `"sq ft"`), since the backend works them out from `exteriorType`. The Project Defaults docs list the lighting fields that depend on each other and their units
- `ComBuilding.efficiencyPackages` is now typed `list[EfficiencyPackage]` (was `list[Any]`); the schema used `item` instead of `items`, so entries were never validated
- `remove_building_area_from_project` also removes the building area's energy credits
- `CustomBaseModel._get_normalized_subcomponent_info` now extracts element type from list annotations when `subcomponent_name` is given, fixing type lookup for `hvacSystem`, `fanSystem`, `hvacPlant`, and `swhSystem`
- `CustomBaseModel._get_subcomponent_list` now normalizes `None` to `[]` for optional list fields (e.g., `hvac.fanSystem`)
- Skill validation no longer blocks `hvac` or `swhSystem` — mechanical operations are now fully supported
- `add_pressure_drop_credit_to_fan_system` fills in `designCredit` when it isn't set: the fixed value for credit types that have one (e.g. 0.5 for MERV 9–12 filtration, 0.9 for MERV 13–15, 0.15 for sound attenuation), and 0.0 with a `UserWarning` for types where the user enters the device's pressure drop (e.g. MERV 16+ filters, biosafety cabinets), since the credit is 0 until it's set

### Deprecated
- `EfficiencyPackage.renewableCapacity` — use `onSiteRenewableCapacity`. The API still accepts it and copies it to `onSiteRenewableCapacity`.

### Removed
- The private helper `utilities.project_utilities._require_unique_area_description`. Nothing used it since the `areaDescription` check moved into `BuildingAreaListManager`, which now enforces it on every path that adds or updates a building area



## [2.1.0] - 2026-10-16

### Added

- **`use_backstop_compliance` option for `generate_report()`.** Set
  `use_backstop_compliance=True` to evaluate the report using envelope backstop
  compliance; the generated PDF then includes an Envelope Backstop Compliance
  Certificate page. Sent to the API as `useBackstopCompliance` and defaults to
  `False`, so existing calls are unchanged.

### Documentation

- Documented the backstop compliance option in the Compliance & Reports page,
  the AI skill references, and `examples/client/compliance_and_report.py`.

## [2.0.1] - 2026-09-18

Reverts the enum renames introduced in 2.0.0. If you updated code to use the
`*OptionsEnum` names or `.root` accessors, those changes must be undone —
upgrading from 2.0.0 is otherwise a drop-in.

### ⚠️ Breaking Changes (relative to 2.0.0)

- **The four `*OptionsEnum` renames are reverted.** `WallTypeOptions`,
  `FanSystemComplianceMethodOptions`, `FanEfficiencyExceptionTypeOptions`, and
  `TrackLightingWattageBasisTypeOptions` are plain enum classes again, and the
  `WallTypeOptionsEnum` / `FanSystemComplianceMethodOptionsEnum` /
  `FanEfficiencyExceptionTypeOptionsEnum` /
  `TrackLightingWattageBasisTypeOptionsEnum` classes no longer exist. Member
  access works directly (`WallTypeOptions.WOOD_FRAME_16_AG_WALL`) and the `.root`
  accessor is gone. No `RootModel` enum wrappers remain.
  - Three are `StrEnum` and compare equal to their string values again:
    `WallTypeOptions` (11 members), `FanEfficiencyExceptionTypeOptions` (16),
    `FanSystemComplianceMethodOptions` (2).
  - `TrackLightingWattageBasisTypeOptions` (7 members) is a plain `Enum`, so it
    does **not** compare equal to plain strings — a `StrEnum` cannot hold the
    `None` member this field still requires (see below).

### Fixed

- **Root cause of the 2.0.0 enum churn.** The renames were never a deliberate
  design change: `core_types.py` is generated by `datamodel-codegen`
  (`tools/generate_core_types.py`), which must wrap an enum in a `RootModel` when
  a schema definition declares `"type": "string"` *and* lists `null` as an enum
  member — a contradictory combination, since a `StrEnum` cannot hold `None`.
  Codegen renamed the enum to `*OptionsEnum` to free the name for the wrapper.
  Exactly four definitions in `comCheck.schema.json` had that combination; all
  four are now fixed at the schema level, so the generated types are clean.
- **Nullability made explicit for `TrackLightingWattageBasisTypeOptions`.** The
  API returns `null` for `trackLightingWattageBasisType` on real projects, so
  removing `null` outright made `get_project()` raise `ValidationError` on
  existing data. The definition now declares `"type": ["string", "null"]` —
  matching `AdvancedControlsAllowanceTypeOptions` — which keeps `null` valid
  without a wrapper.
- Removed the redundant `null` enum member from
  `FanEfficiencyExceptionTypeOptions` (which already has explicit `UNSPECIFIED`
  and `NONE` members), `WallTypeOptions`, and
  `FanSystemComplianceMethodOptions`. These three fields now reject an explicit
  `null`; leaving them unset is still valid and serializes as omitted.

### Migration notes

- Replace `<Name>OptionsEnum.MEMBER` with `<Name>Options.MEMBER`, and drop any
  `.root` access on these four types.
- String comparisons work again for `WallTypeOptions`,
  `FanEfficiencyExceptionTypeOptions`, and `FanSystemComplianceMethodOptions`.
  Keep using `.value` or enum members for
  `TrackLightingWattageBasisTypeOptions`.
- Stop sending an explicit `null` for `wallType`,
  `fanEfficiencyExceptionType`, or `fanSystemComplianceMethod`; omit the field
  instead.

## [2.0.0] - 2026-09-18

This release tracks a breaking update to the COMcheck Web API schema. **Projects
created or updated with `comcheck-api` < 2.0.0 are not compatible with the current
API** — upgrade with:

```sh
pip install --upgrade comcheck-api
```

### ⚠️ Breaking Changes

- **Enum types restructured.** 26 options enums in `comcheck_api.types.core_types`
  (e.g. `BgWallTypeOptions`, `FuelTypeOptions`, `RequirementAnswerStatus`,
  `OrientationOptions`) changed from `StrEnum` to plain `Enum`, so they no longer
  compare equal to their plain-string values — use `.value` or the enum member
  instead. The remaining ~73 options enums are still `StrEnum` and are unaffected.
  Separately, four enums (`WallTypeOptions`, `FanEfficiencyExceptionTypeOptions`,
  `FanSystemComplianceMethodOptions`, `TrackLightingWattageBasisTypeOptions`) are
  now `RootModel` wrappers around a renamed `*Enum` class (e.g.
  `WallTypeOptionsEnum`); the wrapper holds the member in `.root`, so code that
  used these as enums directly must be updated.
  **Superseded in 2.0.1 — these four renames were reverted; prefer upgrading
  straight to 2.0.1 rather than adopting the `*OptionsEnum` names.**
- **Serialization now uses pydantic's `MISSING` sentinel instead of
  `exclude_unset`.** Unset fields in `core_types` models default to
  `MISSING` and `CustomBaseModel` defines a plain `@model_serializer` that drops
  them, so `model_dump()` on its own omits fields that were never set. Two
  consequences:
  - **`exclude_unset=True` is now a no-op** on any `CustomBaseModel`, because a
    plain (`mode="plain"`) serializer bypasses pydantic's field-exclusion logic.
    Code passing `exclude_unset`/`exclude_defaults` to `model_dump()` no longer
    changes the output.
  - Fields with a concrete (non-`MISSING`) default — such as
    `Project.projectTitle`, which defaults to `"New Project"` — are now emitted
    even when never explicitly set, whereas `exclude_unset=True` previously
    dropped them. This changes request payload shape for code that relied on
    partial submissions.
- **Removed `ActivityTypeOptions.ACTIVITY_COMMON_OFFICE`** from the schema and
  generated types. Use `ACTIVITY_COMMON_OFFICE_OPEN` or
  `ACTIVITY_COMMON_OFFICE_ENCLOSED`. Older projects that still carry the removed
  value are preserved verbatim rather than rejected — see `docs/schema.md`.
- **`areaDescription` must now be unique** across `lighting.wholeBldgUse`.
  `add_building_area_to_project()` and `update_building_area_in_project()` raise
  `ValueError` on a duplicate description, where they previously accepted it.
- **New required interior/exterior lighting fields and enums** were added to the
  schema (`comcheck_api/schemas/comCheck.schema.json`), backing the new
  `project_interior_lighting_operations` / `project_exterior_lighting_operations`
  modules. Projects built against the old schema may fail server-side validation
  until re-serialized with this version.
- **Renamed interior/exterior lighting operations and constants** to
  consistently use `InteriorSpace` / `ExteriorArea` terminology instead of
  the schema-generated `ActivityUse` / `ExteriorUse` names (new type aliases
  `comcheck_api.types.common_types.InteriorSpace` and `ExteriorArea` were
  introduced for this):
  - `project_interior_lighting_operations`: `add_interior_lighting_space_to_project()`
    → `add_interior_space_to_project()`, `update_interior_lighting_space_in_project()`
    → `update_interior_space_in_project()`, `remove_interior_lighting_space_from_project()`
    → `remove_interior_space_from_project()`, `get_interior_lighting_space_keys_from_project()`
    → `get_interior_space_keys_from_project()`.
  - `project_exterior_lighting_operations`: `add_exterior_lighting_area_to_project()`
    → `add_exterior_area_to_project()`, `update_exterior_lighting_area_in_project()`
    → `update_exterior_area_in_project()`, `remove_exterior_lighting_area_from_project()`
    → `remove_exterior_area_from_project()`, `get_exterior_lighting_area_keys_from_project()`
    → `get_exterior_area_keys_from_project()`.
  - `comcheck_api.defaults`: `get_default_interior_lighting_space_template()` →
    `get_default_interior_space_template()`, `get_default_exterior_lighting_area_template()`
    → `get_default_exterior_area_template()`.
  - Internal constants `DEFAULT_INTERIOR_LIGHTING_SPACE_AREA` → `DEFAULT_INTERIOR_SPACE_AREA`
    and `DEFAULT_EXTERIOR_LIGHTING_AREA` → `DEFAULT_EXTERIOR_AREA`.
- **Renamed allowed-wattage client/service methods** to match the same
  `InteriorSpace` terminology: `COMcheckClient.calculate_activity_use_allowed_wattage()`
  → `calculate_interior_space_allowed_wattage()`, and
  `calculate_activity_uses_allowed_wattage()` → `calculate_interior_spaces_allowed_wattage()`.
  The matching `COMCheckApiService` methods were renamed from
  `activity_use_allowed_wattage()` / `activity_uses_allowed_wattage()` to
  `interior_space_allowed_wattage()` / `interior_spaces_allowed_wattage()`.
  The underlying HTTP endpoints (`/{energy_code}/activity-use/allowed-wattage`,
  `/{energy_code}/activity-uses/allowed-wattage`) are unchanged.

### Added

- Interior lighting allowed-wattage calculation:
  `COMcheckClient.calculate_interior_space_allowed_wattage()` and
  `calculate_interior_spaces_allowed_wattage()`, backed by new
  `/{energy_code}/activity-use/allowed-wattage` and
  `/{energy_code}/activity-uses/allowed-wattage` API endpoints.
- `project_exterior_lighting_operations` and `project_interior_lighting_operations`
  modules for building up lighting sections of a project.
- `update_fixtures_in_interior_space()` and `update_fixtures_in_exterior_area()`
  for batch adding, updating, and removing fixtures on a lighting space in one
  call, matched by `fixtureType` (the schema-documented uniqueness key for
  fixtures within a lighting space, not `id`). Raises `ValueError` on
  duplicate `fixtureType`s within a batch or an unmatched removal.
- New energy code options (`CEZ_IECC2009`, `CEZ_IECC2012`, `CEZ_IECC2024_APPXCF`,
  `CEZ_90_1_2007`, `CEZ_90_1_2010`, `NONE`).
- `docs/schema.md`, documenting the schema and how unknown/removed enum values
  from older projects are handled.
- `x-client-version` request header, sent on every API call so the server can
  identify the client version. Resolved from the installed package metadata, and
  falls back to `"unknown"` when running from a source checkout with no installed
  distribution.

### Documentation

- Updated `docs_site` (interior/exterior lighting operations pages,
  types-guide), the AI skill (`SKILL.md`, `reference/operations.md`,
  `reference/types.md`), and `examples/` to reflect the renamed
  functions/constants and to document the new batch fixture operations and
  the renamed allowed-wattage methods.

### Migration notes

- If you pin `comcheck-api`, bump the pin to `>=2.0.0` and re-test any code that
  imports enum types from `comcheck_api.types.core_types` or that relies on
  partial (`exclude_unset`) payloads. Note that `exclude_unset=True` is now
  ignored — if you need to suppress a field, leave it unset so it stays `MISSING`
  rather than assigning `None`.
- Requires `pydantic>=2.12.5` for the `MISSING` sentinel
  (`pydantic.experimental.missing_sentinel`). This is an experimental pydantic
  API; if it is unavailable the serializer falls back to emitting all fields.
- Projects saved with an older client version should be re-fetched and
  re-submitted with 2.0.0+ to pick up the new required lighting fields.
- Update any code calling the renamed interior/exterior lighting operations,
  defaults, or allowed-wattage client/service methods listed above.
- Replace `ACTIVITY_COMMON_OFFICE` with `ACTIVITY_COMMON_OFFICE_OPEN` or
  `ACTIVITY_COMMON_OFFICE_ENCLOSED`, and ensure each building area has a unique
  `areaDescription`.

## [1.0.7] and earlier

Latest version published on PyPI prior to this release was `1.0.7`. See git
history prior to this file's creation for details on earlier releases.
