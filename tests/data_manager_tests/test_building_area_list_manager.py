"""Guardrails for building area (WholeBldgUse) lists."""

import pytest

from comcheck_api.defaults import (
    get_default_building_area_template,
    get_default_project_template,
)
from comcheck_api.managers.components.building_area import BuildingAreaListManager
from comcheck_api.managers.data_manager import get_manager_class
from comcheck_api.types.core_types import WholeBldgUse


def test_manager_class_lookup():
    assert get_manager_class(WholeBldgUse) is BuildingAreaListManager


def test_append_dict_without_key_generates_key():
    project = get_default_project_template()
    area = get_default_building_area_template().model_dump(mode="json")
    area.pop("key")

    project.lighting.append_subcomponent(area, "wholeBldgUse")

    key = project.lighting.wholeBldgUse[-1].key
    assert isinstance(key, str) and key


def test_append_model_with_none_key_generates_key():
    project = get_default_project_template()
    area = get_default_building_area_template()
    area.key = None

    project.lighting.append_subcomponent(area)

    assert project.lighting.wholeBldgUse[-1].key


def test_append_duplicate_key_raises():
    project = get_default_project_template()
    first = get_default_building_area_template()
    project.lighting.append_subcomponent(first)
    second = get_default_building_area_template()
    second.key = first.key

    with pytest.raises(ValueError, match="already exists"):
        project.lighting.append_subcomponent(second)
    assert len(project.lighting.wholeBldgUse) == 1


def test_append_duplicate_description_raises():
    project = get_default_project_template()
    first = get_default_building_area_template()
    project.lighting.append_subcomponent(first)
    second = get_default_building_area_template()
    second.areaDescription = first.areaDescription

    with pytest.raises(ValueError, match="areaDescription .* already exists"):
        project.lighting.append_subcomponent(second)
    assert len(project.lighting.wholeBldgUse) == 1


def test_update_to_duplicate_description_raises():
    project = get_default_project_template()
    first = get_default_building_area_template()
    second = get_default_building_area_template()
    project.lighting.append_subcomponent(first)
    project.lighting.append_subcomponent(second)

    with pytest.raises(ValueError, match="areaDescription .* already exists"):
        project.lighting.update_subcomponent_list(
            subcomponent_updates={"areaDescription": first.areaDescription},
            subcomponent_id=second.key,
            subcomponent_name="wholeBldgUse",
        )


def test_update_keeping_own_description_is_allowed():
    project = get_default_project_template()
    area = get_default_building_area_template()
    project.lighting.append_subcomponent(area)

    project.lighting.update_subcomponent_list(
        subcomponent_updates={"areaDescription": area.areaDescription, "floorArea": 5},
        subcomponent_id=area.key,
        subcomponent_name="wholeBldgUse",
    )
    assert project.lighting.wholeBldgUse[0].floorArea == 5


def test_existing_duplicate_descriptions_still_load():
    first = get_default_building_area_template()
    second = get_default_building_area_template()
    second.areaDescription = first.areaDescription

    manager = BuildingAreaListManager([first, second])

    assert len(manager.get_all()) == 2
