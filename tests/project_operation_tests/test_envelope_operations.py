import pytest

from comcheck_api.client import COMcheckClient
from comcheck_api.project_operations import project_envelope_operations
from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_bg_wall_template,
    get_default_door_template,
    get_default_floor_template,
    get_default_roof_template,
    get_default_skylight_template,
    get_default_window_template,
)
from comcheck_api.types.core_types import *
from tests.project_operation_tests import conftest as operations
from tests.project_operation_tests.conftest import (
    ComponentOperationConfig,
    run_flat_assembly_lifecycle,
    run_nested_assembly_lifecycle,
)

ASSEMBLY_CONFIGS = [
    ComponentOperationConfig(
        name="roof",
        path="envelope.roof",
        default_factory=get_default_roof_template,
        add_component_to_project=project_envelope_operations.add_roof_to_project,
        update_component_in_project=project_envelope_operations.update_roof_in_project,
        remove_component_from_project=project_envelope_operations.remove_roof_from_project,
    ),
    ComponentOperationConfig(
        name="floor",
        path="envelope.floor",
        default_factory=get_default_floor_template,
        add_component_to_project=project_envelope_operations.add_floor_to_project,
        update_component_in_project=project_envelope_operations.update_floor_in_project,
        remove_component_from_project=project_envelope_operations.remove_floor_from_project,
    ),
    ComponentOperationConfig(
        name="agWall",
        path="envelope.agWall",
        default_factory=get_default_ag_wall_template,
        add_component_to_project=project_envelope_operations.add_ag_wall_to_project,
        update_component_in_project=project_envelope_operations.update_ag_wall_in_project,
        remove_component_from_project=project_envelope_operations.remove_ag_wall_from_project,
    ),
    ComponentOperationConfig(
        name="bgWall",
        path="envelope.bgWall",
        default_factory=get_default_bg_wall_template,
        add_component_to_project=project_envelope_operations.add_bg_wall_to_project,
        update_component_in_project=project_envelope_operations.update_bg_wall_in_project,
        remove_component_from_project=project_envelope_operations.remove_bg_wall_from_project,
    ),
    ComponentOperationConfig(
        name="window",
        path="envelope.window",
        default_factory=get_default_window_template,
        add_component_to_project=project_envelope_operations.add_window_to_project,
        update_component_in_project=project_envelope_operations.update_window_in_project,
        remove_component_from_project=project_envelope_operations.remove_window_from_project,
    ),
    ComponentOperationConfig(
        name="skylight",
        path="envelope.skylight",
        default_factory=get_default_skylight_template,
        add_component_to_project=project_envelope_operations.add_skylight_to_project,
        update_component_in_project=project_envelope_operations.update_skylight_in_project,
        remove_component_from_project=project_envelope_operations.remove_skylight_from_project,
    ),
    ComponentOperationConfig(
        name="door",
        path="envelope.door",
        default_factory=get_default_door_template,
        add_component_to_project=project_envelope_operations.add_door_to_project,
        update_component_in_project=project_envelope_operations.update_door_in_project,
        remove_component_from_project=project_envelope_operations.remove_door_from_project,
    ),
]

NESTED_ASSEMBLY_CONFIGS = [
    ComponentOperationConfig(
        name="window",
        path="envelope.agWall[0].window",
        default_factory=get_default_window_template,
        add_component_to_project=project_envelope_operations.add_window_to_project,
        update_component_in_project=project_envelope_operations.update_window_in_project,
        remove_component_from_project=project_envelope_operations.remove_window_from_project,
    ),
    ComponentOperationConfig(
        name="skylight",
        path="envelope.roof[0].skylight",
        default_factory=get_default_skylight_template,
        add_component_to_project=project_envelope_operations.add_skylight_to_project,
        update_component_in_project=project_envelope_operations.update_skylight_in_project,
        remove_component_from_project=project_envelope_operations.remove_skylight_from_project,
    ),
    ComponentOperationConfig(
        name="door",
        path="envelope.agWall[0].door",
        default_factory=get_default_door_template,
        add_component_to_project=project_envelope_operations.add_door_to_project,
        update_component_in_project=project_envelope_operations.update_door_in_project,
        remove_component_from_project=project_envelope_operations.remove_door_from_project,
    ),
]


@pytest.mark.parametrize(
    "assembly_config",
    ASSEMBLY_CONFIGS,
    ids=lambda c: c.name,
)
def test_assembly_operations(
    client: COMcheckClient,
    project: ComBuilding,
    assembly_config: ComponentOperationConfig,
    building_area_key: str,
    maybe_apply_and_reload,
):
    project.projectType = ProjectTypeOptions.ALTERATION
    run_flat_assembly_lifecycle(
        client=client,
        project=project,
        config=assembly_config,
        building_area_key=building_area_key,
    )


@pytest.mark.parametrize(
    "nested_assembly_config",
    NESTED_ASSEMBLY_CONFIGS,
    ids=lambda c: c.name,
)
def test_nested_assembly_operations(
    client: COMcheckClient,
    project: ComBuilding,
    nested_assembly_config: ComponentOperationConfig,
    building_area_key: str,
    maybe_apply_and_reload,
):
    project.projectType = ProjectTypeOptions.NEW_CONSTRUCTION
    # Windows and doors go on the first wall, skylights on the first roof. A
    # live project may have neither: add one for the test and remove it after.
    parent_path = nested_assembly_config.path.rsplit(".", 1)[0]
    added_parent = None
    if project.get_by_path(parent_path) is None:
        add_parent, remove_parent, parent_list, template = (
            (
                project_envelope_operations.add_roof_to_project,
                project_envelope_operations.remove_roof_from_project,
                "roof",
                get_default_roof_template,
            )
            if parent_path.startswith("envelope.roof")
            else (
                project_envelope_operations.add_ag_wall_to_project,
                project_envelope_operations.remove_ag_wall_from_project,
                "agWall",
                get_default_ag_wall_template,
            )
        )
        project = operations.apply_and_reload(
            client, add_parent(project, building_area_key, template())
        )
        added_parent = getattr(project.envelope, parent_list)[0].assemblyType
    try:
        run_nested_assembly_lifecycle(
            client=client,
            project=project,
            config=nested_assembly_config,
            building_area_key=building_area_key,
        )
    finally:
        if added_parent:
            current = client.get_project(project.id)
            operations.apply_and_reload(client, remove_parent(current, added_parent))


def _project_with_ag_wall():
    from comcheck_api.defaults import (
        get_default_building_area_template,
        get_default_project_template,
    )
    from comcheck_api.project_operations import project_building_area_operations

    project = get_default_project_template()
    area = get_default_building_area_template()
    project = project_building_area_operations.add_building_area_to_project(
        project, area
    )
    project = project_envelope_operations.add_ag_wall_to_project(
        project, area.key, get_default_ag_wall_template()
    )
    return project, area.key


def test_add_several_thermal_bridges_to_one_wall():
    """New thermal bridges have no id yet, so they aren't duplicates of each other."""
    project, area_key = _project_with_ag_wall()

    for length in (100.0, 40.0, 25.0):
        project = project_envelope_operations.add_thermal_bridge_to_project(
            project,
            area_key,
            project.envelope.agWall[0],
            thermal_bridge_type=ThermalBridgeTypeOptions.THERMAL_BRIDGE_FLOOR_TO_WALL_INTERSECTION,
            thermal_bridge_category=ThermalBridgeCategoryOptions.THERMAL_BRIDGE_LINEAR,
            psi_factor=0.177,
            thermal_bridge_length=length,
        )

    bridges = project.envelope.agWall[0].thermalBridge
    assert [bridge.thermalBridgeLength for bridge in bridges] == [100.0, 40.0, 25.0]
    assert all("id" not in bridge.model_dump() for bridge in bridges)


def test_add_thermal_bridge_next_to_saved_one():
    """A bridge saved earlier keeps its backend id; a new one is added beside it."""
    project, area_key = _project_with_ag_wall()
    project = project_envelope_operations.add_thermal_bridge_to_project(
        project, area_key, project.envelope.agWall[0], thermal_bridge_length=100.0
    )
    project.envelope.agWall[0].thermalBridge[
        0
    ].id = 7633859  # as returned by the backend

    project = project_envelope_operations.add_thermal_bridge_to_project(
        project, area_key, project.envelope.agWall[0], thermal_bridge_length=40.0
    )

    assert [bridge.id for bridge in project.envelope.agWall[0].thermalBridge][
        0
    ] == 7633859
    assert len(project.envelope.agWall[0].thermalBridge) == 2


def test_add_door_with_stale_wall_keeps_windows():
    """The wall passed in is only used to find the project's wall."""
    project, area_key = _project_with_ag_wall()
    wall = project.envelope.agWall[0]  # fetched before either add

    project = project_envelope_operations.add_window_to_project(
        project, area_key, get_default_window_template(), wall=wall
    )
    project = project_envelope_operations.add_door_to_project(
        project, area_key, get_default_door_template(), wall=wall
    )

    updated_wall = project.envelope.agWall[0]
    assert len(updated_wall.window) == 1
    assert len(updated_wall.door) == 1
    assert wall.window == [] and wall.door == []  # caller's object is untouched


def test_add_window_without_open_type_raises():
    project, area_key = _project_with_ag_wall()
    window = get_default_window_template()
    window.windowOpenType = None

    with pytest.raises(ValueError, match="windowOpenType"):
        project_envelope_operations.add_window_to_project(
            project, area_key, window, wall=project.envelope.agWall[0]
        )


def test_update_window_open_type_to_none_raises():
    project, area_key = _project_with_ag_wall()
    project = project_envelope_operations.add_window_to_project(
        project,
        area_key,
        get_default_window_template(),
        wall=project.envelope.agWall[0],
    )
    name = project.envelope.agWall[0].window[0].assemblyType

    with pytest.raises(ValueError, match="windowOpenType"):
        project_envelope_operations.update_window_in_project(
            project, name, {"windowOpenType": None}
        )

    # Updates that leave windowOpenType out keep the window's value.
    project = project_envelope_operations.update_window_in_project(
        project, name, {"grossArea": 40.0}
    )
    window = project.envelope.agWall[0].window[0]
    assert window.grossArea == 40.0
    assert window.windowOpenType == WindowOpenTypeOptions.NON_OPERABLE_WINDOW


def test_add_skylight_with_stale_roof_keeps_skylights():
    project, area_key = _project_with_ag_wall()
    project = project_envelope_operations.add_roof_to_project(
        project, area_key, get_default_roof_template()
    )
    roof = project.envelope.roof[0]
    first = get_default_skylight_template()
    second = get_default_skylight_template()
    second.assemblyType = "Skylight:Second"

    project = project_envelope_operations.add_skylight_to_project(
        project, area_key, first, roof=roof
    )
    project = project_envelope_operations.add_skylight_to_project(
        project, area_key, second, roof=roof
    )

    assert len(project.envelope.roof[0].skylight) == 2


def test_add_window_to_wall_not_in_project_raises():
    project, area_key = _project_with_ag_wall()
    other_wall = get_default_ag_wall_template()
    other_wall.assemblyType = "Ext Wall:Not In Project"
    other_wall.bldgUseKey = area_key

    with pytest.raises(ValueError, match="not found"):
        project_envelope_operations.add_window_to_project(
            project, area_key, get_default_window_template(), wall=other_wall
        )


ASSEMBLY_CATEGORIES = [
    ("roof", get_default_roof_template, "Roof"),
    ("ag_wall", get_default_ag_wall_template, "Ext Wall"),
    ("bg_wall", get_default_bg_wall_template, "Basement"),
    ("floor", get_default_floor_template, "Floor"),
]


@pytest.mark.parametrize("name, template, category", ASSEMBLY_CATEGORIES)
def test_unedited_templates_get_generated_assembly_types(name, template, category):
    """Two unedited templates don't clash: each add generates '<category>:<category> <n>'."""
    project, area_key = _project_with_ag_wall()
    add = getattr(project_envelope_operations, f"add_{name}_to_project")
    project = add(project, area_key, template())
    project = add(project, area_key, template())

    names = [
        item.assemblyType for item in getattr(project.envelope, template().json_key())
    ]
    assert len(set(names)) == len(names)
    assert all(n.startswith(f"{category}:{category} ") for n in names)


@pytest.mark.parametrize("name, template, category", ASSEMBLY_CATEGORIES)
def test_assembly_name_gets_category_prefix(name, template, category):
    project, area_key = _project_with_ag_wall()
    item = template()
    item.assemblyType = "Main"
    project = getattr(project_envelope_operations, f"add_{name}_to_project")(
        project, area_key, item
    )

    names = [i.assemblyType for i in getattr(project.envelope, item.json_key())]
    assert f"{category}:Main" in names


def test_window_door_skylight_names_get_category_prefix():
    project, area_key = _project_with_ag_wall()
    project = project_envelope_operations.add_roof_to_project(
        project, area_key, get_default_roof_template()
    )
    window, door, skylight = (
        get_default_window_template(),
        get_default_door_template(),
        get_default_skylight_template(),
    )
    window.assemblyType, door.assemblyType, skylight.assemblyType = "W1", "D1", "S1"

    wall = project.envelope.agWall[0]
    project = project_envelope_operations.add_window_to_project(
        project, area_key, window, wall=wall
    )
    project = project_envelope_operations.add_door_to_project(
        project, area_key, door, wall=wall
    )
    project = project_envelope_operations.add_skylight_to_project(
        project, area_key, skylight, roof=project.envelope.roof[0]
    )

    assert project.envelope.agWall[0].window[0].assemblyType == "Window:W1"
    assert project.envelope.agWall[0].door[0].assemblyType == "Door:D1"
    assert project.envelope.roof[0].skylight[0].assemblyType == "Skylight:S1"


def test_rename_with_name_only_gets_category_prefix():
    project, area_key = _project_with_ag_wall()
    old = project.envelope.agWall[0].assemblyType
    project = project_envelope_operations.update_ag_wall_in_project(
        project, old, {"assemblyType": "South Wall"}
    )
    assert project.envelope.agWall[0].assemblyType == "Ext Wall:South Wall"


def test_assembly_type_with_wrong_category_raises():
    project, area_key = _project_with_ag_wall()
    wall = get_default_ag_wall_template()
    wall.assemblyType = "Roof:North"
    with pytest.raises(ValueError, match="must start with 'Ext Wall:'"):
        project_envelope_operations.add_ag_wall_to_project(project, area_key, wall)
