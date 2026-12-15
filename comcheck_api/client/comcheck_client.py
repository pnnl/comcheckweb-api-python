"""COMcheck Client module for simplified API interactions."""

"""Note: Client layer provides user-friendly methods that accept Pydantic models as inputs
and return either Pydantic models, primitives, or raw dicts depending on the operation."""

import logging
import os
import time
import warnings
from uuid import uuid4
from typing import Any, Callable, Dict, List, Literal, Optional, Union, overload

import httpx

from comcheck_api.api import COMCheckApiService
from comcheck_api.exceptions import (
    COMCheckAPIError,
    COMCheckProjectNotFoundError,
    COMCheckSimulationError,
)
from comcheck_api.project_operations.project_credit_operations import (
    add_energy_credit_to_project,
)
from comcheck_api.project_operations.project_renewable_operations import (
    set_renewable_exception_in_project,
)
from comcheck_api.types.api_types import (
    SIMULATION_NOT_COMPLIANT_MESSAGE,
    SimulationStatus,
    EnergyCreditResult,
    WaterHeaterEfficiency,
    HVACSystemEfficiency,
    EconomizerValidation,
    PlantEfficiency,
    FanSystemComplianceResult,
)
from comcheck_api.types.core_types import (
    MISSING,
    AirBarrierComplianceTypeOptions,
    ComBuilding,
    ComplianceModeOptions,
    FanSystemComplianceMethodOptions,
    EfficiencyPackage,
    RenewableExceptionOptions,
    ServiceWaterHeatingSystem,
    HVACSystem,
    HVACPlant,
    FanSystem,
    FanSystemPressureDropCredits,
    Fan,
)

Mode = Literal["python", "json"]

# ``based_on(base_code, code)``: whether ``code`` is ``base_code`` or is based
# on it (:meth:`COMcheckClient.is_code_based_on`).
CodeBasedOn = Callable[[str, str], bool]


# Envelope lists sent to the bulk u-value endpoint, next to ``location``.
UVALUE_ASSEMBLY_LISTS = (
    "agWall",
    "bgWall",
    "roof",
    "floor",
    "door",
    "window",
    "skylight",
)


# The type field each assembly needs before its U-factor can be calculated.
UVALUE_TYPE_FIELDS = (
    ("agWall", "wallType"),
    ("bgWall", "wallType"),
    ("roof", "roofType"),
    ("floor", "floorType"),
)


# "Other" assembly types: the user enters the U-factor, and the u-value
# endpoint returns 0 for them.
USER_ENTERED_UVALUE_TYPES = frozenset(
    {"OTHER_AG_WALL", "OTHER_BG_WALL", "OTHER_ROOF", "OTHER_FLOOR"}
)


def _is_unset(value: Any) -> bool:
    """Return whether ``value`` is ``None``, ``MISSING`` or an enum's ``None`` member."""
    return value is None or value is MISSING or getattr(value, "value", "") is None


# Floor types whose U-factor is a slab F-factor that needs insulationPosition.
SLAB_ON_GRADE_FLOOR_TYPES = frozenset(
    {"HEATED_SLAB_ON_GRADE", "UNHEATED_SLAB_ON_GRADE"}
)


def _enum_value(value: Any) -> Any:
    return getattr(value, "value", value)


# Codes that COMcheck Web doesn't ask for the air barrier compliance option
# for, besides those based on 90.1-2013 (ComEngineServiceImpl
# .isAirBarrierComplianceSupported).
NO_AIR_BARRIER_CODES = frozenset({"CEZ_NC", "CEZ_CO_DENVER_IECC2021"})


def _needs_air_barrier(code: Any, based_on: CodeBasedOn) -> bool:
    """Return whether COMcheck Web asks for an air barrier option for ``code``.

    True for IECC-based codes, including state codes such as ``CEZ_VT``,
    except North Carolina and Denver IECC 2021. The supported 90.1 codes (2013
    and later) don't ask for it. COMcheck Web also skips it in climate zone 2B,
    which the project's location can't tell apart from 2A, so this doesn't.
    """
    code = str(_enum_value(code) or "")
    if not code or code in NO_AIR_BARRIER_CODES:
        return False
    return based_on("CEZ_IECC2009", code)


def _has_envelope_assemblies(project: ComBuilding) -> bool:
    envelope = project.envelope
    return envelope is not None and any(
        getattr(envelope, name, None) for name in UVALUE_ASSEMBLY_LISTS
    )


# Project types whose 90.1 envelope compliance comes from the simulation.
SIMULATED_ENVELOPE_PROJECT_TYPES = frozenset({"NEW_CONSTRUCTION", "ADDITION"})


def _needs_envelope_simulation(project: ComBuilding, based_on: CodeBasedOn) -> bool:
    """Return whether the report's envelope result comes from the simulation.

    For 90.1-based codes, new construction and additions are rated by the
    envelope simulation (``performanceRating``). COMcheck Web runs it before
    generating the report.
    """
    if not _has_envelope_assemblies(project) or project.control is None:
        return False
    if _enum_value(project.projectType) not in SIMULATED_ENVELOPE_PROJECT_TYPES:
        return False
    code = str(_enum_value(project.control.code) or "")
    return bool(code) and based_on("CEZ_90_1_2013", code)


def _warn_if_simulation_not_run(project: ComBuilding, based_on: CodeBasedOn) -> None:
    """Warn when the report needs the envelope simulation's rating and it's unset.

    The report reads ``performanceRating`` and doesn't run the simulation:
    without it the envelope is "TBD: Compliance results are out of date". A
    rating of 0 is a real result (the simulation gives 0 for shortfalls under
    0.5%), so only ``None`` counts as not run.
    """
    if project.performanceRating is not None:
        return
    if not _needs_envelope_simulation(project, based_on):
        return
    warnings.warn(
        f"The report's envelope result for {_enum_value(project.control.code)} "
        "comes from the envelope simulation, but performanceRating isn't set, "
        "so the envelope will show as TBD. Run the simulation first: "
        "session_id = client.start_run_simulation(project), then "
        "result = client.wait_for_simulation_result(session_id), and copy "
        "performanceRating and energyCreditPerformanceRating from result "
        "onto the project.",
        UserWarning,
        stacklevel=3,
    )


# Energy credit types worth max(0, energyCreditPerformanceRating * 10)
# credits: 90.1-2022, IECC 2024 and Vermont 2024 (COMcheck Web's engine,
# efficiencyPackage.cpp).
ENVELOPE_PERFORMANCE_CREDIT_TYPES = frozenset(
    {
        "EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE",
        "EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC",
        "ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE",
    }
)


def _envelope_performance_credit_types(project: ComBuilding) -> List[str]:
    """Return the envelope performance credit types the project claims."""
    packages = getattr(project, "efficiencyPackages", None)
    if not isinstance(packages, list):
        return []
    claimed = {_enum_value(getattr(package, "type", None)) for package in packages}
    return sorted(claimed & ENVELOPE_PERFORMANCE_CREDIT_TYPES)


def _warn_if_energy_credit_simulation_not_run(
    project: ComBuilding, based_on: CodeBasedOn
) -> None:
    """Warn when an envelope performance credit needs a rating that's unset.

    These credits are calculated from ``energyCreditPerformanceRating``, which
    only the envelope simulation gives. Without it the credit is 0. A 90.1
    project that also lacks ``performanceRating`` already gets the envelope
    simulation warning, which covers both ratings.
    """
    if project.energyCreditPerformanceRating is not None:
        return
    credit_types = _envelope_performance_credit_types(project)
    if not credit_types:
        return
    if project.performanceRating is None and _needs_envelope_simulation(
        project, based_on
    ):
        return
    warnings.warn(
        f"The project claims {', '.join(credit_types)}, which is calculated "
        "from the envelope simulation's energyCreditPerformanceRating, but "
        "energyCreditPerformanceRating isn't set, so the credit will be 0. Run "
        "the simulation first: session_id = client.start_run_simulation(project), "
        "then result = client.wait_for_simulation_result(session_id), and copy "
        "energyCreditPerformanceRating (and performanceRating) from result onto "
        "the project.",
        UserWarning,
        stacklevel=3,
    )


def _warn_if_air_barrier_unset(project: ComBuilding, based_on: CodeBasedOn) -> None:
    """Warn when the project's code needs an air barrier option that isn't set.

    Under IECC 2024 the engine doesn't evaluate the envelope without one: the
    compliance check returns an empty envelope result.
    """
    if not _has_envelope_assemblies(project):
        return
    code = project.control.code if project.control else None
    if not _needs_air_barrier(code, based_on):
        return
    air_barrier = _enum_value(project.envelope.airBarrierComplianceType)
    unknown = AirBarrierComplianceTypeOptions.AIR_BARRIER_OPTION_UNKNOWN.value
    if air_barrier not in (None, unknown):
        return
    warnings.warn(
        f"envelope.airBarrierComplianceType is unset (AIR_BARRIER_OPTION_UNKNOWN), "
        f"but {_enum_value(code)} needs an air barrier compliance option unless "
        "the project is in climate zone 2B. Set it to "
        "AIR_BARRIER_OPTION_MATERIAL_PERM, AIR_BARRIER_OPTION_ASSEMBLY_PERM or "
        "AIR_BARRIER_OPTION_LEAKAGE_TEST. Without it, IECC 2024 returns an "
        "empty envelope result.",
        UserWarning,
        stacklevel=3,
    )


def _require_uvalue_inputs(project: ComBuilding) -> None:
    """Raise if an assembly lacks an input its calculated U-factor needs.

    The u-value endpoint doesn't reject these assemblies. It returns no
    U-factor for an assembly without a type, and a U-factor of 0 for a
    below-grade wall with a ``wallHeight`` of 0 or a slab-on-grade floor
    without an ``insulationPosition``. A U-factor of 0 would pass compliance.

    Raises:
        ValueError: Naming the first assembly and the missing input.
    """
    for list_name, type_field in UVALUE_TYPE_FIELDS:
        for assembly in getattr(project.envelope, list_name) or []:
            if _is_unset(getattr(assembly, type_field, None)):
                raise ValueError(
                    f"{list_name} '{assembly.assemblyType}' has no {type_field}; "
                    "set it before calculating U-factors."
                )
    for wall in project.envelope.bgWall or []:
        if not wall.wallHeight:
            raise ValueError(
                f"bgWall '{wall.assemblyType}' has a wallHeight of 0; set it "
                "before calculating U-factors (the engine returns a U-factor "
                "of 0 without it)."
            )
    for floor in project.envelope.floor or []:
        if _enum_value(
            getattr(floor, "floorType", None)
        ) in SLAB_ON_GRADE_FLOOR_TYPES and (
            _is_unset(getattr(floor, "insulationPosition", None))
        ):
            raise ValueError(
                f"floor '{floor.assemblyType}' has no insulationPosition; set it "
                "(NO_INSULATION for an uninsulated slab) before calculating "
                "U-factors (the engine returns an F-factor of 0 without it)."
            )


def _optional_float(value: Any) -> Optional[float]:
    """Convert an API numeric value to ``float``, passing ``None`` through."""
    return None if value is None else float(value)


def _without_null_credit_inputs(credit: Dict[str, Any]) -> Dict[str, Any]:
    """Drop ``null`` inputs from a pressure drop credit payload.

    Projects saved by COMcheck Web can hold ``designCredit: null`` (and other
    unset inputs as ``null``). The fan calculation endpoints handle a missing
    input but fail with a server error on ``null``, so ``null`` inputs are left
    out of the request.
    """
    return {key: value for key, value in credit.items() if value is not None}


def _project_payload(project: ComBuilding) -> Dict[str, Any]:
    """Serialize ``project`` for the API, with ``control.complianceMode`` ``UA``.

    COMcheck Web always saves and checks projects as ``UA``, so every project
    the client sends is ``UA`` too, whatever ``project`` holds.
    """
    project_data = project.model_dump(mode="json")
    if isinstance(project_data.get("control"), dict):
        project_data["control"]["complianceMode"] = ComplianceModeOptions.UA.value
    return project_data


def _project_payload_with_string_id(project: ComBuilding) -> Dict[str, Any]:
    """Serialize ``project`` for the endpoints that need a string ``id``.

    The renewable and interior allowed-wattage endpoints only accept the
    project ``id`` as a string and reject a numeric one (``Expecting
    BigIntFromString at id``), which is what
    :meth:`COMcheckClient.get_project` returns for saved projects.
    """
    project_data = _project_payload(project)
    if isinstance(project_data.get("id"), int):
        project_data["id"] = str(project_data["id"])
    return project_data


class COMcheckClient:
    """High-level client for the COMcheck Web API.

    Provides user-friendly methods that accept Pydantic models as inputs
    and return either :class:`~comcheck_api.types.core_types.ComBuilding`
    models, primitives, or raw dicts depending on the operation.

    Can be used as a context manager to ensure the underlying HTTP
    connection is closed::

        with COMcheckClient(api_key="your-key") as client:
            project = client.get_project("123")

    Example:
        ```python
        client = COMcheckClient(api_key="your-key")
        projects = client.list_projects()
        project = client.get_project(projects[0]["_id"])
        client.close()
        ```
    """

    def __init__(self, api_key: Optional[str] = None) -> None:
        """Initialize COMcheck client.

        Args:
            api_key: Optional API key for authentication. Can be set later with set_api_key()
        """
        self._api_service: Optional[COMCheckApiService] = None
        if api_key:
            self.set_api_key(api_key)

    def set_api_key(self, api_key: str) -> None:
        """Set the API key and initialize the API service.

        Args:
            api_key: API key for authentication

        Raises:
            ValueError: If API key is not provided
        """
        if not api_key:
            raise ValueError("API key is required.")
        self._api_service = COMCheckApiService(api_key)

    @property
    def _service(self) -> COMCheckApiService:
        """Get the API service instance.

        Returns:
            COMCheckApiService instance

        Raises:
            RuntimeError: If API key has not been set
        """
        if self._api_service is None:
            raise RuntimeError(
                "API key not set. Call set_api_key() before using the client."
            )
        return self._api_service

    @overload
    def get_project(
        self,
        project_id: str,
        mode: Literal["python"] = "python",
    ) -> Optional["ComBuilding"]: ...

    @overload
    def get_project(
        self,
        project_id: str,
        mode: Literal["json"],
    ) -> Optional[Dict[str, Any]]: ...

    def get_project(
        self,
        project_id: str,
        mode: Literal["python", "json"] = "python",
    ) -> Optional[Union["ComBuilding", Dict[str, Any]]]:
        """Fetch a single project by ID.

        Args:
            project_id: The project ID to retrieve.
            mode: ``"python"`` returns a ``ComBuilding`` model; ``"json"`` returns a raw dict.

        Returns:
            The project as a ``ComBuilding`` or dict.

        Raises:
            COMCheckHTTPError: With status ``403`` if the project doesn't exist
                or you don't have access to it (the API doesn't tell them
                apart), or ``400`` if the project ID isn't a positive integer.
            COMCheckConnectionError: If the API can't be reached.
        """
        resp = self._service.get_project(project_id)
        data = resp.get("data")
        return self._parse_data(data, mode)

    def list_projects(self) -> List[Dict[str, Any]]:
        """Get a list of all projects.

        Returns:
            API response data as list of project dictionaries
        """
        return self._service.get_project_list().get("data", [])

    # TODO: return of update_project should be ComBuilding
    @overload
    def update_project(
        self,
        project_id: str,
        project_data: ComBuilding,
        mode: Literal["python"] = "python",
    ) -> Optional["ComBuilding"]: ...

    @overload
    def update_project(
        self,
        project_id: str,
        project_data: ComBuilding,
        mode: Literal["json"],
    ) -> Optional[Dict[str, Any]]: ...

    def update_project(
        self,
        project_id: str,
        project_data: ComBuilding,
        mode: Literal["python", "json"] = "python",
    ) -> ComBuilding | dict[str, Any] | None:
        """Update a project by ID.

        The existing project is fetched first to preserve server-assigned IDs
        and the ``userProject`` reference.  Envelope component IDs that are
        ``None`` (auto-generated by Pydantic) are stripped before submission.

        For fan systems that use ``FAN_SYSTEM_MOTOR_BRAKE_HP``, each fan's
        ``brakeHp`` and ``maxNameplateHp`` are calculated from its
        ``designBrakeHp`` before saving, as COMcheck Web does (see
        :meth:`update_fan_maximum_allowable_hp`). The report and compliance
        check don't calculate them, and a fan without them fails ("Nameplate
        HP is greater than max nameplate hp"). ``project_data`` itself isn't
        changed. If the calculation fails, a ``UserWarning`` says so and the
        project is saved without it.

        Args:
            project_id: The project ID to update.
            project_data: A ``ComBuilding`` model with the desired state.
            mode: ``"python"`` returns a ``ComBuilding`` model;
                ``"json"`` returns a raw dict.

        Returns:
            The refreshed project after the update, in the requested format.

        Raises:
            COMCheckProjectNotFoundError: If the API returns no data for the
                existing project.
            COMCheckHTTPError: With status ``403`` if the project doesn't exist
                or you don't have access to it, as for :meth:`get_project`.
            COMCheckConnectionError: If the API can't be reached.
        """
        # Get existing project
        old_project = self.get_project(project_id, mode="json")

        if not old_project:
            raise COMCheckProjectNotFoundError(project_id)

        project_data = self._with_fan_maximum_allowable_hp(project_data)
        project_data_json = _project_payload(project_data)

        # Preserve user project reference
        user_project = old_project["userProject"]
        project_data_json["userProject"] = user_project

        # Preserve IDs from existing project. A project saved before a section
        # existed (e.g. renewables) has that section stored as null; send it
        # without an id so the backend creates it.
        for section in [
            "envelope",
            "lighting",
            "hvac",
            "control",
            "project",
            "location",
            "renewable",
        ]:
            old_section = old_project.get(section)
            if isinstance(old_section, dict) and isinstance(
                project_data_json.get(section), dict
            ):
                project_data_json[section]["id"] = old_section.get("id")
        project_data_json["id"] = old_project["id"]

        # TODO: need to verify if other componets also need to remove None IDs (auto-generated through pydantic )
        # Remove None IDs from envelope components
        if "envelope" in project_data_json:
            envelope = project_data_json["envelope"]
            for component_type in [
                "roof",
                "agWall",
                "bgWall",
                "floor",
                "skylight",
                "window",
                "door",
            ]:
                if component_type in envelope and isinstance(
                    envelope[component_type], list
                ):
                    for component in envelope[component_type]:
                        if isinstance(component, dict) and component.get("id") is None:
                            component.pop("id", None)
                        # Also remove None IDs from nested components (skylights in roofs, windows/doors in walls)
                        if component_type == "roof" and "skylight" in component:
                            for skylight in component.get("skylight", []):
                                if (
                                    isinstance(skylight, dict)
                                    and skylight.get("id") is None
                                ):
                                    skylight.pop("id", None)
                        elif component_type in ["agWall", "bgWall"]:
                            for nested_type in ["window", "door", "thermalBridge"]:
                                if nested_type in component:
                                    for nested in component.get(nested_type, []):
                                        if (
                                            isinstance(nested, dict)
                                            and nested.get("id") is None
                                        ):
                                            nested.pop("id", None)

        self._service.update_project(project_id, project_data_json).get("data")

        # It's necessary that we call return get_project instead of what's returned from
        # the service's update project due to interiorLightingSpace not being updated correctly
        # when returned from the update call
        return self.get_project(project_id=project_id, mode=mode)

    def _with_fan_maximum_allowable_hp(self, project: ComBuilding) -> ComBuilding:
        """Return ``project`` with brake HP fans' calculated HP values filled in.

        Works on a copy when there's anything to calculate, so the caller's
        project isn't changed. A fan system whose calculation fails is left
        as it is, with a ``UserWarning``.
        """
        hvac = getattr(project, "hvac", MISSING)
        fan_systems = getattr(hvac, "fanSystem", None) if hvac is not MISSING else None
        if not fan_systems or fan_systems is MISSING:
            return project

        def needs_calculation(fan_system: FanSystem) -> bool:
            if (
                fan_system.complyMethod
                != FanSystemComplianceMethodOptions.FAN_SYSTEM_MOTOR_BRAKE_HP
            ):
                return False
            fans = [] if fan_system.fan is MISSING else (fan_system.fan or [])
            return any(
                fan.designBrakeHp is not MISSING and fan.designBrakeHp for fan in fans
            )

        descriptions = [
            fan_system.description
            for fan_system in fan_systems
            if needs_calculation(fan_system)
        ]
        if not descriptions:
            return project
        updated = project.model_copy(deep=True)
        for description in descriptions:
            try:
                updated = self.update_fan_maximum_allowable_hp(updated, description)
            except (COMCheckAPIError, ValueError) as error:
                warnings.warn(
                    f"Couldn't calculate brakeHp and maxNameplateHp for fan system "
                    f"'{description}' before saving: {error}. The project is saved "
                    "without them, and its brake HP fans fail until they're set "
                    "(call update_fan_maximum_allowable_hp).",
                    UserWarning,
                    stacklevel=3,
                )
        return updated

    def _parse_data(self, data, mode):
        """Convert raw API data to the requested output format.

        Args:
            data: Raw dict from the API response, or ``None``.
            mode: ``"python"`` wraps data in a ``ComBuilding``; ``"json"`` returns it as-is.

        Returns:
            A ``ComBuilding``, a raw dict, or ``None`` if ``data`` is ``None``.
        """
        if data is None:
            return None
        if mode == "python":
            return ComBuilding(**data)
        return data

    def update_uvalues(self, project: ComBuilding) -> ComBuilding:
        """Calculate assembly u-values and update the project in place.

        Sends the project ``location`` and the envelope assembly lists
        (``{"location": ..., "agWall": [...], "roof": [...], ...}``, see
        :data:`UVALUE_ASSEMBLY_LISTS`) to the bulk u-value endpoint and writes the returned values back onto the matching
        ``agWall``, ``bgWall``, ``roof``, and ``floor`` components (matched by
        ``assemblyType``). Only these assembly types receive calculated
        u-values; ``effectiveUFactor`` applies to ``agWall`` only. The
        location is required because the required u-values depend on the
        climate zone.

        Each ``agWall`` and ``bgWall`` needs a ``wallType``, each ``roof`` a
        ``roofType`` and each ``floor`` a ``floorType``. Each ``bgWall`` also
        needs a ``wallHeight`` above 0, and each slab-on-grade floor an
        ``insulationPosition``: without them the engine calculates a U-factor
        of 0, which would pass compliance.

        Assemblies with an "other" type (``OTHER_AG_WALL``, ``OTHER_BG_WALL``,
        ``OTHER_ROOF``, ``OTHER_FLOOR``) keep their ``propUValue`` and
        ``effectiveUFactor``: their U-factor is entered by the user, and the
        endpoint returns 0 for them.

        Args:
            project: The project whose envelope u-values should be refreshed.

        Returns:
            The same ``project`` instance, with u-values updated.

        Raises:
            ValueError: If an ``agWall``, ``bgWall``, ``roof`` or ``floor`` has
                no type, a ``bgWall`` has a ``wallHeight`` of 0, or a
                slab-on-grade floor has no ``insulationPosition``. Nothing is
                sent to the API.
        """
        _require_uvalue_inputs(project)
        energy_code = str(project.control.code)
        envelope = project.envelope.model_dump(mode="json")
        request_data = {"location": project.location.model_dump(mode="json")}
        request_data.update({key: envelope[key] for key in UVALUE_ASSEMBLY_LISTS})
        updated_assembly_uvalues = self._service.assemblies_uvalue(
            request_data, energy_code
        )["data"]

        type_fields = dict(UVALUE_TYPE_FIELDS)

        def _apply(components, key: str, effective: bool = False) -> None:
            results = {
                uvalue["assemblyType"]: uvalue
                for uvalue in updated_assembly_uvalues.get(key, [])
            }
            for component in components:
                assembly_type = getattr(component, type_fields[key], None)
                if _enum_value(assembly_type) in USER_ENTERED_UVALUE_TYPES:
                    continue
                uvalue = results.get(component.assemblyType)
                if uvalue is None:
                    continue
                prop_uvalue = _optional_float(uvalue.get("propUValue"))
                if prop_uvalue is not None:
                    component.propUValue = prop_uvalue
                if effective:
                    effective_ufactor = _optional_float(uvalue.get("effectiveUFactor"))
                    if effective_ufactor is not None:
                        component.effectiveUFactor = effective_ufactor

        _apply(project.envelope.agWall, "agWall", effective=True)
        _apply(project.envelope.bgWall, "bgWall")
        _apply(project.envelope.roof, "roof")
        _apply(project.envelope.floor, "floor")

        return project

    def calculate_interior_space_allowed_wattage(
        self,
        project: ComBuilding,
        area_description: str,
        energy_code: Optional[str] = None,
    ) -> Any:
        """Calculate allowed wattage for a single interior lighting space.

        Sends the whole project; the space is selected by its
        ``areaDescription`` and must exist in
        ``project.lighting.wholeBldgUse[].activityUse[]``.

        Args:
            project: The project containing the interior space.
            area_description: The ``areaDescription`` of the interior space
                (``InteriorSpace``) to calculate allowed wattage for.
            energy_code: The energy code for the api end point path.
                Defaults to ``project.control.code``.

        Returns:
            A dict with the calculated wattage, e.g.
            ``{"spaceAllowedWattage": 560}``.
        """
        project_data = _project_payload_with_string_id(project)
        response = self._service.interior_space_allowed_wattage(
            project_data,
            energy_code or str(project.control.code),
            area_description,
        )
        return response.get("data")

    def calculate_interior_spaces_allowed_wattage(
        self, project: ComBuilding, energy_code: Optional[str] = None
    ) -> Any:
        """Calculate allowed wattage for every interior lighting space in a project.

        Sends the whole project; allowed wattage is returned for every
        interior space in ``project.lighting.wholeBldgUse[].activityUse[]``.

        Args:
            project: The project containing the interior spaces.
            energy_code: The energy code for the api end point path.
                Defaults to ``project.control.code``.

        Returns:
            A dict keyed by each interior space's ``areaDescription``, e.g.
            ``{"Test Space": 610}``.
        """
        project_data = _project_payload_with_string_id(project)
        response = self._service.interior_spaces_allowed_wattage(
            project_data, energy_code or str(project.control.code)
        )
        return response.get("data")

    def calculate_hvac_system_efficiency(
        self,
        hvac_systems: Union[HVACSystem, List[HVACSystem]],
        energy_code: str,
        hvac_name: Optional[str] = None,
    ) -> Dict[str, HVACSystemEfficiency]:
        """Calculate efficiency requirements for HVAC systems.

        Args:
            hvac_systems: A single ``HVACSystem`` or a list of them.
            energy_code: The energy code to use.
            hvac_name: Optional name to match a system description.

        Returns:
            A dict keyed by system description, with efficiency requirements.

        Raises:
            ValueError: If a list contains duplicate descriptions.
        """
        systems = [hvac_systems] if not isinstance(hvac_systems, list) else hvac_systems
        if len(systems) > 1:
            descriptions = [s.description for s in systems]
            if len(descriptions) != len(set(descriptions)):
                raise ValueError("All HVAC system descriptions must be unique")

        if hvac_name:
            descriptions = [s.description for s in systems]
            if hvac_name not in descriptions:
                raise ValueError(
                    f"hvac_name '{hvac_name}' does not match any system description"
                )

        hvac_data = (
            [s.model_dump(mode="json") for s in systems]
            if len(systems) > 1
            else systems[0].model_dump(mode="json")
        )
        result = self._service.hvac_system_efficiency(hvac_data, energy_code, hvac_name)
        data = result.get("data") or {}
        return {
            desc: HVACSystemEfficiency.model_validate(eff) for desc, eff in data.items()
        }

    def validate_hvac_system_economizer(
        self, hvac_system: HVACSystem, energy_code: str
    ) -> EconomizerValidation:
        """Validate economizer requirements for an HVAC system.

        Args:
            hvac_system: The HVAC system to validate.
            energy_code: The energy code to use.

        Returns:
            Economizer validation results.

        Raises:
            ValueError: If the HVAC system description is empty.
        """
        if not hvac_system.description or not hvac_system.description.strip():
            raise ValueError("HVAC system description cannot be empty")

        hvac_data = hvac_system.model_dump(mode="json")
        result = self._service.hvac_system_economizers_validation(
            hvac_data, energy_code
        )
        data = result.get("data") or {}
        # The endpoint returns the validation fields directly in ``data``.
        # Also accept the older shape, keyed by system description.
        if data and all(isinstance(value, dict) for value in data.values()):
            data = data.get(hvac_system.description) or next(iter(data.values()))
        return EconomizerValidation.model_validate(data)

    def calculate_fan_pressure_drop_credit(
        self, credit: FanSystemPressureDropCredits, energy_code: str
    ) -> float:
        """Calculate pressure drop credit for a fan system.

        Args:
            credit: The pressure drop credit to calculate. The ``type`` field
                must be set and cannot be ``PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED``.
            energy_code: The energy code to use.

        Returns:
            The calculated pressure drop credit value.

        Raises:
            ValueError: If the credit type is unset or unspecified.
            COMCheckAPIError: If the response has no ``pressureDropCredit``.
        """
        if not credit.type or credit.type == "PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED":
            raise ValueError(
                "Credit type must be set and cannot be PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED"
            )

        # Dump the credit without the type field
        credit_dict = _without_null_credit_inputs(credit.model_dump(mode="json"))
        credit_type = credit_dict.pop("type", None)

        result = self._service.fan_pressure_drop_credit(
            credit_dict, energy_code, credit_type
        )
        data = result.get("data") or {}
        if data.get("pressureDropCredit") is None:
            raise COMCheckAPIError("No pressureDropCredit returned from the API")
        return float(data["pressureDropCredit"])

    def check_fan_system_compliance(
        self, fan_system: FanSystem, energy_code: str
    ) -> FanSystemComplianceResult:
        """Check compliance for a fan system.

        The endpoint fails with a server error when ``fanSystemKey`` is
        missing, so a fan system without one is sent with a generated key.
        ``fan_system`` itself is not changed.

        Args:
            fan_system: The fan system to check.
            energy_code: The energy code to use.

        Returns:
            Fan system compliance results.
        """
        fan_system_data = fan_system.model_dump(mode="json")
        if not fan_system_data.get("fanSystemKey"):
            fan_system_data["fanSystemKey"] = str(uuid4())
        if fan_system_data.get("pressureDropCredits"):
            fan_system_data["pressureDropCredits"] = [
                _without_null_credit_inputs(credit)
                for credit in fan_system_data["pressureDropCredits"]
            ]
        result = self._service.fan_system_compliance(fan_system_data, energy_code)
        data = result.get("data") or {}
        return FanSystemComplianceResult.model_validate(data)

    def _fan_maximum_allowable_hp_data(
        self, fan: Fan, energy_code: str
    ) -> Dict[str, Any]:
        """Call the maximum-allowable-hp endpoint and return its ``data``.

        The endpoint takes ``designBrakeHp`` (BHP at system design
        conditions) and fails with a server error when ``brakeHp`` is absent.
        ``brakeHp`` is calculated, not an input, so it's always sent as ``0``
        and a stored value doesn't change the result. The response holds
        ``brakeHp`` (the maximum BHP) and ``maxNameplateHp`` (the largest
        motor allowed for it).
        """
        design_brake_hp = getattr(fan, "designBrakeHp", None)
        if design_brake_hp is None or design_brake_hp is MISSING:
            raise ValueError(
                f"Fan '{fan.description}' needs designBrakeHp to calculate maximum allowable HP"
            )
        # brakeHp is calculated, not an input, so the stored value isn't sent.
        fan_data = {"designBrakeHp": design_brake_hp, "brakeHp": 0.0}
        result = self._service.fan_maximum_allowable_hp(fan_data, energy_code)
        data = result.get("data") or {}
        for field in ("maxNameplateHp", "brakeHp"):
            if data.get(field) is None:
                raise COMCheckAPIError(f"No {field} returned from the API")
        return data

    def calculate_fan_maximum_allowable_hp(self, fan: Fan, energy_code: str) -> float:
        """Calculate the maximum motor nameplate horsepower for a fan.

        Only ``designBrakeHp`` is used (``brakeHp`` is sent as ``0``). To also
        get the calculated ``brakeHp``, call
        :meth:`update_fan_maximum_allowable_hp`.

        Args:
            fan: The fan to calculate for. ``designBrakeHp`` must be set.
            energy_code: The energy code to use.

        Returns:
            The maximum nameplate horsepower.

        Raises:
            ValueError: If ``designBrakeHp`` is not set.
            COMCheckAPIError: If the response has no ``maxNameplateHp`` or
                ``brakeHp``.
        """
        data = self._fan_maximum_allowable_hp_data(fan, energy_code)
        return float(data["maxNameplateHp"])

    @staticmethod
    def _find_fan_system(
        project: ComBuilding, fan_system_description: str
    ) -> FanSystem:
        """Return the fan system in ``project`` with the given description.

        Raises:
            ValueError: If hvac is missing or the fan system is not found.
        """
        if project.hvac is MISSING or not project.hvac:
            raise ValueError("Project has no hvac data")
        for fan_system in project.hvac.fanSystem or []:
            if fan_system.description == fan_system_description:
                return fan_system
        raise ValueError(f"Fan system '{fan_system_description}' not found in project")

    def update_fan_system_compliance(
        self, project: ComBuilding, fan_system_description: str
    ) -> ComBuilding:
        """Calculate fan system compliance and update the project in place.

        Sends the fan system to the compliance endpoint and writes the returned
        values back onto the matching fan system in ``project.hvac.fanSystem``
        (matched by ``description``).

        Args:
            project: The project whose fan system should be updated.
            fan_system_description: The description of the fan system to update.

        Returns:
            The same ``project`` instance, with compliance fields updated.

        Raises:
            ValueError: If hvac is missing or the fan system is not found.
        """
        fan_system = self._find_fan_system(project, fan_system_description)

        energy_code = str(project.control.code)
        compliance = self.check_fan_system_compliance(fan_system, energy_code)

        results = {
            field: getattr(compliance, field)
            for field in (
                "complies",
                "complianceMessage",
                "complyMethod",
                "hasPressureDropCredits",
            )
            if getattr(compliance, field) is not None
        }
        # Revalidate the merged fan system — plain setattr skips Pydantic
        # validation, so values from the API would not be converted to the
        # field types (e.g. complyMethod to its enum).
        updated_fan_system = FanSystem.model_validate(
            {**fan_system.model_dump(mode="python"), **results}
        )
        # _find_fan_system found fan_system in this list, so it is not None.
        fan_systems = project.hvac.fanSystem or []
        fan_systems[fan_systems.index(fan_system)] = updated_fan_system

        return project

    def update_fan_pressure_drop_credits(
        self, project: ComBuilding, fan_system_description: str
    ) -> ComBuilding:
        """Calculate pressure drop credits and update the project in place.

        For each credit in the fan system's ``pressureDropCredits`` list,
        calculates the credit value and writes it back to
        ``pressureDropCredit`` on that credit.

        Args:
            project: The project whose fan system should be updated.
            fan_system_description: The description of the fan system to update.

        Returns:
            The same ``project`` instance, with pressure drop credit values updated.

        Raises:
            ValueError: If hvac is missing or the fan system is not found.
        """
        fan_system = self._find_fan_system(project, fan_system_description)

        energy_code = str(project.control.code)

        credits = fan_system.pressureDropCredits
        if credits is MISSING or not credits:
            credits = []
        for credit in credits:
            if credit.type and credit.type != "PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED":
                credit_value = self.calculate_fan_pressure_drop_credit(
                    credit, energy_code
                )
                credit.pressureDropCredit = credit_value

        return project

    def update_fan_maximum_allowable_hp(
        self, project: ComBuilding, fan_system_description: str
    ) -> ComBuilding:
        """Calculate brake HP and maximum nameplate HP for each fan and update the project in place.

        These values only apply to fan systems that use the
        ``FAN_SYSTEM_MOTOR_BRAKE_HP`` compliance method, which fails until
        ``brakeHp`` is set. For any other method a ``UserWarning`` is emitted
        and the project is returned unchanged, without calling the API.

        For each fan in the fan system with a ``designBrakeHp`` above 0, sends
        ``designBrakeHp`` to the maximum-allowable-hp endpoint and writes both returned values back onto the fan:

        - ``brakeHp``: the maximum BHP, calculated from ``designBrakeHp``. It
          doesn't need to be entered, and a stored value isn't sent.
        - ``maxNameplateHp``: the largest motor nameplate HP allowed for that
          brake HP.

        Fans without ``designBrakeHp``, or with ``designBrakeHp`` 0, are skipped.

        Args:
            project: The project whose fan system should be updated.
            fan_system_description: The description of the fan system to update.

        Returns:
            The same ``project`` instance, with fan brake HP and maximum HP
            values updated.

        Raises:
            ValueError: If hvac is missing or the fan system is not found.
            COMCheckAPIError: If the response has no ``maxNameplateHp`` or
                ``brakeHp``.
        """
        fan_system = self._find_fan_system(project, fan_system_description)
        if (
            fan_system.complyMethod
            != FanSystemComplianceMethodOptions.FAN_SYSTEM_MOTOR_BRAKE_HP
        ):
            warnings.warn(
                f"Fan system '{fan_system_description}' uses compliance method "
                f"{fan_system.complyMethod}; brake HP and maximum nameplate HP only "
                "apply to FAN_SYSTEM_MOTOR_BRAKE_HP fan systems, so no fans were updated.",
                UserWarning,
                stacklevel=2,
            )
            return project
        energy_code = str(project.control.code)

        fans = fan_system.fan
        if fans is MISSING or not fans:
            fans = []
        for fan in fans:
            if fan.designBrakeHp is MISSING or not fan.designBrakeHp:
                continue
            data = self._fan_maximum_allowable_hp_data(fan, energy_code)
            fan.brakeHp = float(data["brakeHp"])
            fan.maxNameplateHp = float(data["maxNameplateHp"])

        return project

    def calculate_plant_efficiency(
        self,
        plants: Union[HVACPlant, List[HVACPlant]],
        energy_code: str,
        plant_name: Optional[str] = None,
    ) -> Dict[str, PlantEfficiency]:
        """Calculate efficiency requirements for HVAC plants.

        Args:
            plants: A single ``HVACPlant`` or a list of them.
            energy_code: The energy code to use.
            plant_name: Optional name to match a plant description.

        Returns:
            A dict keyed by plant description, with efficiency requirements.

        Raises:
            ValueError: If a list contains duplicate descriptions.
        """
        plant_list = [plants] if not isinstance(plants, list) else plants
        if len(plant_list) > 1:
            descriptions = [p.description for p in plant_list]
            if len(descriptions) != len(set(descriptions)):
                raise ValueError("All plant descriptions must be unique")

        if plant_name:
            descriptions = [p.description for p in plant_list]
            if plant_name not in descriptions:
                raise ValueError(
                    f"plant_name '{plant_name}' does not match any plant description"
                )

        plant_data = (
            [p.model_dump(mode="json") for p in plant_list]
            if len(plant_list) > 1
            else plant_list[0].model_dump(mode="json")
        )
        result = self._service.plant_efficiency(plant_data, energy_code, plant_name)
        data = result.get("data") or {}
        return {desc: PlantEfficiency.model_validate(eff) for desc, eff in data.items()}

    def calculate_water_heater_efficiency(
        self,
        water_heaters: Union[
            ServiceWaterHeatingSystem, List[ServiceWaterHeatingSystem]
        ],
        energy_code: str,
        water_heater_name: Optional[str] = None,
    ) -> Dict[str, WaterHeaterEfficiency]:
        """Calculate efficiency requirements for water heater systems.

        Args:
            water_heaters: A single ``ServiceWaterHeatingSystem`` or a list of them.
            energy_code: The energy code to use.
            water_heater_name: Optional name to match a system description.

        Returns:
            A dict keyed by system description, with efficiency requirements.

        Raises:
            ValueError: If a list contains duplicate descriptions.
        """
        systems = (
            [water_heaters] if not isinstance(water_heaters, list) else water_heaters
        )
        if len(systems) > 1:
            descriptions = [s.description for s in systems]
            if len(descriptions) != len(set(descriptions)):
                raise ValueError("All water heater descriptions must be unique")

        if water_heater_name:
            descriptions = [s.description for s in systems]
            if water_heater_name not in descriptions:
                raise ValueError(
                    f"water_heater_name '{water_heater_name}' does not match any system description"
                )

        swh_data = (
            [s.model_dump(mode="json") for s in systems]
            if len(systems) > 1
            else systems[0].model_dump(mode="json")
        )
        result = self._service.water_heater_efficiency(
            swh_data, energy_code, water_heater_name
        )
        data = result.get("data") or {}
        return {
            desc: WaterHeaterEfficiency.model_validate(eff)
            for desc, eff in data.items()
        }

    def calculate_energy_credits(self, project: ComBuilding) -> EnergyCreditResult:
        """Calculate the proposed and required energy credits of a project.

        Sends the project to the update-energy-credits endpoint. Nothing is
        written back to the project — the project model has no fields for
        calculated credits.

        Args:
            project: The project whose energy credits should be calculated.

        Returns:
            The credits achieved per building area and credit type, the proposed
            and required totals, and any warnings and user alerts.
        """
        project_data = _project_payload(project)
        credits = self._service.update_energy_credits(project_data).get("data") or {}
        return EnergyCreditResult.model_validate(credits)

    def calculate_single_energy_credit(
        self,
        project: ComBuilding,
        building_area_key: str,
        energy_credit: EfficiencyPackage,
    ) -> EnergyCreditResult:
        """Calculate the credits one energy credit earns on its own.

        Use this to check how many credits a credit is worth before (or
        instead of) combining it with others. The calculation runs on a copy
        of the project in which ``energy_credit`` is the only credit: all
        ``efficiencyPackages`` are replaced by it, and all other project data
        is kept. ``project`` is not modified, and the credit does not need to
        be in it already.

        Args:
            project: The project the credit applies to.
            building_area_key: The key of the building area (``WholeBldgUse.key``)
                that gets the credit.
            energy_credit: The EfficiencyPackage to calculate. ``type`` selects
                the credit; set the inputs that credit needs.

        Returns:
            The result of the calculation. ``proposed`` (or
            ``proposedRenewableAndLoadMgmt`` for renewable and load management
            credits) is the credit's value, weighted by the building area's
            share of the gross floor area. ``warnings`` report missing inputs.

        Raises:
            ValueError: If the building area is not found.
        """
        trial_project = project.model_copy(deep=True)
        trial_project.efficiencyPackages = []
        trial_project = add_energy_credit_to_project(
            trial_project, building_area_key, energy_credit
        )
        return self.calculate_energy_credits(trial_project)

    def area_for_renewable(self, project: ComBuilding) -> ComBuilding:
        """Calculate renewable area metrics and update the project in place.

        Sends the project to the area-for-renewable endpoint and writes the
        returned ``largestThreeFloorArea`` and ``roofAreaForRenewable`` values
        back onto ``project.renewable``.

        Args:
            project: The project whose renewable area metrics should be refreshed.

        Returns:
            The same ``project`` instance, with renewable area metrics updated.
        """
        project_data = _project_payload_with_string_id(project)
        areas = self._service.area_for_renewable(project_data).get("data") or {}

        renewable = project.renewable
        renewable.largestThreeFloorArea = _optional_float(
            areas.get("largestThreeFloorArea")
        )
        renewable.roofAreaForRenewable = _optional_float(
            areas.get("roofAreaForRenewable")
        )
        return project

    def renewable_capacity(self, project: ComBuilding) -> ComBuilding:
        """Calculate renewable capacity and update the project in place.

        Sends the project to the renewable-capacity endpoint and writes the
        returned values back onto ``project.renewable``:

        - ``requiredRenewableCapacity`` → ``requiredCapacity``
        - ``proposedRenewableCapacity`` → ``proposedCapacity``
        - ``requiredOffsiteRenewableProcurementEnergy`` →
          ``requiredOffsiteRenewableEnergy``
        - ``proposedOffsiteRenewableProcurementEnergy`` →
          ``proposedOffsiteRenewableEnergy``

        The endpoint's ``renewableComplianceStatus`` has no field on the
        project model and is not written back.

        Args:
            project: The project whose renewable capacity should be refreshed.

        Returns:
            The same ``project`` instance, with renewable capacity updated.
        """
        project_data = _project_payload_with_string_id(project)
        capacity = self._service.renewable_capacity(project_data).get("data") or {}

        renewable = project.renewable
        renewable.requiredCapacity = _optional_float(
            capacity.get("requiredRenewableCapacity")
        )
        renewable.proposedCapacity = _optional_float(
            capacity.get("proposedRenewableCapacity")
        )
        renewable.requiredOffsiteRenewableEnergy = _optional_float(
            capacity.get("requiredOffsiteRenewableProcurementEnergy")
        )
        renewable.proposedOffsiteRenewableEnergy = _optional_float(
            capacity.get("proposedOffsiteRenewableProcurementEnergy")
        )
        return project

    def set_renewable_exception(
        self,
        project: ComBuilding,
        renewable_exception: RenewableExceptionOptions,
    ) -> ComBuilding:
        """Set the renewable exception and refresh renewable capacity in place.

        The capacity fields depend on the exception, so this applies
        :func:`~comcheck_api.project_operations.project_renewable_operations.set_renewable_exception_in_project`
        and then calls :meth:`renewable_capacity`. ``project`` is only changed
        if the API call succeeds.

        Args:
            project: The project to update.
            renewable_exception: A :class:`~comcheck_api.types.core_types.RenewableExceptionOptions`
                value. Must not be ``NoneType_None``.

        Returns:
            The same ``project`` instance, with the exception set and renewable
            capacity updated.

        Raises:
            TypeError: If renewable_exception is not a RenewableExceptionOptions member.
            ValueError: If renewable_exception is NoneType_None.
        """
        updated_project = set_renewable_exception_in_project(
            project, renewable_exception
        )
        self.renewable_capacity(updated_project)
        project.renewable = updated_project.renewable
        return project

    def start_run_simulation(
        self, project: ComBuilding, project_id: Optional[int] = None
    ) -> str:
        """Start a compliance simulation run for a project.

        The envelope u-values are always refreshed first with
        :meth:`update_uvalues`, which writes them onto ``project``. If
        *project_id* is supplied the project is then persisted via
        :meth:`update_project` before the simulation is launched.

        Args:
            project: The project data to simulate.
            project_id: Optional server-side project ID.  When given, the
                project is saved before the simulation starts.

        Returns:
            The simulation session ID to pass to
            :meth:`wait_for_simulation_result` (or to
            :meth:`get_simulation_status` and :meth:`get_simulation_result`).

        Raises:
            COMCheckSimulationError: If the API returns no session data.
            ValueError: If an assembly lacks an input its U-factor needs
                (from :meth:`update_uvalues`).
        """
        logger = logging.getLogger(__name__)

        # Always refresh the calculated assembly u-values before simulating.
        project = self.update_uvalues(project)

        if project_id:
            logger.info("Updating project: %s", project_id)
            # update_project only returns None when the API returns no project
            # data, which doesn't happen after a successful save.
            project = self.update_project(str(project_id), project)  # type: ignore[assignment]

        project_data = _project_payload(project)
        run_result = self._service.start_run_simulation(project_data)
        if run_result.data is None:
            raise COMCheckSimulationError(
                "Simulation start failed: no session data returned"
            )
        return run_result.data.sessionId

    def get_simulation_status(self, session_id: str) -> Dict[str, Any]:
        """Get the status of a running or completed simulation.

        Args:
            session_id: The session ID returned by :meth:`start_run_simulation`.

        Returns:
            A dict containing ``sessionId``, ``status``, and optional
            ``message``. ``status`` is one of the values defined in
            :class:`comcheck_api.types.SimulationStatus`. Terminal
            values are ``"SUCCESS"`` and ``"FAILED"``. ``"FAILED"`` with
            exactly the message
            :data:`~comcheck_api.types.SIMULATION_NOT_COMPLIANT_MESSAGE`
            means the envelope doesn't comply (a 90.1 rating below -5%) and
            the result has its rating; any other ``"FAILED"`` message is an
            error. ``"SUCCESS"`` means the simulation finished, not that the
            envelope complies. :meth:`wait_for_simulation_result` handles
            this for you.

        Raises:
            COMCheckSimulationError: If the status cannot be retrieved.
        """
        status_response = self._service.get_simulation_status(session_id)
        if status_response.data is None:
            raise COMCheckSimulationError(
                f"Failed to get simulation status for session {session_id}"
            )
        return status_response.data.model_dump(mode="json")

    def get_simulation_result(self, session_id: str) -> Dict[str, Any]:
        """Get the result metrics of a completed simulation.

        Args:
            session_id: The session ID returned by :meth:`start_run_simulation`.

        Returns:
            A dict containing ``sessionId``, ``performanceRating``,
            ``energyCreditPerformanceRating``, ``proposedBpf``, and
            ``baselineBpf``. Each value except ``sessionId`` is ``None``
            until the simulation saves it; for a project that doesn't comply
            the ratings are saved a moment after the ``"FAILED"`` status, so
            fetch again while ``performanceRating`` is ``None``. For codes
            based on IECC 2024 only ``energyCreditPerformanceRating`` is
            calculated, and the others are 0.

        Raises:
            COMCheckSimulationError: If the result cannot be retrieved.
        """
        result_response = self._service.get_simulation_result(session_id)
        if result_response.data is None:
            raise COMCheckSimulationError(
                f"Failed to get simulation result for session {session_id}"
            )
        return result_response.data.model_dump(mode="python")

    def wait_for_simulation_result(
        self,
        session_id: str,
        timeout: float = 900,
        interval: float = 5,
    ) -> Dict[str, Any]:
        """Wait for a simulation to finish and return its result.

        Polls :meth:`get_simulation_status` every *interval* seconds until
        the status is ``"SUCCESS"`` or ``"FAILED"``, then returns
        :meth:`get_simulation_result` unchanged. There are three outcomes:

        - **Finished** (``"SUCCESS"``): returns the result with all the
          ratings. Finishing doesn't mean the envelope complies: check
          ``performanceRating``. The report passes the envelope at 0 or
          more. For codes based on IECC 2024 only
          ``energyCreditPerformanceRating`` is calculated.
        - **Doesn't comply** (``"FAILED"`` with the message
          :data:`~comcheck_api.types.SIMULATION_NOT_COMPLIANT_MESSAGE`):
          returns the result. ``performanceRating`` is below -5% and
          ``energyCreditPerformanceRating`` is 0. The server saves these a
          moment after the status, so this waits until
          ``performanceRating`` is set.
        - **Error** (any other ``"FAILED"`` message): raises
          :class:`~comcheck_api.exceptions.COMCheckSimulationError` with the
          message.

        Args:
            session_id: The session ID returned by :meth:`start_run_simulation`.
            timeout: Seconds to wait in total before raising ``TimeoutError``.
                A simulation usually takes a few minutes.
            interval: Seconds between requests. Defaults to 5; don't poll
                faster than that.

        Returns:
            The :meth:`get_simulation_result` dict, unchanged.

        Raises:
            ValueError: If *timeout* or *interval* isn't greater than 0.
            COMCheckSimulationError: If the simulation ends with an error, or
                its status or result can't be retrieved.
            TimeoutError: If the result isn't ready within *timeout* seconds.
        """
        if timeout <= 0 or interval <= 0:
            raise ValueError("timeout and interval must be greater than 0")
        deadline = time.monotonic() + timeout

        def wait() -> None:
            if time.monotonic() + interval > deadline:
                raise TimeoutError(
                    f"Simulation {session_id} didn't finish within {timeout} s"
                )
            time.sleep(interval)

        while True:
            status = self.get_simulation_status(session_id)
            if status["status"] in (SimulationStatus.SUCCESS, SimulationStatus.FAILED):
                break
            wait()

        message = status.get("message")
        if (
            status["status"] == SimulationStatus.FAILED
            and message != SIMULATION_NOT_COMPLIANT_MESSAGE
        ):
            raise COMCheckSimulationError(
                f"Simulation {session_id} failed: {message or 'no message'}"
            )

        result = self.get_simulation_result(session_id)
        while result.get("performanceRating") is None:
            wait()
            result = self.get_simulation_result(session_id)
        return result

    def is_code_based_on(self, base_code: Any, code: Any) -> bool:
        """Return whether ``code`` is ``base_code`` or is based on it.

        The COMcheck Web API answers this, so state and local codes follow the
        code they're based on, for example::

            client.is_code_based_on("CEZ_90_1_2013", "CEZ_NYC2025_9012022")  # True
            client.is_code_based_on("CEZ_IECC2018", "CEZ_VT")  # True

        Each pair is asked once per client and cached.

        Args:
            base_code: The energy code to look for. An
                :class:`~comcheck_api.types.core_types.EnergyCodeOptions`
                member or its name.
            code: The energy code to check, such as ``project.control.code``.

        Returns:
            Whether ``code`` is ``base_code`` or is based on it. ``False`` when
            either is empty or ``base_code`` isn't a code COMcheck Web knows.

        Raises:
            COMCheckHTTPError: With status 400 when ``code`` isn't a COMcheck
                energy code.
        """
        base_code = str(_enum_value(base_code) or "")
        code = str(_enum_value(code) or "")
        if not base_code or not code:
            return False
        return self._service.is_code_based_on(base_code, code)

    def check_UA_compliance(self, project: ComBuilding) -> Any:
        """Check UA path compliance for a project.

        Emits a :class:`UserWarning` when the project has envelope
        assemblies and its energy code needs an air barrier compliance option
        (IECC-based codes) but
        ``envelope.airBarrierComplianceType`` is unset. Under IECC 2024 the
        envelope isn't evaluated without it.

        Args:
            project: The project data to evaluate.

        Returns:
            The compliance results payload returned by the API.
        """
        _warn_if_air_barrier_unset(project, self.is_code_based_on)
        project_data = _project_payload(project)
        response = self._service.check_UA_compliance(project_data)
        return response.get("data")

    def check_requirements(self, project: ComBuilding) -> Any:
        """Check the applicable requirements for a project.

        Args:
            project: The project data to evaluate.

        Returns:
            The requirements payload returned by the API.
        """
        project_data = _project_payload(project)
        response = self._service.check_requirements(project_data)
        return response.get("data")

    def generate_report(
        self,
        project: ComBuilding,
        envelope: bool = True,
        extlighting: bool = True,
        intlighting: bool = True,
        mechanical: bool = True,
        use_backstop_compliance: bool = False,
        download: bool = False,
        download_dir: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Generate a PDF report for a project.

        The report PDF is stored in S3; the API returns a presigned URL to
        download it. The URL is short-lived (expires within a few minutes).

        This method does not open the report in a browser — as a library it
        returns the report metadata and lets the caller decide what to do
        (e.g. ``webbrowser.open(report["url"])``, stream it onward, or save it
        via *download*).

        Emits a :class:`UserWarning`, like :meth:`check_UA_compliance`, when
        the project's energy code needs an air barrier compliance option that
        isn't set.

        For codes based on 90.1-2013, the envelope result of a new
        construction or addition comes from the envelope simulation, which this call doesn't run: it
        reads the project's ``performanceRating``. While that is ``None``, the
        report shows "Envelope TBD: Compliance results are out of date", and
        a :class:`UserWarning` says so. Run the simulation first
        (:meth:`start_run_simulation`, :meth:`wait_for_simulation_result`)
        and copy ``performanceRating`` and
        ``energyCreditPerformanceRating`` onto the project.

        The envelope performance energy credits
        (``EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE``,
        ``EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC`` and
        ``ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE``) are calculated from
        ``energyCreditPerformanceRating``, which also comes from the
        simulation. A :class:`UserWarning` says so when the project claims one
        while it's ``None``; the credit is then 0.

        Args:
            project: The project data to generate a report for.
            envelope: Whether to include the envelope section in the report.
            extlighting: Whether to include the exterior lighting section.
            intlighting: Whether to include the interior lighting section.
            mechanical: Whether to include the mechanical section.
            use_backstop_compliance: Whether to evaluate the report using
                backstop compliance (sent as ``useBackstopCompliance``).
            download: When ``True``, fetch the PDF from the presigned URL and
                save it using the server-provided ``fileName``.
            download_dir: Directory to save the PDF into when *download* is
                ``True``. Defaults to the user's ``~/Downloads`` folder.

        Returns:
            The report metadata dict with ``url`` (the presigned S3 URL),
            ``expires``, and ``fileName``.

        Raises:
            httpx.HTTPStatusError: If *download* is ``True`` and the PDF
                can't be downloaded from the presigned URL.
        """
        _warn_if_air_barrier_unset(project, self.is_code_based_on)
        _warn_if_simulation_not_run(project, self.is_code_based_on)
        _warn_if_energy_credit_simulation_not_run(project, self.is_code_based_on)
        report_data = {
            "building": _project_payload(project),
            "envelope": envelope,
            "extlighting": extlighting,
            "intlighting": intlighting,
            "mechanical": mechanical,
            "useBackstopCompliance": use_backstop_compliance,
        }
        response = self._service.generate_report(report_data)
        if response and download:
            if download_dir is None:
                download_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            os.makedirs(download_dir, exist_ok=True)
            pdf_response = httpx.get(response["url"], timeout=60.0)
            pdf_response.raise_for_status()
            output_path = os.path.join(download_dir, response["fileName"])
            with open(output_path, "wb") as f:
                f.write(pdf_response.content)
        return response

    def close(self) -> None:
        """Close the API service connection."""
        if self._api_service is not None:
            self._api_service.close()

    def __enter__(self) -> "COMcheckClient":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()
