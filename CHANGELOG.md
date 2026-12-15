# Changelog

All notable changes to this project are documented in this file.

## [3.0.0] - 2026-12-15

Changes since 2.1.0.

### Breaking changes
- **The COMcheck Web API requires comcheck-api 3.0.0 or later.** Older clients get HTTP 400 (`_tag` `OUTDATED_CLIENT`, raised as `COMCheckHTTPError`). Upgrade with `pip install --upgrade comcheck-api`
- **Duplicate identifiers raise instead of being renamed.** Adding or renaming an item to an identifier (`assemblyType`, `areaDescription`, `description`, `key`) that's already used, `None` or `""` raises `ValueError`. Items without one still get a generated identifier. Windows, doors and skylights must be unique across the project; other items within their own list
- **Building area references are checked.** `remove_building_area_from_project` raises `ValueError` if envelope components still use the area; pass `cascade=True` to remove them too. Changing the `key` of an area in use, or giving an envelope component a `bldgUseKey` that matches no area, also raises
- **Envelope names (`assemblyType`)** are generated per category (`"Roof:Roof 1"`, `"Ext Wall:Ext Wall 1"`). A name without its category gets it added, and a name with another category raises `ValueError`
- **Windows need a `windowOpenType`.** Adding or updating a window whose `windowOpenType` is `None` raises `ValueError`
- **Templates start blank.** Envelope and lighting templates no longer hold sample values: most fields are `None` or 0, and the backend fills in values such as lighting power density and exterior `quantityUnits`. The project template's `performanceRating` and `energyCreditPerformanceRating` are `None` (were 0). See [Defaults](docs_site/api/defaults.md)
- **`update_uvalues`** sends only the location and assembly lists, and raises `ValueError` without calling the API when an assembly is missing an input the calculation needs. `start_run_simulation` raises the same way. `COMCheckApiService.assemblies_uvalue`'s first parameter is renamed `uvalue_data`
- **Allowed wattage takes the whole project:** `calculate_interior_space_allowed_wattage(project, area_description, energy_code=None)` and `calculate_interior_spaces_allowed_wattage(project, energy_code=None)`. The energy code defaults to `project.control.code`
- **Types:** `ServiceWaterHeatingSystem.heatPumpPoolHeater` and `FanSystem.hasPressureDropCredits` are `bool | None` (the `HeatPumpPoolHeater` and `HasPressureDropCredits` enums are removed). `ComBuilding.efficiencyPackages` is `list[EfficiencyPackage]`

### Changed
- `generate_report` warns when a project on a 90.1-2013-based code has envelope assemblies but no envelope simulation rating (`performanceRating`). See [Simulation](docs_site/api/simulation.md)
- `generate_report` warns when the project claims an envelope performance energy credit but `energyCreditPerformanceRating` is `None`, so the credit is 0
- `check_UA_compliance` and `generate_report` warn when an IECC-based project has envelope assemblies but `envelope.airBarrierComplianceType` is still `AIR_BARRIER_OPTION_UNKNOWN`
- `update_project` calculates `brakeHp` and `maxNameplateHp` for brake HP fan systems before saving, as COMcheck Web does. If the calculation fails, it warns and saves without them
- Projects are always sent with `control.complianceMode` set to `UA`, as COMcheck Web does. The project passed in isn't changed
- Building areas added without a `key` get a UUID

### Added
- **Mechanical** (`project_mechanical_operations`): HVAC systems, fan systems, HVAC plants and water heaters, with templates, plus client calls for equipment efficiency, economizer validation, pressure drop credits, fan system compliance and maximum allowable fan HP. Mechanical requirements aren't supported yet; fill them out on COMcheck Web
- **Energy credits** (`project_credit_operations`): building area energy credits, the multiplier exception and core and shell credit, with `calculate_energy_credits` and `calculate_single_energy_credit`. Includes Vermont 2024 credit types and IECC 2024 / Vermont 2024 credit inputs
- **Renewable energy** (`project_renewable_operations`): the renewable exception, on-site systems and off-site procurement, with `area_for_renewable`, `renewable_capacity` and `set_renewable_exception`
- `client.wait_for_simulation_result(session_id, timeout=900, interval=5)` waits for a simulation and returns its result, including when the envelope doesn't comply. Other failures raise `COMCheckSimulationError`, and a timeout raises `TimeoutError`
- `COMcheckClient.is_code_based_on(base_code, code)` tells whether an energy code is based on another, so state codes follow their base code
- `validate_project` reports envelope components and energy credits whose `bldgUseKey` matches no building area
- Examples for mechanical, credits and renewables

### Fixed
- Adding a window, door or skylight no longer overwrites the project's wall or roof with the one passed in. A wall or roof that isn't in the project raises `ValueError`
- Generated IDs are unique within each project and thread-safe; they were shared across all projects in the process
- `update_uvalues` keeps the user's U-factor for `OTHER_*` assemblies and when the API returns `null`
- `update_fixtures_in_interior_space` and `update_fixtures_in_exterior_area` work on a space whose lighting space is `null`
- Projects with `null` or out-of-range values in older saved data (for example `renewable`, roof reflectance fields or credit ratios) now load
- `BgWall.wallHeight` and `wallHeightBelowGrade` must be 0 or more
- `lookup_type()` no longer shows pydantic's `MISSING` sentinel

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
