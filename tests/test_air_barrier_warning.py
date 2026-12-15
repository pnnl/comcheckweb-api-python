"""Offline tests for the air barrier warning on compliance and report calls.

Requests are served by an ``httpx.MockTransport``, so no API key or network
access is needed.
"""

import warnings

import httpx
import pytest

from comcheck_api import (
    COMcheckClient,
    project_building_area_operations as ba_ops,
    project_envelope_operations as env_ops,
)
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.client.comcheck_client import _needs_air_barrier
from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_building_area_template,
    get_default_project_template,
)
from tests.code_lineage import based_on, code_lineage_response
from comcheck_api.types.core_types import AirBarrierComplianceTypeOptions as Air


def _handler(request: httpx.Request) -> httpx.Response:
    lineage = code_lineage_response(request)
    if lineage is not None:
        return lineage
    if request.url.path.endswith("/report"):
        return httpx.Response(200, json={"url": "https://x", "fileName": "r.pdf"})
    return httpx.Response(200, json={"message": "ok", "data": {}})


@pytest.fixture
def client() -> COMcheckClient:
    service = COMCheckApiService(api_key="test")
    service._client = httpx.Client(
        base_url=service.base_url,
        headers=service._prepare_headers(),
        transport=httpx.MockTransport(_handler),
    )
    client = COMcheckClient(api_key="test")
    client._api_service = service
    return client


def _project(code: str, air_barrier=Air.AIR_BARRIER_OPTION_UNKNOWN, wall=True):
    project = get_default_project_template()
    project.control.code = code
    area = get_default_building_area_template()
    area.areaDescription = "Office"
    project = ba_ops.add_building_area_to_project(project, area)
    if wall:
        project = env_ops.add_ag_wall_to_project(
            project, str(area.key), get_default_ag_wall_template()
        )
    project.envelope.airBarrierComplianceType = air_barrier
    return project


@pytest.mark.parametrize("call", ["check_UA_compliance", "generate_report"])
def test_unset_air_barrier_warns_for_iecc(client, call):
    project = _project("CEZ_IECC2024")
    with pytest.warns(UserWarning, match="airBarrierComplianceType"):
        getattr(client, call)(project)


@pytest.mark.parametrize(
    "project",
    [
        pytest.param(
            _project("CEZ_IECC2024", Air.AIR_BARRIER_OPTION_MATERIAL_PERM), id="set"
        ),
        pytest.param(_project("CEZ_90_1_2022"), id="90.1-2022"),
        pytest.param(_project("CEZ_IECC2024", wall=False), id="no envelope"),
    ],
)
def test_no_air_barrier_warning(client, project):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        client.check_UA_compliance(project)


@pytest.mark.parametrize(
    "code, needed",
    [
        ("CEZ_IECC2021", True),
        ("CEZ_IECC2024_APPXCF", True),
        ("CEZ_NYC2025_IECC2024", True),
        ("CEZ_VT", True),
        ("CEZ_FL", True),
        ("CEZ_MAS", True),
        ("CEZ_NC", False),
        ("CEZ_90_1_2013", False),
        ("CEZ_90_1_2022", False),
        ("CEZ_CO_DENVER_IECC2021", False),
        ("CEZ_NYSTRETCH_90_1_2016", False),
        ("CEZ_MN", False),
        ("CEZ_ONTARIO", False),
        ("CEZ_UNKNOWN", False),
        (None, False),
    ],
)
def test_needs_air_barrier(code, needed):
    assert _needs_air_barrier(code, based_on) is needed
