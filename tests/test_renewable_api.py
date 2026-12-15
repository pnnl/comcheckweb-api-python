"""Offline tests for the renewable API service and client methods.

Requests are served by an ``httpx.MockTransport``, so no API key or network
access is needed.
"""

import json

import httpx
import pytest

from comcheck_api import COMcheckClient
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.defaults import get_default_project_template
from comcheck_api.exceptions import COMCheckHTTPError
from comcheck_api.types.core_types import EnergyCodeOptions, RenewableExceptionOptions

# Saved projects (from get_project) have a numeric id; any number will do.
SAVED_PROJECT_ID = 12345

AREA_DATA = {"largestThreeFloorArea": 30000.0, "roofAreaForRenewable": 8000.0}
CAPACITY_DATA = {
    "requiredRenewableCapacity": 120.5,
    "proposedRenewableCapacity": 150.0,
    "requiredOffsiteRenewableProcurementEnergy": None,
    "proposedOffsiteRenewableProcurementEnergy": None,
    "renewableComplianceStatus": "PASS",
}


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


@pytest.fixture
def project():
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2021
    return project


@pytest.fixture
def requests():
    return []


def _ok(requests, data):
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"message": "ok", "data": data})

    return handler


def test_area_for_renewable_service_posts_project(requests, project):
    service = _make_service(_ok(requests, AREA_DATA))
    project_data = project.model_dump(mode="json")

    result = service.area_for_renewable(project_data)

    assert result["data"] == AREA_DATA
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path.endswith("/renewable/area-for-renewable")
    assert request.headers["x-api-key"] == "test"
    assert json.loads(request.content) == project_data


def test_renewable_capacity_service_posts_project(requests, project):
    service = _make_service(_ok(requests, CAPACITY_DATA))
    project_data = project.model_dump(mode="json")

    result = service.renewable_capacity(project_data)

    assert result["data"] == CAPACITY_DATA
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path.endswith("/renewable/renewable-capacity")
    assert json.loads(request.content) == project_data


def test_renewable_service_maps_http_errors(project):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"_tag": "InvalidBodyException"})

    service = _make_service(handler)
    with pytest.raises(COMCheckHTTPError) as exc_info:
        service.area_for_renewable(project.model_dump(mode="json"))
    assert exc_info.value.status_code == 400

    with pytest.raises(COMCheckHTTPError):
        service.renewable_capacity(project.model_dump(mode="json"))


def test_area_for_renewable_updates_project(requests, project):
    client = _make_client(_ok(requests, AREA_DATA))

    result = client.area_for_renewable(project)

    assert result is project
    assert project.renewable.largestThreeFloorArea == 30000.0
    assert project.renewable.roofAreaForRenewable == 8000.0


def test_area_for_renewable_handles_null_values(requests, project):
    client = _make_client(
        _ok(requests, {"largestThreeFloorArea": None, "roofAreaForRenewable": 0})
    )

    client.area_for_renewable(project)

    assert project.renewable.largestThreeFloorArea is None
    assert project.renewable.roofAreaForRenewable == 0.0


def test_renewable_capacity_updates_project(requests, project):
    client = _make_client(_ok(requests, CAPACITY_DATA))

    result = client.renewable_capacity(project)

    assert result is project
    renewable = project.renewable
    assert renewable.requiredCapacity == 120.5
    assert renewable.proposedCapacity == 150.0
    assert renewable.requiredOffsiteRenewableEnergy is None
    assert renewable.proposedOffsiteRenewableEnergy is None


def test_set_renewable_exception_sets_exception_and_refreshes_capacity(
    requests, project
):
    client = _make_client(_ok(requests, CAPACITY_DATA))
    exception = RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD

    result = client.set_renewable_exception(project, exception)

    assert result is project
    assert project.renewable.renewableException == exception
    assert project.renewable.requiredCapacity == 120.5
    assert project.renewable.proposedCapacity == 150.0
    # The capacity request is sent with the new exception already applied.
    (request,) = requests
    assert request.url.path.endswith("/renewable/renewable-capacity")
    sent = json.loads(request.content)
    assert sent["renewable"]["renewableException"] == exception.value


def test_set_renewable_exception_leaves_project_unchanged_on_api_error(project):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"_tag": "InternalServerError"})

    client = _make_client(handler)
    before = project.model_dump(mode="json")

    with pytest.raises(COMCheckHTTPError):
        client.set_renewable_exception(
            project, RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD
        )

    assert project.model_dump(mode="json") == before


def test_set_renewable_exception_validates_before_calling_api(requests, project):
    client = _make_client(_ok(requests, CAPACITY_DATA))

    with pytest.raises(ValueError):
        client.set_renewable_exception(project, RenewableExceptionOptions.NoneType_None)
    with pytest.raises(TypeError):
        client.set_renewable_exception(
            project, "RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD"
        )
    assert requests == []


def test_renewable_endpoints_send_numeric_project_id_as_string(requests, project):
    """The renewable endpoints reject a numeric project id (saved projects have one)."""
    client = _make_client(_ok(requests, CAPACITY_DATA))
    project.id = SAVED_PROJECT_ID

    client.area_for_renewable(project)
    client.renewable_capacity(project)

    assert [json.loads(r.content)["id"] for r in requests] == [
        str(SAVED_PROJECT_ID)
    ] * 2
    assert project.id == SAVED_PROJECT_ID
