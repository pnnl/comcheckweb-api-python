"""Project Building Area Operations."""

from typing import Any
from pydantic.experimental.missing_sentinel import MISSING

from comcheck_api.utilities.identifier_guard import guard_project_ids
from comcheck_api.constants.building_area_constants import DEFAULT_BUILDING_AREA
from comcheck_api.types.core_types import ComBuilding, WholeBldgUse

from comcheck_api.utilities.building_area_references import (
    ENVELOPE_LISTS,
    require_building_area_unused,
)
from comcheck_api.utilities.project_utilities import _require_building_area


@guard_project_ids
def add_building_area_to_project(
    project: ComBuilding, new_building_area: WholeBldgUse
) -> ComBuilding:
    """Add a new building area to the project.

    Args:
        project: The project object to modify.
        new_building_area: The building area object to add.

    Returns:
        Updated project object with the building area added.

    A building area without a ``key`` gets a UUID one. If
    ``interiorLightingSpace`` is ``None``, it is set from the default
    template.

    Raises:
        ValueError: If another building area with the same ``key`` or
            ``areaDescription`` already exists in ``lighting.wholeBldgUse``
            (enforced by ``BuildingAreaListManager``).
    """
    updated_project = project.model_copy(deep=True)

    # Ensure interiorLightingSpace is initialized
    if new_building_area.interiorLightingSpace is None:
        default_space = DEFAULT_BUILDING_AREA.interiorLightingSpace
        assert default_space is not None  # the template always has one
        new_building_area.interiorLightingSpace = default_space.model_copy(deep=True)

    updated_project.lighting.append_subcomponent(new_building_area)

    return updated_project


@guard_project_ids
def update_building_area_in_project(
    project: ComBuilding, building_area_key: str, updates: dict[str, Any] | WholeBldgUse
) -> ComBuilding:
    """Update an existing building area in the project.

    Args:
        project: The project object to modify.
        building_area_key: The ``key`` of the building area to update.
        updates: Partial updates (dict) or full building area object to apply.

    Returns:
        Updated project object with the building area updated.

    Raises:
        ValueError: If ``building_area_key`` is not found, if ``updates``
            contains an ``areaDescription`` that already belongs to a different
            building area in ``lighting.wholeBldgUse``, or if ``updates``
            changes the ``key`` while envelope assemblies or energy credits
            still refer to the old one.
    """
    _require_building_area(project, building_area_key)

    new_key = (
        updates.get("key", building_area_key)
        if isinstance(updates, dict)
        else getattr(updates, "key", building_area_key)
    )
    if new_key != building_area_key:
        require_building_area_unused(project, building_area_key, "change the key of")

    # areaDescription uniqueness is enforced by BuildingAreaListManager.
    updated_project = project.model_copy(deep=True)

    updated_project.lighting.update_subcomponent_list(
        subcomponent_updates=updates,
        subcomponent_id=building_area_key,
        subcomponent_name="wholeBldgUse",
    )

    return updated_project


def remove_building_area_from_project(
    project: ComBuilding, building_area_key: str, cascade: bool = False
) -> ComBuilding:
    """Remove an existing building area from the project.

    The building area's interior lighting spaces (``activityUse``, and the
    area's own ``interiorLightingSpace``) and their fixtures are stored inside
    the area, so they are always removed with it. Its energy credits
    (``efficiencyPackages`` whose ``bldgUseKey`` is ``building_area_key``) are
    always removed too. Envelope assemblies that belong to the area are only
    removed with ``cascade=True``, matching what COMcheck Web does when an
    area is deleted. Otherwise the removal is refused so the assemblies are not
    left pointing at a building area that no longer exists. Project-wide
    energy credits (``bldgUseKey`` of ``None``) and fixture schedules
    (``lighting.fixtureSchedule``) are kept.

    Args:
        project: The project object to modify.
        building_area_key: The key of the building area to remove.
        cascade: Also remove every envelope assembly (roof, wall, floor,
            window, door, skylight) whose ``bldgUseKey`` is
            ``building_area_key``, including windows, doors and skylights
            nested in other assemblies. A removed wall or roof takes its
            nested windows, doors and skylights with it.

    Returns:
        Updated project object with the building area removed.

    Raises:
        ValueError: If ``building_area_key`` is not found, or if ``cascade`` is
            ``False`` and envelope assemblies still use the building area. The
            message lists them.
    """
    _require_building_area(project, building_area_key)
    if not cascade:
        require_building_area_unused(
            project, building_area_key, "remove", include_credits=False
        )

    updated_project = project.model_copy(deep=True)

    updated_project.lighting.remove_from_subcomponent_list(
        subcomponent_id=building_area_key, subcomponent_name="wholeBldgUse"
    )
    if updated_project.efficiencyPackages is not MISSING:
        updated_project.efficiencyPackages = [
            efficiency_package
            for efficiency_package in updated_project.efficiencyPackages
            if efficiency_package.bldgUseKey != building_area_key
        ]
    if cascade:
        _remove_envelope_items_of_area(updated_project, building_area_key)

    return updated_project


def _remove_envelope_items_of_area(
    project: ComBuilding, building_area_key: str
) -> None:
    """Remove, in place, every envelope item that belongs to ``building_area_key``."""
    envelope = project.envelope
    for list_name, nested_names in ENVELOPE_LISTS.items():
        kept = [
            item
            for item in getattr(envelope, list_name)
            if item.bldgUseKey != building_area_key
        ]
        for item in kept:
            for nested_name in nested_names:
                setattr(
                    item,
                    nested_name,
                    [
                        child
                        for child in getattr(item, nested_name)
                        if child.bldgUseKey != building_area_key
                    ],
                )
        setattr(envelope, list_name, kept)


def get_building_area_keys_from_project(project: ComBuilding) -> list[dict]:
    """
    Extract valid building area identifiers from a COMcheck project.

    This function retrieves the `lighting.wholeBldgUse` field from the provided
    project and returns a list of dictionaries containing each area's unique key
    and description.

    Args:
        project (ComBuilding): The COMcheck project object.

    Returns:
        list[dict]: A list of dictionaries with the shape:
            {
                "key": <area key>,
                "areaDescription": <area description>
            }
    """
    whole_use = project.get_by_path("lighting.wholeBldgUse")

    if not isinstance(whole_use, list):
        return []

    return [
        {
            "key": getattr(area, "key"),
            "areaDescription": getattr(area, "areaDescription"),
        }
        for area in whole_use
        if getattr(area, "key", None) is not None
        and getattr(area, "areaDescription", None) is not None
    ]
