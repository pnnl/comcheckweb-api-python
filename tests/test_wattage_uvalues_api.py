"""Offline tests for the allowed-wattage and u-value service and client methods.

Requests are served by an ``httpx.MockTransport``, so no API key or network
access is needed.
"""

import json

import httpx
import pytest

from comcheck_api import (
    COMcheckClient,
    project_building_area_operations as ba_ops,
    project_envelope_operations as env_ops,
    project_interior_lighting_operations as il_ops,
)
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_bg_wall_template,
    get_default_building_area_template,
    get_default_floor_template,
    get_default_interior_space_template,
    get_default_project_template,
    get_default_roof_template,
)
from comcheck_api.types.core_types import (
    ActivityTypeOptions,
    EnergyCodeOptions,
    WallTypeOptions,
)
from tests.envelope_assemblies import example_ag_wall

# Saved projects (from get_project) have a numeric id; any number will do.
SAVED_PROJECT_ID = 12345


def _make_service(handler) -> COMCheckApiService:
    """Build a service whose HTTP client is backed by *handler*."""
    service = COMCheckApiService(api_key="test")
    service._client = httpx.Client(
        base_url=service.base_url,
        headers=service._prepare_headers(),
        transport=httpx.MockTransport(handler),
    )
    return service


def _make_client(handler) -> COMcheckClient:
    client = COMcheckClient(api_key="test")
    client._api_service = _make_service(handler)
    return client


def _ok(requests, data):
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"message": "ok", "data": data})

    return handler


@pytest.fixture
def requests():
    return []


@pytest.fixture
def project():
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2021

    area = get_default_building_area_template()
    area.areaDescription = "Office Area"
    project = ba_ops.add_building_area_to_project(project, area)

    space = get_default_interior_space_template()
    space.areaDescription = "Open Office"
    space.activityType = ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN
    space.floorArea = 2000.0
    project = il_ops.add_interior_space_to_project(project, area.key, space)
    return project


# ── Interior allowed wattage ────────────────────────────────────────────────


def test_single_space_wattage_sends_whole_project_and_area_description(
    requests, project
):
    client = _make_client(_ok(requests, {"spaceAllowedWattage": 560}))

    result = client.calculate_interior_space_allowed_wattage(project, "Open Office")

    assert result == {"spaceAllowedWattage": 560}
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path.endswith("/CEZ_IECC2021/activity-use/allowed-wattage")
    assert request.url.params["areaDescription"] == "Open Office"
    assert json.loads(request.content) == project.model_dump(mode="json")


def test_single_space_wattage_energy_code_override(requests, project):
    client = _make_client(_ok(requests, {"spaceAllowedWattage": 560}))

    client.calculate_interior_space_allowed_wattage(
        project, "Open Office", energy_code="CEZ_90_1_2022"
    )

    (request,) = requests
    assert request.url.path.endswith("/CEZ_90_1_2022/activity-use/allowed-wattage")


def test_multiple_spaces_wattage_sends_whole_project(requests, project):
    client = _make_client(_ok(requests, {"Open Office": 560}))

    result = client.calculate_interior_spaces_allowed_wattage(project)

    assert result == {"Open Office": 560}
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path.endswith("/CEZ_IECC2021/activity-uses/allowed-wattage")
    assert "areaDescription" not in request.url.params
    assert json.loads(request.content) == project.model_dump(mode="json")


def test_wattage_endpoints_send_numeric_project_id_as_string(requests, project):
    """The allowed-wattage endpoints reject a numeric project id (saved projects have one)."""
    client = _make_client(_ok(requests, {"Open Office": 560}))
    project.id = SAVED_PROJECT_ID

    client.calculate_interior_space_allowed_wattage(project, "Open Office")
    client.calculate_interior_spaces_allowed_wattage(project)

    assert [json.loads(r.content)["id"] for r in requests] == [
        str(SAVED_PROJECT_ID)
    ] * 2
    assert project.id == SAVED_PROJECT_ID


# ── U-values ────────────────────────────────────────────────────────────────


@pytest.fixture
def project_with_wall(project):
    wall = example_ag_wall()
    area_key = project.lighting.wholeBldgUse[-1].key
    project = env_ops.add_ag_wall_to_project(project, area_key, wall)
    return project


def test_update_uvalues_sends_location_and_assembly_lists(requests, project_with_wall):
    project = project_with_wall
    wall = project.envelope.agWall[0]
    data = {
        "agWall": [
            {
                "assemblyType": wall.assemblyType,
                "propUValue": 0.055,
                "reqUValue": 0.064,
                "effectiveUFactor": 0.06,
            }
        ]
    }
    client = _make_client(_ok(requests, data))
    envelope = project.envelope.model_dump(mode="json")
    expected_body = {
        "location": project.location.model_dump(mode="json"),
        "agWall": envelope["agWall"],
        "bgWall": envelope["bgWall"],
        "roof": envelope["roof"],
        "floor": envelope["floor"],
        "door": envelope["door"],
        "window": envelope["window"],
        "skylight": envelope["skylight"],
    }

    client.update_uvalues(project)

    (request,) = requests
    assert request.url.path.endswith("/CEZ_IECC2021/assemblies/uvalues")
    assert json.loads(request.content) == expected_body
    assert wall.propUValue == pytest.approx(0.055)
    assert wall.effectiveUFactor == pytest.approx(0.06)


def test_update_uvalues_keeps_values_when_response_is_null(requests, project_with_wall):
    project = project_with_wall
    wall = project.envelope.agWall[0]
    wall.propUValue = 0.1
    wall.effectiveUFactor = 0.2
    data = {
        "agWall": [
            {
                "assemblyType": wall.assemblyType,
                "propUValue": None,
                "reqUValue": None,
                "effectiveUFactor": None,
            }
        ]
    }
    client = _make_client(_ok(requests, data))

    client.update_uvalues(project)

    assert wall.propUValue == pytest.approx(0.1)
    assert wall.effectiveUFactor == pytest.approx(0.2)


def _without(template, field):
    """Return a factory for ``template()`` with ``field`` left out."""

    def factory():
        data = template().model_dump(mode="python")
        data.pop(field)
        return type(template()).model_validate(data)

    return factory


def _bg_wall_with_height():
    wall = get_default_bg_wall_template()
    wall.wallHeight = 9.0
    return wall


@pytest.mark.parametrize(
    "list_name, template, add_assembly, type_field",
    [
        (
            "agWall",
            _without(get_default_ag_wall_template, "wallType"),
            env_ops.add_ag_wall_to_project,
            "wallType",
        ),
        (
            "bgWall",
            _without(_bg_wall_with_height, "wallType"),
            env_ops.add_bg_wall_to_project,
            "wallType",
        ),
        (
            "roof",
            _without(get_default_roof_template, "roofType"),
            env_ops.add_roof_to_project,
            "roofType",
        ),
        (
            "floor",
            _without(get_default_floor_template, "floorType"),
            env_ops.add_floor_to_project,
            "floorType",
        ),
    ],
)
def test_update_uvalues_rejects_assembly_without_type(
    requests, project, list_name, template, add_assembly, type_field
):
    """A template left blank raises before anything is sent to the API."""
    area_key = project.lighting.wholeBldgUse[-1].key
    project = add_assembly(project, area_key, template())
    client = _make_client(_ok(requests, {}))

    with pytest.raises(ValueError, match=f"{list_name} .* has no {type_field}"):
        client.update_uvalues(project)

    assert requests == []


def test_update_uvalues_keeps_user_entered_uvalue_for_other_types(requests, project):
    """The endpoint returns 0 for OTHER_* assemblies; their entered U-factor is kept."""
    wall = get_default_ag_wall_template()
    wall.wallType = WallTypeOptions.OTHER_AG_WALL
    wall.propUValue = 0.06
    area_key = project.lighting.wholeBldgUse[-1].key
    project = env_ops.add_ag_wall_to_project(project, area_key, wall)
    wall = project.envelope.agWall[0]
    data = {
        "agWall": [
            {
                "assemblyType": wall.assemblyType,
                "propUValue": 0.0,
                "effectiveUFactor": 0.0,
            }
        ]
    }
    client = _make_client(_ok(requests, data))

    client.update_uvalues(project)

    assert wall.propUValue == pytest.approx(0.06)
    assert wall.effectiveUFactor is None


def test_update_uvalues_rejects_bg_wall_without_height(requests, project):
    """The engine returns U-0 for a below-grade wall with a wallHeight of 0."""
    area_key = project.lighting.wholeBldgUse[-1].key
    project = env_ops.add_bg_wall_to_project(
        project, area_key, get_default_bg_wall_template()
    )
    client = _make_client(_ok(requests, {}))

    with pytest.raises(ValueError, match="bgWall .* has a wallHeight of 0"):
        client.update_uvalues(project)

    assert requests == []


def test_update_uvalues_rejects_slab_without_insulation_position(requests, project):
    """The engine returns an F-factor of 0 for a slab with no insulationPosition."""
    floor = get_default_floor_template()
    floor.insulationPosition = None
    area_key = project.lighting.wholeBldgUse[-1].key
    project = env_ops.add_floor_to_project(project, area_key, floor)
    client = _make_client(_ok(requests, {}))

    with pytest.raises(ValueError, match="floor .* has no insulationPosition"):
        client.update_uvalues(project)

    assert requests == []


def test_update_uvalues_accepts_default_floor(requests, project):
    """The floor template (uninsulated slab) passes the input checks."""
    area_key = project.lighting.wholeBldgUse[-1].key
    project = env_ops.add_floor_to_project(
        project, area_key, get_default_floor_template()
    )
    client = _make_client(_ok(requests, {}))

    client.update_uvalues(project)

    assert len(requests) == 1
