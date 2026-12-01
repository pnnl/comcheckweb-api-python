"""Legacy projects that store required sections as null still load."""

import pytest
from pydantic import ValidationError

from comcheck_api.defaults import get_default_project_template
from comcheck_api.types.core_types import ComBuilding, Renewable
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
