"""Offline tests for COMcheckClient.wait_for_simulation_result.

Requests are served by an ``httpx.MockTransport`` and the clock is faked, so
no API key, network access or real waiting is needed.
"""

import httpx
import pytest

from comcheck_api import COMcheckClient, COMCheckSimulationError
from comcheck_api.api.api_services import COMCheckApiService
from comcheck_api.client import comcheck_client
from comcheck_api.types import SIMULATION_NOT_COMPLIANT_MESSAGE

SESSION = "session-1"
RATINGS = {
    "sessionId": SESSION,
    "performanceRating": 3.2,
    "energyCreditPerformanceRating": 1.5,
    "proposedBpf": 9000.0,
    "baselineBpf": 9300.0,
}
UNSAVED = {
    "sessionId": SESSION,
    "performanceRating": None,
    "energyCreditPerformanceRating": None,
    "proposedBpf": None,
    "baselineBpf": None,
}


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(comcheck_client.time, "monotonic", fake.monotonic)
    monkeypatch.setattr(comcheck_client.time, "sleep", fake.sleep)
    return fake


def _client(statuses, results):
    """Build a client whose server returns *statuses*, then *results*, in turn.

    The last item of each list repeats once the list runs out.
    """
    calls = {"status": 0, "result": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        kind = "status" if "get-status-simulation" in request.url.path else "result"
        items = statuses if kind == "status" else results
        item = items[min(calls[kind], len(items) - 1)]
        calls[kind] += 1
        return httpx.Response(200, json={"data": item})

    service = COMCheckApiService(api_key="test")
    service._client = httpx.Client(
        base_url=service.base_url,
        headers=service._prepare_headers(),
        transport=httpx.MockTransport(handler),
    )
    client = COMcheckClient(api_key="test")
    client._api_service = service
    return client, calls


def _status(status, message=None):
    return {"sessionId": SESSION, "status": status, "message": message}


def test_success_returns_result_unchanged(clock):
    client, calls = _client(
        [_status("EVALUATING"), _status("RUNNING_SIMULATIONS"), _status("SUCCESS")],
        [RATINGS],
    )
    assert client.wait_for_simulation_result(SESSION) == RATINGS
    assert calls == {"status": 3, "result": 1}
    assert clock.sleeps == [5, 5]


def test_success_with_negative_rating_is_returned(clock):
    # A rating between -5% and 0 finishes as SUCCESS but doesn't comply.
    result = {**RATINGS, "performanceRating": -3.0}
    client, _ = _client([_status("SUCCESS")], [result])
    assert client.wait_for_simulation_result(SESSION) == result


def test_iecc_2024_success_with_zero_ratings(clock):
    # IECC 2024 only calculates energyCreditPerformanceRating; 0 isn't unset.
    result = {
        **RATINGS,
        "performanceRating": 0.0,
        "proposedBpf": 0.0,
        "baselineBpf": 0.0,
    }
    client, calls = _client([_status("SUCCESS")], [result])
    assert client.wait_for_simulation_result(SESSION) == result
    assert calls["result"] == 1


def test_not_compliant_waits_for_the_rating(clock):
    # The FAILED status is saved before the ratings.
    result = {**RATINGS, "performanceRating": -7.5, "energyCreditPerformanceRating": 0}
    client, calls = _client(
        [_status("FAILED", SIMULATION_NOT_COMPLIANT_MESSAGE)],
        [UNSAVED, UNSAVED, result],
    )
    assert client.wait_for_simulation_result(SESSION) == result
    assert calls["result"] == 3


@pytest.mark.parametrize(
    "message",
    [
        "Simulation failed - check your input",
        "'CEZ_IECC2021' is not a valid Energy Code",
        # Starts with the not-compliant message but is an error.
        "Compliance check failed. energy code CEZ_X is not supported by this "
        "Appx C service.",
        None,
    ],
)
def test_other_failures_raise(clock, message):
    client, calls = _client([_status("FAILED", message)], [UNSAVED])
    with pytest.raises(COMCheckSimulationError) as error:
        client.wait_for_simulation_result(SESSION)
    if message:
        assert message in str(error.value)
    assert calls["result"] == 0


def test_custom_interval(clock):
    client, _ = _client([_status("INITIALIZING"), _status("SUCCESS")], [RATINGS])
    client.wait_for_simulation_result(SESSION, interval=30)
    assert clock.sleeps == [30]


def test_timeout_while_running(clock):
    client, _ = _client([_status("RUNNING_SIMULATIONS")], [RATINGS])
    with pytest.raises(TimeoutError):
        client.wait_for_simulation_result(SESSION, timeout=20, interval=5)
    assert clock.now <= 20


def test_timeout_waiting_for_the_rating(clock):
    client, _ = _client(
        [_status("FAILED", SIMULATION_NOT_COMPLIANT_MESSAGE)], [UNSAVED]
    )
    with pytest.raises(TimeoutError):
        client.wait_for_simulation_result(SESSION, timeout=20, interval=5)


@pytest.mark.parametrize("kwargs", [{"timeout": 0}, {"interval": 0}, {"interval": -1}])
def test_invalid_arguments(clock, kwargs):
    client, calls = _client([_status("SUCCESS")], [RATINGS])
    with pytest.raises(ValueError):
        client.wait_for_simulation_result(SESSION, **kwargs)
    assert calls == {"status": 0, "result": 0}
