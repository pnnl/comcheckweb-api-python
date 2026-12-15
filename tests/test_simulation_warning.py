"""Offline tests for the envelope simulation warning on generate_report.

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
from comcheck_api.client.comcheck_client import _needs_envelope_simulation
from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_building_area_template,
    get_default_project_template,
)
from tests.code_lineage import based_on, code_lineage_response


def _handler(request: httpx.Request) -> httpx.Response:
    lineage = code_lineage_response(request)
    if lineage is not None:
        return lineage
    return httpx.Response(200, json={"url": "https://x", "fileName": "r.pdf"})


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


def _project(
    code="CEZ_90_1_2022",
    rating=None,
    project_type="NEW_CONSTRUCTION",
    mode="UA",
    wall=True,
):
    project = get_default_project_template()
    project.control.code = code
    project.control.complianceMode = mode
    project.projectType = project_type
    project.performanceRating = rating
    area = get_default_building_area_template()
    area.areaDescription = "Office"
    project = ba_ops.add_building_area_to_project(project, area)
    if wall:
        project = env_ops.add_ag_wall_to_project(
            project, str(area.key), get_default_ag_wall_template()
        )
    return project


def test_template_has_no_performance_rating():
    # A 0 would be reported as "Envelope PASSES: Design 0% better than code".
    project = get_default_project_template()
    assert project.performanceRating is None
    assert project.energyCreditPerformanceRating is None


def test_report_warns_when_simulation_not_run(client):
    with pytest.warns(UserWarning, match="start_run_simulation"):
        client.generate_report(_project(rating=None))


@pytest.mark.parametrize(
    "project",
    [
        pytest.param(_project(rating=1.14), id="rating set"),
        pytest.param(_project(rating=-5.0), id="failing rating set"),
        # The simulation gives 0 for shortfalls under 0.5%.
        pytest.param(_project(rating=0.0), id="zero rating set"),
        pytest.param(_project(project_type="ALTERATION"), id="alteration"),
        pytest.param(_project(mode="PRESCRIPTIVE"), id="prescriptive"),
        pytest.param(_project(wall=False), id="no envelope"),
    ],
)
def test_no_simulation_warning(client, project):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        client.generate_report(project)


@pytest.mark.parametrize(
    "code, project_type, needed",
    [
        ("CEZ_90_1_2022", "NEW_CONSTRUCTION", True),
        ("CEZ_90_1_2013", "ADDITION", True),
        ("CEZ_NYC2025_9012022", "NEW_CONSTRUCTION", True),
        ("CEZ_NYSTRETCH_90_1_2016", "NEW_CONSTRUCTION", True),
        ("CEZ_MN", "NEW_CONSTRUCTION", True),
        ("CEZ_ONTARIO", "NEW_CONSTRUCTION", True),
        ("CEZ_DC2017", "ADDITION", True),
        ("CEZ_90_1_2010", "NEW_CONSTRUCTION", False),
        ("CEZ_PUERTO_RICO", "NEW_CONSTRUCTION", False),
        ("CEZ_VT", "NEW_CONSTRUCTION", False),
        ("CEZ_90_1_2022", "ALTERATION", False),
        ("CEZ_IECC2024", "NEW_CONSTRUCTION", False),
    ],
)
def test_needs_envelope_simulation(code, project_type, needed):
    project = _project(code=code, project_type=project_type)
    assert _needs_envelope_simulation(project, based_on) is needed
