"""Guardrails for references to building areas through ``bldgUseKey``."""

import json

import pytest

from comcheck_api import validate_project
from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_building_area_template,
    get_default_fixture_template,
    get_default_floor_template,
    get_default_interior_space_template,
    get_default_project_template,
    get_default_roof_template,
    get_default_skylight_template,
    get_default_window_template,
)
from comcheck_api.project_operations import (
    project_building_area_operations as ba_ops,
    project_credit_operations as credit_ops,
    project_envelope_operations as env_ops,
    project_interior_lighting_operations as il_ops,
)
from comcheck_api.types.core_types import ComBuilding, EfficiencyPackage
from comcheck_api.utilities.building_area_references import (
    find_building_area_references,
    find_orphaned_building_area_references,
)
from tests.project_operation_tests.conftest import SAMPLE_PROJECT_PATH

CREDIT_TYPE = "EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_ROOF_R10"


@pytest.fixture
def two_area_project():
    """Project with areas A and B.

    Area A has a wall with a window and a roof with a skylight; area B has a
    floor. Both have an energy credit, and there's one project-wide credit.
    """
    project = get_default_project_template()
    area_a = get_default_building_area_template()
    area_a.areaDescription = "Area A"
    area_b = get_default_building_area_template()
    area_b.areaDescription = "Area B"
    project = ba_ops.add_building_area_to_project(project, area_a)
    project = ba_ops.add_building_area_to_project(project, area_b)

    project = env_ops.add_ag_wall_to_project(
        project, area_a.key, get_default_ag_wall_template()
    )
    wall = project.envelope.agWall[0]
    project = env_ops.add_window_to_project(
        project, area_a.key, get_default_window_template(), wall
    )

    project = env_ops.add_roof_to_project(
        project, area_a.key, get_default_roof_template()
    )
    roof = project.envelope.roof[0]
    project = env_ops.add_skylight_to_project(
        project, area_a.key, get_default_skylight_template(), roof
    )

    project = env_ops.add_floor_to_project(
        project, area_b.key, get_default_floor_template()
    )

    project = credit_ops.add_energy_credit_to_project(
        project, area_a.key, EfficiencyPackage(type=CREDIT_TYPE)
    )
    project = credit_ops.add_energy_credit_to_project(
        project, area_b.key, EfficiencyPackage(type=CREDIT_TYPE)
    )
    project.efficiencyPackages.append(
        EfficiencyPackage(type=CREDIT_TYPE, bldgUseKey=None)
    )
    return project, area_a.key, area_b.key


# ---------- finding references ----------


def test_find_references_covers_nested_items_and_credits(two_area_project):
    project, key_a, key_b = two_area_project

    paths_a = {ref.path for ref in find_building_area_references(project, key_a)}
    paths_b = {ref.path for ref in find_building_area_references(project, key_b)}

    assert paths_a == {
        "envelope.agWall.0",
        "envelope.agWall.0.window.0",
        "envelope.roof.0",
        "envelope.roof.0.skylight.0",
        "efficiencyPackages.0",
    }
    assert paths_b == {"envelope.floor.0", "efficiencyPackages.1"}


def test_project_wide_credit_is_not_orphaned(two_area_project):
    project, _, _ = two_area_project
    assert find_orphaned_building_area_references(project) == []


# ---------- validate_project ----------


def test_validate_project_ok_for_consistent_project(two_area_project):
    project, _, _ = two_area_project
    result = validate_project(project)
    assert result.ok, result.errors


def test_validate_project_reports_orphaned_reference(two_area_project):
    project, _, _ = two_area_project
    project.envelope.agWall[0].window[0].bldgUseKey = "no-such-area"

    result = validate_project(project)

    assert not result.ok
    assert [(e.loc, e.type) for e in result.errors] == [
        ("envelope.agWall.0.window.0.bldgUseKey", "building_area_reference")
    ]
    assert "no-such-area" in result.errors[0].msg


def test_validate_project_reports_empty_envelope_key(two_area_project):
    project, _, _ = two_area_project
    project.envelope.floor[0].bldgUseKey = ""

    result = validate_project(project)

    assert [e.loc for e in result.errors] == ["envelope.floor.0.bldgUseKey"]


def test_validate_project_reports_orphaned_credit(two_area_project):
    project, _, _ = two_area_project
    project.efficiencyPackages[1].bldgUseKey = "gone"

    result = validate_project(project)

    assert [e.loc for e in result.errors] == ["efficiencyPackages.1.bldgUseKey"]


def test_validate_project_schema_errors_skip_reference_check():
    data = get_default_project_template().model_dump(mode="json")
    data["control"]["code"] = "NOT_A_CODE"

    result = validate_project(data)

    assert not result.ok
    assert all(e.type != "building_area_reference" for e in result.errors)


def test_sample_project_has_no_orphans():
    project = ComBuilding.model_validate(json.loads(SAMPLE_PROJECT_PATH.read_text()))
    assert find_orphaned_building_area_references(project) == []


# ---------- envelope updates ----------


def test_update_to_unknown_building_area_raises(two_area_project):
    project, _, _ = two_area_project
    floor = project.envelope.floor[0]

    with pytest.raises(ValueError, match="not found in lighting.wholeBldgUse"):
        env_ops.update_floor_in_project(
            project, floor.assemblyType, {"bldgUseKey": "nope"}
        )


def test_update_nested_window_to_unknown_building_area_raises(two_area_project):
    project, _, _ = two_area_project
    window = project.envelope.agWall[0].window[0]

    with pytest.raises(ValueError, match="not found in lighting.wholeBldgUse"):
        env_ops.update_window_in_project(
            project, window.assemblyType, {"bldgUseKey": "nope"}
        )


def test_update_to_other_existing_building_area_is_allowed(two_area_project):
    project, key_a, _ = two_area_project
    floor = project.envelope.floor[0]

    updated = env_ops.update_floor_in_project(
        project, floor.assemblyType, {"bldgUseKey": key_a}
    )

    assert updated.envelope.floor[0].bldgUseKey == key_a


def test_update_without_bldg_use_key_is_unaffected(two_area_project):
    project, _, _ = two_area_project
    floor = project.envelope.floor[0]

    updated = env_ops.update_floor_in_project(
        project, floor.assemblyType, {"grossArea": 123}
    )

    assert updated.envelope.floor[0].grossArea == 123


# ---------- removing a building area ----------


def test_remove_area_in_use_raises_and_lists_uses(two_area_project):
    project, key_a, _ = two_area_project

    with pytest.raises(ValueError) as excinfo:
        ba_ops.remove_building_area_from_project(project, key_a)

    message = str(excinfo.value)
    assert "still used by 4 item(s)" in message
    assert "envelope.agWall.0.window.0" in message
    assert "efficiencyPackages" not in message
    assert len(project.lighting.wholeBldgUse) == 2


def test_remove_area_with_only_credits_succeeds(two_area_project):
    project, key_a, key_b = two_area_project
    project = ba_ops.remove_building_area_from_project(project, key_a, cascade=True)

    # Area B only has a floor; drop it so only its credit remains.
    project.envelope.floor = []
    updated = ba_ops.remove_building_area_from_project(project, key_b)

    assert updated.lighting.wholeBldgUse == []
    assert [p.bldgUseKey for p in updated.efficiencyPackages] == [None]


def test_remove_area_cascade_removes_its_assemblies(two_area_project):
    project, key_a, key_b = two_area_project

    updated = ba_ops.remove_building_area_from_project(project, key_a, cascade=True)

    assert [a.key for a in updated.lighting.wholeBldgUse] == [key_b]
    assert updated.envelope.agWall == []
    assert updated.envelope.roof == []
    assert len(updated.envelope.floor) == 1
    assert [p.bldgUseKey for p in updated.efficiencyPackages] == [key_b, None]
    assert find_orphaned_building_area_references(updated) == []
    # The original project is untouched.
    assert len(project.envelope.agWall) == 1


def test_remove_area_cascade_removes_nested_items_under_other_areas(two_area_project):
    project, key_a, key_b = two_area_project
    # A window of area B nested in area A's wall.
    project.envelope.agWall[0].window[0].bldgUseKey = key_b

    updated = ba_ops.remove_building_area_from_project(project, key_b, cascade=True)

    assert len(updated.envelope.agWall) == 1
    assert updated.envelope.agWall[0].window == []
    assert updated.envelope.floor == []
    assert find_orphaned_building_area_references(updated) == []


def test_remove_area_removes_its_interior_spaces_fixtures_and_credits(two_area_project):
    """Everything that belongs to the area goes with it; area B is untouched."""
    project, key_a, key_b = two_area_project
    for key in (key_a, key_b):
        space = get_default_interior_space_template()
        space.areaDescription = f"Office {key}"
        space.interiorLightingSpace.fixture = [get_default_fixture_template()]
        project = il_ops.add_interior_space_to_project(project, key, space)

    updated = ba_ops.remove_building_area_from_project(project, key_a, cascade=True)

    [area_b] = updated.lighting.wholeBldgUse
    assert area_b.key == key_b
    assert [space.key for space in area_b.activityUse] == [key_b]
    assert len(area_b.activityUse[0].interiorLightingSpace.fixture) == 1
    assert [p.bldgUseKey for p in updated.efficiencyPackages] == [key_b, None]
    assert key_a not in updated.model_dump_json()


# ---------- changing a building area key ----------


def test_change_key_of_area_in_use_raises(two_area_project):
    project, _, key_b = two_area_project

    with pytest.raises(ValueError, match="Cannot change the key of building area"):
        ba_ops.update_building_area_in_project(project, key_b, {"key": "new-key"})


def test_change_key_of_unused_area_is_allowed():
    project = get_default_project_template()
    area = get_default_building_area_template()
    project = ba_ops.add_building_area_to_project(project, area)

    updated = ba_ops.update_building_area_in_project(
        project, area.key, {"key": "new-key"}
    )

    assert [a.key for a in updated.lighting.wholeBldgUse] == ["new-key"]


def test_update_keeping_key_is_allowed(two_area_project):
    project, _, key_b = two_area_project

    updated = ba_ops.update_building_area_in_project(
        project, key_b, {"key": key_b, "floorArea": 42}
    )

    assert updated.lighting.wholeBldgUse[1].floorArea == 42
