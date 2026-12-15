"""Legacy projects that store required sections as null still load."""

import pytest
from pydantic import ValidationError

from comcheck_api.defaults import get_default_project_template
from comcheck_api.types.core_types import (
    MISSING,
    ComBuilding,
    FanSystemPressureDropCredits,
    Renewable,
)
from comcheck_api.types.null_section_defaults import DEFAULT_RENEWABLE


def _project_dict() -> dict:
    return get_default_project_template().model_dump(mode="json")


def test_null_renewable_gets_default():
    data = _project_dict()
    data["renewable"] = None

    project = ComBuilding.model_validate(data)

    assert isinstance(project.renewable, Renewable)
    assert project.renewable.model_dump(mode="json") == Renewable.model_validate(
        DEFAULT_RENEWABLE
    ).model_dump(mode="json")


def test_null_renewable_does_not_mutate_input_or_default():
    data = _project_dict()
    data["renewable"] = None

    first = ComBuilding.model_validate(data)
    first.renewable.numberOfFloors = 7
    second = ComBuilding.model_validate(data)

    assert data["renewable"] is None
    assert second.renewable.numberOfFloors == DEFAULT_RENEWABLE["numberOfFloors"]


def test_existing_renewable_is_kept():
    data = _project_dict()
    data["renewable"]["numberOfFloors"] = 4

    assert ComBuilding.model_validate(data).renewable.numberOfFloors == 4


def test_absent_renewable_is_still_required():
    data = _project_dict()
    data.pop("renewable")

    with pytest.raises(ValidationError, match="renewable"):
        ComBuilding.model_validate(data)


# The API returns null for inputs that were never set, including fields the
# schema types as non-nullable. Optional fields treat that null as "not set".


def _project_with_pressure_drop_credit(credit: dict) -> dict:
    data = _project_dict()
    data["hvac"] = {
        "hvacSystem": [],
        "hvacPlant": [],
        "fanSystem": [
            {
                "description": "Supply Fans",
                "fanSystemKey": "key-1",
                "fan": [],
                "pressureDropCredits": [credit],
            }
        ],
    }
    return data


def test_null_optional_non_nullable_field_loads_as_unset():
    # Shape the API returns for a credit saved without designCredit: the
    # backend stores it as null but rejects null on input (it must be a number
    # or left out), so it must not be sent back.
    data = _project_with_pressure_drop_credit(
        {
            "cfm": 4000,
            "designCredit": None,
            "recoveryEffectiveness": None,
            "type": "PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
            "verticalDuctLength": None,
        }
    )

    project = ComBuilding.model_validate(data)

    credit = project.hvac.fanSystem[0].pressureDropCredits[0]
    assert credit.designCredit is MISSING
    assert credit.cfm == 4000
    # Nullable fields keep their explicit None.
    assert credit.recoveryEffectiveness is None
    dumped = credit.model_dump(mode="json")
    assert "designCredit" not in dumped
    assert dumped["recoveryEffectiveness"] is None


def test_null_optional_field_does_not_mutate_input():
    credit = {
        "designCredit": None,
        "type": "PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
    }

    FanSystemPressureDropCredits.model_validate(credit)

    assert credit == {
        "designCredit": None,
        "type": "PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
    }


def test_null_for_required_field_still_fails():
    with pytest.raises(ValidationError):
        FanSystemPressureDropCredits.model_validate({"type": None})


def test_update_project_with_null_renewable_on_server():
    # A project saved before renewables existed comes back with
    # "renewable": null; update_project must still save it, sending the
    # renewable section without a server id.
    import json

    import httpx

    from tests.test_mechanical_api import _make_client

    saved = _project_dict()
    for section in ("envelope", "lighting", "hvac", "control", "project", "location"):
        saved[section]["id"] = 1
    saved["renewable"] = None
    saved["id"] = 1
    saved["userProject"] = {"id": 1}
    puts = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "PUT":
            puts.append(json.loads(request.content))
        return httpx.Response(200, json={"message": "ok", "data": saved})

    client = _make_client(handler)
    client.update_project("1", ComBuilding.model_validate(saved))

    (body,) = puts
    assert body["envelope"]["id"] == 1
    assert isinstance(body["renewable"], dict)
    assert body["renewable"].get("id") is None


# Fields the schema (and the COMcheck Web backend) require a value in, but
# legacy projects store as null, load as the field's default.


def test_null_in_non_nullable_field_loads_as_default():
    data = _project_dict()
    data["envelope"]["applyWindowPctAllowanceForDaylighting"] = None
    data["envelope"]["useVltDetails"] = None
    data["project"]["projectTitle"] = None

    project = ComBuilding.model_validate(data)

    assert project.envelope.applyWindowPctAllowanceForDaylighting is False
    assert project.envelope.useVltDetails is False
    assert project.project.projectTitle == "New Project"
    dumped = project.model_dump(mode="json")
    assert dumped["envelope"]["applyWindowPctAllowanceForDaylighting"] is False


def test_null_in_hvac_system_loads_as_default():
    from comcheck_api.types.core_types import HVACSystem

    system = HVACSystem.model_validate(
        {
            "description": "RTU",
            "coolingEquipment": None,
            "electricReheat": None,
            "requirementAnswer": None,
        }
    )

    assert system.coolingEquipment == "UNKNOWN_COOLING_EQUIPMENT"
    assert system.electricReheat is False
    assert system.requirementAnswer == []


def test_list_default_is_not_shared():
    from comcheck_api.types.core_types import HVACPlant

    first = HVACPlant.model_validate({"requirementAnswer": None})
    first.requirementAnswer.append("x")

    assert HVACPlant.model_validate({"requirementAnswer": None}).requirementAnswer == []


def test_null_stays_null_where_the_schema_allows_it():
    data = _project_dict()
    data["projectSubType"] = None
    data["envelope"]["useCoolRoofPerformanceDetails"] = None

    project = ComBuilding.model_validate(data)

    assert project.projectSubType is None
    assert project.envelope.useCoolRoofPerformanceDetails is None


def test_null_assembly_type_is_not_defaulted():
    from comcheck_api.defaults import get_default_ag_wall_template
    from comcheck_api.types.core_types import AgWall

    wall = get_default_ag_wall_template().model_dump(mode="json")
    wall["assemblyType"] = None

    # assemblyType is the wall's unique name; a default can't stand in for it.
    assert AgWall.model_validate(wall).assemblyType is None


def test_non_null_value_is_kept():
    data = _project_dict()
    data["envelope"]["applyWindowPctAllowanceForDaylighting"] = True

    project = ComBuilding.model_validate(data)

    assert project.envelope.applyWindowPctAllowanceForDaylighting is True
