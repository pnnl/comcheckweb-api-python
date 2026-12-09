"""Update operations can't introduce duplicate or empty identifiers."""

import pytest

from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_building_area_template,
    get_default_door_template,
    get_default_exterior_area_template,
    get_default_fan_system_template,
    get_default_fan_template,
    get_default_hvac_system_template,
    get_default_interior_space_template,
    get_default_project_template,
    get_default_renewable_system_template,
    get_default_roof_template,
    get_default_skylight_template,
    get_default_window_template,
)
from comcheck_api.project_operations import (
    project_building_area_operations as ba_ops,
    project_envelope_operations as env_ops,
    project_exterior_lighting_operations as ext_ops,
    project_interior_lighting_operations as il_ops,
    project_mechanical_operations as mech_ops,
    project_renewable_operations as ren_ops,
)
from comcheck_api.types.core_types import ExteriorLightingZoneTypeOptions
from comcheck_api.utilities.identifier_guard import (
    identifier_problems,
    require_no_new_identifier_problems,
)


def sibling_duplicate(identifier):
    """Either message: the list manager or the guard may catch a sibling rename."""
    return rf"(with {identifier} already exists|{identifier} is used by)"


def _unnamed(template):
    template.assemblyType = None
    return template


@pytest.fixture
def project():
    """Two areas, two walls with one window each, plus two of every other list."""
    project = get_default_project_template()
    areas = []
    for name in ("Area A", "Area B"):
        area = get_default_building_area_template()
        area.areaDescription = name
        project = ba_ops.add_building_area_to_project(project, area)
        areas.append(area.key)
    key = areas[0]

    for _ in range(2):
        project = env_ops.add_ag_wall_to_project(
            project, key, _unnamed(get_default_ag_wall_template())
        )
    for index in range(2):
        wall = project.envelope.agWall[index]
        project = env_ops.add_window_to_project(
            project, key, _unnamed(get_default_window_template()), wall
        )

    project = ext_ops.set_exterior_lighting_zone_type_in_project(
        project, ExteriorLightingZoneTypeOptions.EXT_ZONE_RESIDENTIAL
    )
    for name in ("Lot 1", "Lot 2"):
        area = get_default_exterior_area_template()
        area.areaDescription = name
        project = ext_ops.add_exterior_area_to_project(project, area)

    # The same space name in both building areas is allowed.
    for area_key in areas:
        for name in ("Office", "Lobby"):
            space = get_default_interior_space_template()
            space.areaDescription = name
            project = il_ops.add_interior_space_to_project(project, area_key, space)

    for name in ("HVAC 1", "HVAC 2"):
        system = get_default_hvac_system_template()
        system.description = name
        project = mech_ops.add_hvac_system_to_project(project, system)

    for name in ("Fans 1", "Fans 2"):
        fan_system = get_default_fan_system_template()
        fan_system.description = name
        project = mech_ops.add_fan_system_to_project(project, fan_system)
        for fan_name in ("Supply", "Return"):
            fan = get_default_fan_template()
            fan.description = fan_name
            project = mech_ops.add_fan_to_fan_system(project, name, fan)

    for name in ("PV 1", "PV 2"):
        system = get_default_renewable_system_template()
        system.description = name
        project = ren_ops.add_renewable_system_to_project(project, system)

    assert identifier_problems(project) == []
    return project, areas


# ---------- envelope ----------


def test_window_cannot_take_the_id_of_a_window_on_another_wall(project):
    project, _ = project
    with pytest.raises(ValueError, match="Window:Window 1' is used by"):
        env_ops.update_window_in_project(
            project, "Window:Window 2", {"assemblyType": "Window:Window 1"}
        )


def test_wall_update_cannot_bring_a_duplicate_window(project):
    project, _ = project
    wall = project.envelope.agWall[0].model_copy(deep=True)
    other_wall_window = project.envelope.agWall[1].window[0].model_copy(deep=True)
    wall.window = [wall.window[0], other_wall_window]

    with pytest.raises(ValueError, match="Window:Window 2' is used by"):
        env_ops.update_ag_wall_in_project(project, "Ext Wall:Ext Wall 1", wall)


@pytest.mark.parametrize("empty", [None, "", "   "])
def test_wall_id_cannot_be_cleared(project, empty):
    project, _ = project
    with pytest.raises(
        ValueError, match=r"envelope.agWall.1 \(AgWall\) has no assemblyType"
    ):
        env_ops.update_ag_wall_in_project(
            project, "Ext Wall:Ext Wall 2", {"assemblyType": empty}
        )


def test_rename_to_an_unused_id_is_allowed(project):
    project, _ = project
    updated = env_ops.update_window_in_project(
        project, "Window:Window 2", {"assemblyType": "Window:North"}
    )
    assert updated.envelope.agWall[1].window[0].assemblyType == "Window:North"


# ---------- lighting ----------


def test_exterior_area_description_cannot_duplicate(project):
    project, _ = project
    with pytest.raises(ValueError, match=sibling_duplicate("areaDescription 'Lot 1'")):
        ext_ops.update_exterior_area_in_project(
            project, "Lot 2", {"areaDescription": "Lot 1"}
        )


def test_exterior_area_description_cannot_be_cleared(project):
    project, _ = project
    with pytest.raises(ValueError, match="has no areaDescription"):
        ext_ops.update_exterior_area_in_project(
            project, "Lot 2", {"areaDescription": ""}
        )


def test_interior_space_description_is_unique_within_its_area_only(project):
    project, (key_a, _) = project
    with pytest.raises(ValueError, match=sibling_duplicate("areaDescription 'Office'")):
        il_ops.update_interior_space_in_project(
            project, key_a, "Lobby", {"areaDescription": "Office"}
        )

    # Other fields still update fine; "Office" in both areas is not a duplicate.
    updated = il_ops.update_interior_space_in_project(
        project, key_a, "Lobby", {"floorArea": 123.0}
    )
    assert updated.lighting.wholeBldgUse[0].activityUse[1].floorArea == 123.0


# ---------- mechanical and renewable ----------


def test_hvac_system_description_cannot_duplicate(project):
    project, _ = project
    with pytest.raises(ValueError, match=sibling_duplicate("description 'HVAC 1'")):
        mech_ops.update_hvac_system_in_project(
            project, "HVAC 2", {"description": "HVAC 1"}
        )


def test_fan_description_is_unique_within_its_fan_system_only(project):
    project, _ = project
    with pytest.raises(ValueError, match=sibling_duplicate("description 'Supply'")):
        mech_ops.update_fan_in_fan_system(
            project, "Fans 1", "Return", {"description": "Supply"}
        )


def test_renewable_system_description_cannot_duplicate(project):
    project, _ = project
    with pytest.raises(ValueError, match=sibling_duplicate("description 'PV 1'")):
        ren_ops.update_renewable_system_in_project(
            project, "PV 2", {"description": "PV 1"}
        )


# ---------- existing data ----------


def test_rejected_update_leaves_the_project_unchanged(project):
    project, _ = project
    before = project.model_dump_json()
    with pytest.raises(ValueError):
        ext_ops.update_exterior_area_in_project(
            project, "Lot 2", {"areaDescription": "Lot 1"}
        )
    assert project.model_dump_json() == before


def test_duplicates_already_in_the_project_do_not_block_updates(project):
    """Loaded data may already hold duplicates; unrelated updates still work."""
    project, _ = project
    project.lighting.exteriorUse[1].areaDescription = "Lot 1"
    assert identifier_problems(project) != []

    updated = env_ops.update_window_in_project(
        project, "Window:Window 2", {"assemblyType": "Window:North"}
    )
    assert updated.envelope.agWall[1].window[0].assemblyType == "Window:North"


def test_existing_duplicate_elsewhere_does_not_hide_a_new_one(project):
    """A duplicate 'Office' in area A must not excuse a new one in area B."""
    project, _ = project
    project.lighting.wholeBldgUse[0].activityUse[1].areaDescription = "Office"
    after = project.model_copy(deep=True)
    after.lighting.wholeBldgUse[1].activityUse[1].areaDescription = "Office"

    require_no_new_identifier_problems(project, project.model_copy(deep=True))
    with pytest.raises(ValueError, match="'Office' is used by lighting.wholeBldgUse.1"):
        require_no_new_identifier_problems(project, after)


# ---------- add operations ----------


def test_add_window_cannot_reuse_the_id_of_a_window_on_another_wall(project):
    project, (key, _) = project
    window = get_default_window_template()
    window.assemblyType = "Window:Window 1"  # already on the first wall

    with pytest.raises(ValueError, match="Window:Window 1' is used by"):
        env_ops.add_window_to_project(project, key, window, project.envelope.agWall[1])


def test_add_wall_bringing_a_duplicate_nested_window_is_rejected(project):
    project, (key, _) = project
    wall = get_default_ag_wall_template()
    wall.assemblyType = "Ext Wall:New"
    nested = project.envelope.agWall[0].window[0].model_copy(deep=True)
    wall.window = [nested]

    with pytest.raises(ValueError, match="Window:Window 1' is used by"):
        env_ops.add_ag_wall_to_project(project, key, wall)


def test_add_with_generated_ids_still_works(project):
    project, (key, _) = project
    updated = env_ops.add_window_to_project(
        project,
        key,
        _unnamed(get_default_window_template()),
        project.envelope.agWall[1],
    )
    assert [w.assemblyType for w in updated.envelope.agWall[1].window] == [
        "Window:Window 2",
        "Window:Window 3",
    ]


def test_add_same_fan_name_to_another_fan_system_is_allowed(project):
    project, _ = project
    fan_system = get_default_fan_system_template()
    fan_system.description = "Fans 3"
    project = mech_ops.add_fan_system_to_project(project, fan_system)
    fan = get_default_fan_template()
    fan.description = "Supply"  # also in Fans 1 and Fans 2

    updated = mech_ops.add_fan_to_fan_system(project, "Fans 3", fan)
    assert updated.hvac.fanSystem[-1].fan[0].description == "Supply"


def test_add_is_not_blocked_by_duplicates_already_in_the_project(project):
    project, (key, _) = project
    project.lighting.exteriorUse[1].areaDescription = "Lot 1"

    updated = env_ops.add_ag_wall_to_project(
        project, key, _unnamed(get_default_ag_wall_template())
    )
    assert updated.envelope.agWall[-1].assemblyType == "Ext Wall:Ext Wall 3"


def test_adding_nested_items_leaves_the_input_project_unchanged(project):
    """add_window/door/skylight used to append to the caller's wall or roof."""
    project, (key, _) = project
    project = env_ops.add_roof_to_project(
        project, key, _unnamed(get_default_roof_template())
    )
    before = project.model_dump_json()

    env_ops.add_window_to_project(
        project,
        key,
        _unnamed(get_default_window_template()),
        project.envelope.agWall[0],
    )
    env_ops.add_door_to_project(
        project, key, _unnamed(get_default_door_template()), project.envelope.agWall[0]
    )
    env_ops.add_skylight_to_project(
        project,
        key,
        _unnamed(get_default_skylight_template()),
        project.envelope.roof[0],
    )

    assert project.model_dump_json() == before
