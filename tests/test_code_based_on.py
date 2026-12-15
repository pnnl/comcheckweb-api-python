"""Offline tests for COMcheckClient.is_code_based_on.

Requests are served by an ``httpx.MockTransport``, so no API key or network
access is needed.
"""

import httpx
import pytest

from comcheck_api import COMcheckClient, COMCheckHTTPError
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.types.core_types import EnergyCodeOptions
from tests.code_lineage import code_lineage_response


@pytest.fixture
def requests(monkeypatch):
    monkeypatch.setenv("COMCHECK_API_URL", "https://becp-dev.pnl.gov/checkweb-api/COM")
    return []


def _client(requests, handler=code_lineage_response):
    def record(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    service = COMCheckApiService(api_key="test")
    service._client = httpx.Client(
        base_url=service.base_url,
        headers=service._prepare_headers(),
        transport=httpx.MockTransport(record),
    )
    client = COMcheckClient(api_key="test")
    client._api_service = service
    return client


def test_asks_the_api_host(requests):
    client = _client(requests)
    assert client.is_code_based_on("CEZ_90_1_2013", "CEZ_NYC2025_9012022") is True
    (request,) = requests
    assert request.url.host == "becp-dev.pnl.gov"
    assert request.url.path == "/checkweb-api/COM/CEZ_NYC2025_9012022/is-code-based-on"
    assert dict(request.url.params) == {"baseCode": "CEZ_90_1_2013"}
    assert request.headers["x-api-key"] == "test"


@pytest.mark.parametrize(
    "base, code, expected",
    [
        ("CEZ_90_1_2013", EnergyCodeOptions.CEZ_90_1_2019, True),
        (EnergyCodeOptions.CEZ_IECC2009, "CEZ_VT", True),
        ("CEZ_90_1_2013", "CEZ_IECC2024", False),
        ("CEZ_NOT_A_CODE", "CEZ_MN", False),
    ],
)
def test_answers(requests, base, code, expected):
    assert _client(requests).is_code_based_on(base, code) is expected


def test_each_pair_is_asked_once(requests):
    client = _client(requests)
    for _ in range(3):
        client.is_code_based_on("CEZ_90_1_2013", "CEZ_MN")
    client.is_code_based_on("CEZ_IECC2009", "CEZ_MN")
    assert len(requests) == 2


@pytest.mark.parametrize(
    "base, code", [("CEZ_90_1_2013", None), (None, "CEZ_MN"), ("", "CEZ_MN")]
)
def test_empty_code_is_not_asked(requests, base, code):
    assert _client(requests).is_code_based_on(base, code) is False
    assert requests == []


def test_error_is_raised_and_not_cached(requests):
    client = _client(requests, lambda request: httpx.Response(500))
    for _ in range(2):
        with pytest.raises(COMCheckHTTPError):
            client.is_code_based_on("CEZ_90_1_2013", "CEZ_MN")
    assert len(requests) == 2
