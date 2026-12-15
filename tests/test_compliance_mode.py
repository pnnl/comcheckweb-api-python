"""Offline tests: the client sends every project with complianceMode UA.

COMcheck Web always saves and checks projects as UA. Requests are served by an
``httpx.MockTransport``, so no API key or network access is needed.
"""

import json
import warnings

import httpx
import pytest

from comcheck_api import COMcheckClient
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.defaults import get_default_project_template
from comcheck_api.types.core_types import ComplianceModeOptions
from tests.code_lineage import code_lineage_response


@pytest.fixture
def sent():
    return []


@pytest.fixture
def client(sent) -> COMcheckClient:
    def handler(request: httpx.Request) -> httpx.Response:
        lineage = code_lineage_response(request)
        if lineage is not None:
            return lineage
        sent.append(json.loads(request.content))
        if request.url.path.endswith("/report"):
            return httpx.Response(200, json={"url": "https://x", "fileName": "r.pdf"})
        return httpx.Response(200, json={"message": "ok", "data": {}})

    service = COMCheckApiService(api_key="test")
    service._client = httpx.Client(
        base_url=service.base_url,
        headers=service._prepare_headers(),
        transport=httpx.MockTransport(handler),
    )
    client = COMcheckClient(api_key="test")
    client._api_service = service
    return client


def _performance_project():
    project = get_default_project_template()
    project.control.complianceMode = ComplianceModeOptions.PERFORMANCE
    return project


@pytest.mark.parametrize(
    "call", ["check_UA_compliance", "check_requirements", "generate_report"]
)
def test_project_is_sent_as_ua(client, sent, call):
    project = _performance_project()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        getattr(client, call)(project)
    (body,) = sent
    building = body.get("building", body)
    assert building["control"]["complianceMode"] == "UA"
    # The caller's project isn't changed.
    assert project.control.complianceMode == ComplianceModeOptions.PERFORMANCE
