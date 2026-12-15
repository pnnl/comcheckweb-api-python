# Changelog

All notable changes to this project are documented in this file.

## [3.0.0] - 2026-12-15

Changes since 2.1.0.

### Breaking changes
- **The COMcheck Web API requires comcheck-api 3.0.0 or later.** Older versions that send `x-client-version` (2.0.0 and later) get HTTP 400 (`_tag` `OUTDATED_CLIENT`, raised as `COMCheckHTTPError`). Upgrade with `pip install --upgrade comcheck-api`
- **Duplicate identifiers raise instead of being renamed.** Adding an item whose identifier (`assemblyType`, `areaDescription`, `description`, `key`) is already used raises `ValueError`; 2.1.0 silently replaced it with a generated one. Updates that rename to a used, `None` or `""` identifier raise too. An identifier is still generated when the item has none. Windows, doors and skylights must be unique across the whole project; other items within their own list. Duplicates already in loaded project data don't block unrelated updates
- **Building area references are checked.**
  - `remove_building_area_from_project(project, key, cascade=False)` raises `ValueError` listing the envelope components that still use the area. Pass `cascade=True` to remove them with it. The area's interior spaces, fixtures and energy credits are always removed with it
  - `update_building_area_in_project` raises when it changes the `key` of an area that's still in use
  - Envelope updates raise when `bldgUseKey` matches no building area
  - Building areas added without a `key` get a UUID
- **Envelope names (`assemblyType`).** The templates' `assemblyType` is `""`, so each add generates one (`"Roof:Roof 1"`, `"Roof:Roof 2"`, ...). A name without its category gets it (`"North Wall"` on an above-grade wall becomes `"Ext Wall:North Wall"`), and a name with another category raises `ValueError`. Generated above-grade wall names start with `Ext Wall:` (2.1.0 generated `"AgWall:Ext Wall 1"`)
- **Envelope simulation warning.** For codes based on 90.1-2013, including state codes such as `CEZ_MN` and `CEZ_NYC2025_9012022`, `generate_report` emits a `UserWarning` when a new construction or addition has envelope assemblies but no `performanceRating`. The report reads the envelope simulation's rating and doesn't run the simulation, so without it the envelope shows "TBD: Compliance results are out of date". Run `start_run_simulation`, wait for `get_simulation_status`, and copy `performanceRating` and `energyCreditPerformanceRating` from `get_simulation_result` onto the project. A `FAILED` status with the message "Compliance check failed" means the envelope doesn't comply (rating below -5%), and its rating is in the result; any other `FAILED` message is an error
- **Envelope performance credit warning.** `generate_report` emits a `UserWarning` when the project claims `EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE` (90.1-2022), `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC` (IECC 2024) or `ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE` (Vermont 2024) but `energyCreditPerformanceRating` is `None`. COMcheck Web calculates these credits as `max(0, energyCreditPerformanceRating × 10)`, and only the envelope simulation gives the rating, so without it the credit is 0. It isn't emitted when the envelope simulation warning already applies
- **`client.wait_for_simulation_result(session_id, timeout=900, interval=5)`.** Waits for a simulation and returns the server's result unchanged, so you don't have to read the status and message yourself. It returns the result when the simulation finishes (`SUCCESS`) and when the envelope doesn't comply (`FAILED` with exactly "Compliance check failed", now `comcheck_api.types.SIMULATION_NOT_COMPLIANT_MESSAGE`), waiting until that project's ratings are saved. Any other `FAILED` raises `COMCheckSimulationError` with the message, and running past `timeout` seconds raises `TimeoutError`. It checks every `interval` seconds (default 5)
- **The project template's `performanceRating` and `energyCreditPerformanceRating` are `None`** (were 0). A 0 was reported as "Envelope PASSES: Design 0% better than code" for 90.1 projects that hadn't run the simulation
- **`update_project` calculates brake HP fan values.** For fan systems that use `FAN_SYSTEM_MOTOR_BRAKE_HP`, each fan's `brakeHp` and `maxNameplateHp` are calculated from `designBrakeHp` before the project is saved, as COMcheck Web does. The report and compliance check don't calculate them, and a fan without them failed ("Nameplate HP is greater than max nameplate hp"). The project passed in isn't changed; if the calculation fails, a `UserWarning` says so and the project is saved without it
- **Air barrier warning.** `check_UA_compliance` and `generate_report` emit a `UserWarning` when the project has envelope assemblies, its energy code is IECC-based (including state codes such as `CEZ_VT`, `CEZ_FL` and `CEZ_MAS`, but not North Carolina or Denver IECC 2021), and `envelope.airBarrierComplianceType` is still `AIR_BARRIER_OPTION_UNKNOWN`. Under IECC 2024 the engine doesn't evaluate the envelope without it, and the compliance check returns an empty envelope result
- **Projects are always sent as `UA`.** The client sends `control.complianceMode` as `UA` to every endpoint that takes a project (save, compliance, requirements, report, simulation, energy credits, renewables and allowed wattage), as COMcheck Web does; the project passed in isn't changed
- **Windows need a `windowOpenType`.** `add_window_to_project` and `update_window_in_project` raise `ValueError` for a window whose `windowOpenType` is `None`; the engine needs it for most codes. The window template is `NON_OPERABLE_WINDOW`
- **Envelope templates start blank** instead of being complete example assemblies: almost every field is `None`, the orientation is unspecified, and the U-factor, SHGC and VT fields are `None` rather than a value that may not match the assembly. The roof, walls, floor and door have an assembly type; the window has a `METAL` frame and is non-operable (`windowOpenType` `NON_OPERABLE_WINDOW`); the skylight has a `METAL` frame and a curb (`CURB_SKYLIGHT`). Neither has a glazing type. These are the most common choices in submitted projects. The roof's `highAlbedoRoofReqType` is `None`, because whether a cool roof applies depends on the code, climate zone and roof type; set it where a cool roof is required, or the engine reports "Invalid Assembly Type(s)". `bldgUseKey` is `""` (it was one UUID shared by every copy); the add operations set it
- **Lighting templates start blank:** an interior space is 0 sq ft with a 0 ft ceiling (was 1,000 sq ft, 9 ft), a fixture is 0 W (was 32 W), and an exterior area has a `useQuantity` of 0 and no `quantityUnits`, which the backend works out from `exteriorType`. The exterior area's `isTradable` is still `True`: set it for the type you choose. Compliance and the report use the right value for the type anyway, but COMcheck Web's exterior lighting page shows the saved one. A building area's `powerDensity` is 0 (was 0.71); the backend gives it from `wholeBldgType` and the energy code
- **`update_uvalues`:**
  - sends `project.location` and only the assembly lists (`agWall`, `bgWall`, `roof`, `floor`, `door`, `window`, `skylight`), because the required U-values depend on the climate zone;
  - raises `ValueError`, without calling the API, for a wall, roof or floor with no type, a below-grade wall with a `wallHeight` of 0, or a slab-on-grade floor with no `insulationPosition`. `start_run_simulation` raises the same way;
  - `COMCheckApiService.assemblies_uvalue`'s first parameter is renamed `uvalue_data`
- **Allowed wattage takes the whole project.** `calculate_interior_space_allowed_wattage(project, area_description, energy_code=None)` and `calculate_interior_spaces_allowed_wattage(project, energy_code=None)` replace the versions that took `InteriorSpace` objects. The energy code defaults to `project.control.code`. The matching `COMCheckApiService` methods send the whole project
- **Types:**
  - `ServiceWaterHeatingSystem.heatPumpPoolHeater` and `FanSystem.hasPressureDropCredits` are `bool | None`; the `HeatPumpPoolHeater` and `HasPressureDropCredits` enums are removed
  - `ComBuilding.efficiencyPackages` is `list[EfficiencyPackage]` (was `list[Any]`)

### Added
- **Mechanical** (`project_mechanical_operations`): add, update, remove and list HVAC systems, fan systems (with fans and pressure drop credits), HVAC plants and water heaters, and `assign_fan_system_to_hvac_system`. Templates for each, and `COMcheckClient` calls for equipment efficiency, economizer validation, pressure drop credits, fan system compliance and maximum allowable fan HP, with `update_*` methods that write the results onto the project. `update_fan_maximum_allowable_hp` calculates `brakeHp` and `maxNameplateHp` for brake HP fan systems; neither needs to be entered. Mechanical requirements (`requirementAnswer`) aren't supported; fill them out on COMcheck Web
- **Energy credits** (`project_credit_operations`): add, update, remove and list a building area's credits, and set the multiplier exception and core and shell credit. `COMcheckClient.calculate_energy_credits` and `calculate_single_energy_credit`. Vermont 2024 credit types and the IECC 2024 / Vermont 2024 credit inputs
- **Renewable energy** (`project_renewable_operations`): the renewable exception, on-site systems and off-site procurement, with templates. `COMcheckClient.area_for_renewable`, `renewable_capacity` and `set_renewable_exception`
- `validate_project` reports envelope components and energy credits whose `bldgUseKey` matches no building area (error type `building_area_reference`)
- `comcheck_api.utilities.identifier_guard` (`identifier_problems`, `guard_project_ids`), `comcheck_api.utilities.building_area_references`, and `IdRegistry` / `id_registry_scope()` / `registry_for_project()` in `comcheck_api.utilities.id_registry`
- `COMcheckClient.is_code_based_on(base_code, code)` asks the API (`GET /COM/{energyCode}/is-code-based-on?baseCode=...`) whether a code is `base_code` or is based on it, so state codes follow their base code. Each pair is cached per client. The air barrier and envelope simulation warnings use it
- Examples for mechanical, credits and renewables

### Fixed
- `add_window_to_project`, `add_door_to_project` and `add_skylight_to_project` add the item to the project's own wall or roof, found by the `assemblyType` of `wall=` / `roof=`. They used to write the passed object back over the project's, so a wall fetched before an earlier add lost what was added since, and they changed the caller's wall or roof. A wall or roof that isn't in the project raises `ValueError`
- Generated IDs depend only on the project being changed and are unique across it. The ID registry used to be shared by the whole process, so one project's IDs raised the numbering in others, and it wasn't thread-safe
- `update_uvalues` keeps the user's U-factor for `OTHER_*` assemblies (the API returns 0 for them) and keeps the old value when the API returns `null`
- `update_fixtures_in_interior_space` and `update_fixtures_in_exterior_area` work on a space whose lighting space is `null`
- Projects now load when:
  - `renewable` is `null` (saved before renewables existed);
  - an optional, non-nullable field is `null`; it's treated as not set;
  - a roof's `solarReflectance`, `solarReflectanceIndex` or `thermalEmittance` is `null`, an energy credit ratio is outside the old limits, a fenestration `propProjectionFactor` is negative, or a plant's `evaporatorLeavingTemperature` is negative
- `BgWall.wallHeight` and `wallHeightBelowGrade` must be 0 or more (the schema's `min` was ignored)
- `lookup_type()` no longer shows pydantic's `MISSING` sentinel in `default` or `type`

### Deprecated
- `EfficiencyPackage.renewableCapacity`: use `onSiteRenewableCapacity`. The API still accepts it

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
