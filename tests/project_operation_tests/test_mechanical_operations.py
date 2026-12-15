"""Tests for project_mechanical_operations."""

import json
import warnings

import pytest
from uuid import UUID
from pydantic.experimental.missing_sentinel import MISSING

from comcheck_api.project_operations import (
    project_mechanical_operations as mech_ops,
)
from comcheck_api.types.core_types import (
    ComBuilding,
    HVACSystem,
    FanSystem,
    FanSystemComplianceMethodOptions,
    FanSystemPressureDropCredits,
    Fan,
    PressureDropTypeOptions,
    HVACPlant,
    ServiceWaterHeatingSystem,
)
from tests.project_operation_tests.conftest import SAMPLE_PROJECT_PATH


@pytest.fixture(scope="module")
def project(client) -> ComBuilding:
    """The committed sample project, which has no mechanical systems.

    These tests only change the project in memory and count what they add, so
    they always use the sample, even with ``--integration``: a live project
    may already have HVAC systems or water heaters.
    """
    data = json.loads(SAMPLE_PROJECT_PATH.read_text())
    return client._parse_data(data, "python")


def _get_test_hvac_system():
    """Create a minimal test HVAC system."""
    return HVACSystem(description="")


def _get_test_fan_system():
    """Create a minimal test fan system."""
    return FanSystem(description="")


def _get_test_fan():
    """Create a minimal test fan."""
    return Fan(description="")


def _get_test_hvac_plant():
    """Create a minimal test HVAC plant."""
    return HVACPlant(description="")


def _get_test_water_heater():
    """Create a minimal test water heater."""
    return ServiceWaterHeatingSystem(description="")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fresh(project: ComBuilding) -> ComBuilding:
    return project.model_copy(deep=True)


# ---------------------------------------------------------------------------
# HVAC System Tests
# ---------------------------------------------------------------------------


def test_add_hvac_system_to_project(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC System"

    result = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    # Check that hvac was created and system was added
    assert result.hvac is not MISSING
    assert len(result.hvac.hvacSystem) == 1
    assert result.hvac.hvacSystem[0].description == "Test HVAC System"


def test_add_hvac_system_generates_description(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = ""

    result = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    # Should have generated a description like "HVAC System 1"
    assert result.hvac.hvacSystem[0].description.startswith("HVAC System")


def test_add_hvac_system_with_invalid_fan_system_key(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    hvac_system.fanSystemKey = "invalid-uuid"

    with pytest.raises(ValueError, match="does not match any existing fan system"):
        mech_ops.add_hvac_system_to_project(proj, hvac_system)


def test_update_hvac_system_in_project(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    result = mech_ops.update_hvac_system_in_project(proj, "Test HVAC", {"quantity": 5})

    assert result.hvac.hvacSystem[0].quantity == 5


def test_update_hvac_system_rejects_engine_fields(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    with pytest.raises(ValueError, match="engine-calculated"):
        mech_ops.update_hvac_system_in_project(
            proj, "Test HVAC", {"requirementAnswer": "test"}
        )


def test_update_hvac_system_not_found(project: ComBuilding):
    proj = _fresh(project)

    with pytest.raises(ValueError, match="not found"):
        mech_ops.update_hvac_system_in_project(proj, "Nonexistent", {"quantity": 5})


def test_remove_hvac_system_from_project(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    result = mech_ops.remove_hvac_system_from_project(proj, "Test HVAC")

    assert len(result.hvac.hvacSystem) == 0


def test_get_hvac_system_keys_from_project(project: ComBuilding):
    proj = _fresh(project)
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    keys = mech_ops.get_hvac_system_keys_from_project(proj)

    assert len(keys) == 1
    assert keys[0]["description"] == "Test HVAC"
    assert "systemType" in keys[0]
    assert "fanSystemKey" in keys[0]
    assert "fanSystemDescription" in keys[0]


def test_hvac_operations_do_not_mutate_original(project: ComBuilding):
    proj = _fresh(project)
    original_hvac = proj.hvac

    mech_ops.add_hvac_system_to_project(proj, _get_test_hvac_system())

    assert proj.hvac == original_hvac


# ---------------------------------------------------------------------------
# Fan System Tests
# ---------------------------------------------------------------------------


def test_add_fan_system_to_project(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan System"

    result = mech_ops.add_fan_system_to_project(proj, fan_system)

    # Check that hvac was created and fan system was added
    assert result.hvac is not MISSING
    assert len(result.hvac.fanSystem) == 1
    assert result.hvac.fanSystem[0].description == "Test Fan System"
    # Check that a UUID was generated
    assert result.hvac.fanSystem[0].fanSystemKey is not None


def test_add_fan_system_generates_uuid(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    fan_system.fanSystemKey = None  # No UUID provided

    result = mech_ops.add_fan_system_to_project(proj, fan_system)

    # Should have generated a valid UUID
    uuid_str = result.hvac.fanSystem[0].fanSystemKey
    assert uuid_str is not None
    # Verify it's a valid UUID
    UUID(uuid_str)


def test_add_fan_system_replaces_duplicate_uuid(project: ComBuilding):
    proj = _fresh(project)

    # Add first fan system
    fan1 = _get_test_fan_system()
    fan1.description = "Fan 1"
    proj = mech_ops.add_fan_system_to_project(proj, fan1)

    # Try to add second fan system with same UUID
    fan2 = _get_test_fan_system()
    fan2.description = "Fan 2"
    fan2.fanSystemKey = proj.hvac.fanSystem[0].fanSystemKey

    result = mech_ops.add_fan_system_to_project(proj, fan2)

    # UUIDs should be different
    assert (
        result.hvac.fanSystem[0].fanSystemKey != result.hvac.fanSystem[1].fanSystemKey
    )


def test_update_fan_system_in_project(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    result = mech_ops.update_fan_system_in_project(
        proj, "Test Fan", {"description": "Updated Fan"}
    )

    assert result.hvac.fanSystem[0].description == "Updated Fan"


def test_update_fan_system_rejects_fan_system_key(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    with pytest.raises(ValueError, match="identity fields"):
        mech_ops.update_fan_system_in_project(
            proj, "Test Fan", {"fanSystemKey": "new-uuid"}
        )


def test_update_fan_system_rejects_fan_system_key_in_model(project: ComBuilding):
    """A model update is checked too, not only a dict update."""
    proj = mech_ops.add_fan_system_to_project(
        _fresh(project), FanSystem(description="Test Fan")
    )

    with pytest.raises(ValueError, match="identity fields"):
        mech_ops.update_fan_system_in_project(
            proj, "Test Fan", FanSystem(fanSystemKey="new-uuid")
        )


def test_update_fan_system_accepts_unchanged_copy(project: ComBuilding):
    """Passing back an edited copy keeps the same fanSystemKey and is allowed."""
    proj = mech_ops.add_fan_system_to_project(
        _fresh(project), FanSystem(description="Test Fan")
    )
    edited = proj.hvac.fanSystem[0].model_copy(update={"description2": "3 areas"})

    proj = mech_ops.update_fan_system_in_project(proj, "Test Fan", edited)

    assert proj.hvac.fanSystem[0].description2 == "3 areas"


def test_update_hvac_system_rejects_unknown_fan_system_key_in_model(
    project: ComBuilding,
):
    proj = mech_ops.add_hvac_system_to_project(
        _fresh(project), HVACSystem(description="RTU 1")
    )

    with pytest.raises(ValueError, match="does not match any existing fan system"):
        mech_ops.update_hvac_system_in_project(
            proj, "RTU 1", HVACSystem(fanSystemKey="not-a-fan-system")
        )


def test_assign_fan_system_without_key_raises(project: ComBuilding):
    proj = mech_ops.add_hvac_system_to_project(
        _fresh(project), HVACSystem(description="RTU 1")
    )
    proj = mech_ops.add_fan_system_to_project(proj, FanSystem(description="Fan Sys"))
    proj.hvac.fanSystem[0].fanSystemKey = None

    with pytest.raises(ValueError, match="has no fanSystemKey"):
        mech_ops.assign_fan_system_to_hvac_system(proj, "RTU 1", "Fan Sys")


def test_update_fan_system_rejects_engine_fields(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    with pytest.raises(ValueError, match="engine-calculated"):
        mech_ops.update_fan_system_in_project(proj, "Test Fan", {"complies": True})

    with pytest.raises(ValueError, match="engine-calculated"):
        mech_ops.update_fan_system_in_project(
            proj, "Test Fan", {"complianceMessage": "test"}
        )


def test_remove_fan_system_clears_hvac_references(project: ComBuilding):
    proj = _fresh(project)

    # Add a fan system
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)
    fan_key = proj.hvac.fanSystem[0].fanSystemKey

    # Add an HVAC system and assign the fan system
    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)
    proj = mech_ops.assign_fan_system_to_hvac_system(proj, "Test HVAC", "Test Fan")

    # Verify the link
    assert proj.hvac.hvacSystem[0].fanSystemKey == fan_key

    # Remove the fan system
    result = mech_ops.remove_fan_system_from_project(proj, "Test Fan")

    # Check that fanSystemKey was cleared on HVAC system
    assert result.hvac.hvacSystem[0].fanSystemKey is None


def test_get_fan_system_keys_from_project(project: ComBuilding):
    proj = _fresh(project)
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    keys = mech_ops.get_fan_system_keys_from_project(proj)

    assert len(keys) == 1
    assert keys[0]["description"] == "Test Fan"
    assert "fanSystemKey" in keys[0]
    assert "complyMethod" in keys[0]


# ---------------------------------------------------------------------------
# Fan System Assignment Tests
# ---------------------------------------------------------------------------


def test_assign_fan_system_to_hvac_system(project: ComBuilding):
    proj = _fresh(project)

    # Add fan system and HVAC system
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)

    # Assign
    result = mech_ops.assign_fan_system_to_hvac_system(proj, "Test HVAC", "Test Fan")

    # Check the link
    fan_key = result.hvac.fanSystem[0].fanSystemKey
    assert result.hvac.hvacSystem[0].fanSystemKey == fan_key


def test_assign_fan_system_can_unassign(project: ComBuilding):
    proj = _fresh(project)

    # Add and assign
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)
    proj = mech_ops.assign_fan_system_to_hvac_system(proj, "Test HVAC", "Test Fan")

    # Unassign
    result = mech_ops.assign_fan_system_to_hvac_system(proj, "Test HVAC", None)

    assert result.hvac.hvacSystem[0].fanSystemKey is None


def test_get_hvac_system_keys_includes_fan_description(project: ComBuilding):
    proj = _fresh(project)

    # Add fan system and HVAC system
    fan_system = _get_test_fan_system()
    fan_system.description = "Supply Fan 1"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    hvac_system = _get_test_hvac_system()
    hvac_system.description = "Test HVAC"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac_system)
    proj = mech_ops.assign_fan_system_to_hvac_system(proj, "Test HVAC", "Supply Fan 1")

    keys = mech_ops.get_hvac_system_keys_from_project(proj)

    assert keys[0]["fanSystemDescription"] == "Supply Fan 1"


# ---------------------------------------------------------------------------
# Fan Tests (nested in FanSystem)
# ---------------------------------------------------------------------------


def test_add_fan_to_fan_system(project: ComBuilding):
    proj = _fresh(project)

    # Add fan system first
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan System"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    # Add a fan
    fan = _get_test_fan()
    fan.description = "Test Fan"
    result = mech_ops.add_fan_to_fan_system(proj, "Test Fan System", fan)

    # Check
    assert len(result.hvac.fanSystem[0].fan) == 1
    assert result.hvac.fanSystem[0].fan[0].description == "Test Fan"


def test_update_fan_in_fan_system(project: ComBuilding):
    proj = _fresh(project)

    # Add fan system and fan
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan System"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    fan = _get_test_fan()
    fan.description = "Test Fan"
    proj = mech_ops.add_fan_to_fan_system(proj, "Test Fan System", fan)

    # Update the fan
    result = mech_ops.update_fan_in_fan_system(
        proj, "Test Fan System", "Test Fan", {"description": "Updated Fan"}
    )

    assert result.hvac.fanSystem[0].fan[0].description == "Updated Fan"


def _with_sized_fan(project: ComBuilding) -> ComBuilding:
    """A fan system with one fan whose maxNameplateHp was already calculated."""
    proj = _fresh(project)
    proj = mech_ops.add_fan_system_to_project(proj, FanSystem(description="FS"))
    proj = mech_ops.add_fan_to_fan_system(
        proj, "FS", Fan(description="Fan 1", designBrakeHp=5.0, brakeHp=5.0)
    )
    proj.hvac.fanSystem[0].fan[0].maxNameplateHp = 7.5  # as written back by the client
    return proj


def test_update_fan_design_brake_hp_clears_max_nameplate_hp(project: ComBuilding):
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"designBrakeHp": 10.0}
    )

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.designBrakeHp == 10.0
    assert fan.maxNameplateHp is MISSING
    assert (
        "maxNameplateHp"
        not in result.model_dump(mode="json")["hvac"]["fanSystem"][0]["fan"][0]
    )
    # The input project is not modified.
    assert proj.hvac.fanSystem[0].fan[0].maxNameplateHp == 7.5


def test_update_fan_design_brake_hp_clears_after_rename(project: ComBuilding):
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"description": "Fan A", "designBrakeHp": 10.0}
    )

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.description == "Fan A"
    assert fan.maxNameplateHp is MISSING


def test_update_fan_brake_hp_clears_max_nameplate_hp(project: ComBuilding):
    """maxNameplateHp is sized from brakeHp, so changing brakeHp clears it too."""
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(proj, "FS", "Fan 1", {"brakeHp": 6.0})

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.brakeHp == 6.0
    assert fan.maxNameplateHp is MISSING


def test_update_fan_design_brake_hp_resets_brake_hp(project: ComBuilding):
    """brakeHp was calculated from the old designBrakeHp, so it goes back to 0.

    Otherwise lowering designBrakeHp would keep the old, larger brakeHp.
    """
    proj = _with_sized_fan(project)
    proj.hvac.fanSystem[0].fan[0].designBrakeHp = 10.0
    proj.hvac.fanSystem[0].fan[0].brakeHp = 10.0  # as written back by the client

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"designBrakeHp": 5.0}
    )

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.designBrakeHp == 5.0
    assert fan.brakeHp == 0.0
    assert fan.maxNameplateHp is MISSING
    assert proj.hvac.fanSystem[0].fan[0].brakeHp == 10.0


def test_update_full_fan_with_new_design_brake_hp_resets_brake_hp(project: ComBuilding):
    """A full Fan carries the old brakeHp; it's reset since designBrakeHp changed."""
    proj = _with_sized_fan(project)
    fan = proj.hvac.fanSystem[0].fan[0].model_copy(deep=True)
    fan.designBrakeHp = 10.0

    result = mech_ops.update_fan_in_fan_system(proj, "FS", "Fan 1", fan)

    assert result.hvac.fanSystem[0].fan[0].brakeHp == 0.0


def test_update_fan_design_brake_hp_resets_given_brake_hp(project: ComBuilding):
    """brakeHp is calculated, so a value given with a new designBrakeHp is reset too."""
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"designBrakeHp": 10.0, "brakeHp": 12.0}
    )

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.brakeHp == 0.0
    assert fan.maxNameplateHp is MISSING


@pytest.mark.parametrize(
    "updates",
    [
        {"nameplateHp": 7.5},
        {"designBrakeHp": 5.0},  # unchanged value
        {"brakeHp": 5.0},  # unchanged value
    ],
)
def test_update_fan_keeps_max_nameplate_hp(project: ComBuilding, updates):
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(proj, "FS", "Fan 1", updates)

    assert result.hvac.fanSystem[0].fan[0].maxNameplateHp == 7.5


def test_update_fan_allows_max_nameplate_hp(project: ComBuilding):
    """Engine-calculated fan fields can be set; compliance recalculates them."""
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"maxNameplateHp": 100.0}
    )

    assert result.hvac.fanSystem[0].fan[0].maxNameplateHp == 100.0


def test_update_fan_explicit_max_nameplate_hp_is_not_cleared(project: ComBuilding):
    proj = _with_sized_fan(project)

    result = mech_ops.update_fan_in_fan_system(
        proj, "FS", "Fan 1", {"designBrakeHp": 10.0, "maxNameplateHp": 15.0}
    )

    assert result.hvac.fanSystem[0].fan[0].maxNameplateHp == 15.0


def test_update_fan_accepts_unchanged_copy(project: ComBuilding):
    """An edited copy of the fan (same maxNameplateHp) can be passed back."""
    proj = _with_sized_fan(project)
    edited = proj.hvac.fanSystem[0].fan[0].model_copy(update={"nameplateHp": 7.5})

    result = mech_ops.update_fan_in_fan_system(proj, "FS", "Fan 1", edited)

    fan = result.hvac.fanSystem[0].fan[0]
    assert fan.nameplateHp == 7.5
    assert fan.maxNameplateHp == 7.5


def test_remove_fan_from_fan_system(project: ComBuilding):
    proj = _fresh(project)

    # Add fan system and fan
    fan_system = _get_test_fan_system()
    fan_system.description = "Test Fan System"
    proj = mech_ops.add_fan_system_to_project(proj, fan_system)

    fan = _get_test_fan()
    fan.description = "Test Fan"
    proj = mech_ops.add_fan_to_fan_system(proj, "Test Fan System", fan)

    # Remove the fan
    result = mech_ops.remove_fan_from_fan_system(proj, "Test Fan System", "Test Fan")

    assert len(result.hvac.fanSystem[0].fan) == 0


# ---------------------------------------------------------------------------
# HVAC Plant Tests
# ---------------------------------------------------------------------------


def test_add_hvac_plant_to_project(project: ComBuilding):
    proj = _fresh(project)
    plant = _get_test_hvac_plant()
    plant.description = "Test Plant"

    result = mech_ops.add_hvac_plant_to_project(proj, plant)

    assert result.hvac is not MISSING
    assert len(result.hvac.hvacPlant) == 1
    assert result.hvac.hvacPlant[0].description == "Test Plant"


def test_update_hvac_plant_in_project(project: ComBuilding):
    proj = _fresh(project)
    plant = _get_test_hvac_plant()
    plant.description = "Test Plant"
    proj = mech_ops.add_hvac_plant_to_project(proj, plant)

    result = mech_ops.update_hvac_plant_in_project(proj, "Test Plant", {"quantity": 3})

    assert result.hvac.hvacPlant[0].quantity == 3


def test_update_hvac_plant_rejects_engine_fields(project: ComBuilding):
    proj = _fresh(project)
    plant = _get_test_hvac_plant()
    plant.description = "Test Plant"
    proj = mech_ops.add_hvac_plant_to_project(proj, plant)

    with pytest.raises(ValueError, match="engine-calculated"):
        mech_ops.update_hvac_plant_in_project(
            proj, "Test Plant", {"requirementAnswer": "test"}
        )


def test_remove_hvac_plant_from_project(project: ComBuilding):
    proj = _fresh(project)
    plant = _get_test_hvac_plant()
    plant.description = "Test Plant"
    proj = mech_ops.add_hvac_plant_to_project(proj, plant)

    result = mech_ops.remove_hvac_plant_from_project(proj, "Test Plant")

    assert len(result.hvac.hvacPlant) == 0


def test_get_hvac_plant_keys_from_project(project: ComBuilding):
    proj = _fresh(project)
    plant = _get_test_hvac_plant()
    plant.description = "Test Plant"
    proj = mech_ops.add_hvac_plant_to_project(proj, plant)

    keys = mech_ops.get_hvac_plant_keys_from_project(proj)

    assert len(keys) == 1
    assert keys[0]["description"] == "Test Plant"
    assert "plantType" in keys[0]
    assert "systemType" in keys[0]


# ---------------------------------------------------------------------------
# Water Heater Tests
# ---------------------------------------------------------------------------


def test_add_water_heater_to_project(project: ComBuilding):
    proj = _fresh(project)
    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"

    result = mech_ops.add_water_heater_to_project(proj, swh)

    assert result.swhSystem is not MISSING
    assert len(result.swhSystem) == 1
    assert result.swhSystem[0].description == "Test Water Heater"


def test_add_water_heater_when_missing(project: ComBuilding):
    proj = _fresh(project)
    # Ensure swhSystem is MISSING
    proj.swhSystem = MISSING

    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"

    result = mech_ops.add_water_heater_to_project(proj, swh)

    # Should have initialized to a list with one item
    assert isinstance(result.swhSystem, list)
    assert len(result.swhSystem) == 1


def test_update_water_heater_in_project(project: ComBuilding):
    proj = _fresh(project)
    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"
    proj = mech_ops.add_water_heater_to_project(proj, swh)

    result = mech_ops.update_water_heater_in_project(
        proj, "Test Water Heater", {"quantity": 2}
    )

    assert result.swhSystem[0].quantity == 2


def test_update_water_heater_rejects_engine_fields(project: ComBuilding):
    proj = _fresh(project)
    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"
    proj = mech_ops.add_water_heater_to_project(proj, swh)

    with pytest.raises(ValueError, match="engine-calculated"):
        mech_ops.update_water_heater_in_project(
            proj, "Test Water Heater", {"requirementAnswer": "test"}
        )


def test_remove_water_heater_from_project(project: ComBuilding):
    proj = _fresh(project)
    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"
    proj = mech_ops.add_water_heater_to_project(proj, swh)

    result = mech_ops.remove_water_heater_from_project(proj, "Test Water Heater")

    assert len(result.swhSystem) == 0


def test_get_water_heater_keys_from_project(project: ComBuilding):
    proj = _fresh(project)
    swh = _get_test_water_heater()
    swh.description = "Test Water Heater"
    proj = mech_ops.add_water_heater_to_project(proj, swh)

    keys = mech_ops.get_water_heater_keys_from_project(proj)

    assert len(keys) == 1
    assert keys[0]["description"] == "Test Water Heater"
    assert "swhSystemType" in keys[0]
    assert "fuelType" in keys[0]


# ---------------------------------------------------------------------------
# Round-trip and validation tests
# ---------------------------------------------------------------------------


def test_mechanical_round_trip(project: ComBuilding):
    """Build a project with all four mechanical lists, dump, and validate."""
    proj = _fresh(project)

    # Add HVAC system
    hvac = _get_test_hvac_system()
    hvac.description = "RTU-1"
    proj = mech_ops.add_hvac_system_to_project(proj, hvac)

    # Add fan system
    fan_sys = _get_test_fan_system()
    fan_sys.description = "Supply Fan"
    proj = mech_ops.add_fan_system_to_project(proj, fan_sys)

    # Add fan to fan system
    fan = _get_test_fan()
    fan.description = "Fan 1"
    proj = mech_ops.add_fan_to_fan_system(proj, "Supply Fan", fan)

    # Assign fan system to HVAC
    proj = mech_ops.assign_fan_system_to_hvac_system(proj, "RTU-1", "Supply Fan")

    # Add plant
    plant = _get_test_hvac_plant()
    plant.description = "Chiller 1"
    proj = mech_ops.add_hvac_plant_to_project(proj, plant)

    # Add a water heater
    swh = _get_test_water_heater()
    swh.description = "Water Heater 1"
    proj = mech_ops.add_water_heater_to_project(proj, swh)

    # Round-trip through JSON
    dumped = proj.model_dump(mode="json")
    reloaded = ComBuilding.model_validate(dumped)

    # Verify structure
    assert reloaded.hvac.hvacSystem[0].description == "RTU-1"
    assert reloaded.hvac.fanSystem[0].description == "Supply Fan"
    assert len(reloaded.hvac.fanSystem[0].fan) == 1
    assert reloaded.hvac.hvacPlant[0].description == "Chiller 1"
    assert reloaded.swhSystem[0].description == "Water Heater 1"

    # Verify the fan system link exists and matches
    # Note: fanSystemKey should be a valid UUID string
    original_fan_key = proj.hvac.fanSystem[0].fanSystemKey
    reloaded_fan_key = reloaded.hvac.fanSystem[0].fanSystemKey
    reloaded_hvac_key = reloaded.hvac.hvacSystem[0].fanSystemKey

    # Both should have the same UUID
    assert original_fan_key is not None
    assert reloaded_fan_key == original_fan_key
    assert reloaded_hvac_key == original_fan_key


# ---------------------------------------------------------------------------
# Pressure Drop Credit Tests
# ---------------------------------------------------------------------------

MERV_9 = PressureDropTypeOptions.PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12
SOUND = PressureDropTypeOptions.SOUND_ATTENUATION_SECTION


def _with_brake_hp_fan_system(project: ComBuilding) -> ComBuilding:
    return mech_ops.add_fan_system_to_project(
        _fresh(project),
        FanSystem(
            description="Supply Fans",
            complyMethod=FanSystemComplianceMethodOptions.FAN_SYSTEM_MOTOR_BRAKE_HP,
        ),
    )


def test_add_pressure_drop_credit(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)

    result = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9, cfm=1000)
    )

    credits = result.hvac.fanSystem[0].pressureDropCredits
    assert [credit.type for credit in credits] == [MERV_9]
    assert proj.hvac.fanSystem[0].pressureDropCredits is MISSING


def test_add_pressure_drop_credit_fills_fixed_design_credit(project: ComBuilding):
    """Fixed-value credit types get their designCredit, as COMcheck Web stores it."""
    proj = _with_brake_hp_fan_system(project)

    result = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9, cfm=1000)
    )

    assert result.hvac.fanSystem[0].pressureDropCredits[0].designCredit == 0.5


def test_add_pressure_drop_credit_keeps_given_design_credit(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)
    credit = FanSystemPressureDropCredits(type=MERV_9, cfm=1000, designCredit=0.4)

    result = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", credit
    )

    assert result.hvac.fanSystem[0].pressureDropCredits[0].designCredit == 0.4
    assert credit.designCredit == 0.4


def test_add_pressure_drop_credit_warns_without_variable_design_credit(
    project: ComBuilding,
):
    proj = _with_brake_hp_fan_system(project)

    with pytest.warns(UserWarning, match="designCredit"):
        result = mech_ops.add_pressure_drop_credit_to_fan_system(
            proj,
            "Supply Fans",
            FanSystemPressureDropCredits(
                type=PressureDropTypeOptions.BIOSAFETY_CABINET, cfm=1000
            ),
        )

    assert result.hvac.fanSystem[0].pressureDropCredits[0].designCredit == 0.0


@pytest.mark.parametrize(
    "credit_type, field, design_credit",
    [
        (
            PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_PRESSURE_DROP_OF_DEVICE,
            "recoveryEffectiveness",
            0.0,
        ),
        (
            PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_OTHER_THAN_COIL_RUNAROUND_LOOP,
            "recoveryEffectiveness",
            0.5,
        ),
        (
            PressureDropTypeOptions.LABORATORY_AND_VIVARIUM_EXHAUST_SYSTEMS_IN_HIGH_RISE_BUILDINGS,
            "verticalDuctLength",
            0.25,
        ),
    ],
)
def test_add_pressure_drop_credit_warns_about_the_type_input(
    project: ComBuilding, credit_type, field, design_credit
):
    """The warning names the input COMcheck Web asks for, not designCredit."""
    proj = _with_brake_hp_fan_system(project)

    with pytest.warns(UserWarning, match=field) as record:
        result = mech_ops.add_pressure_drop_credit_to_fan_system(
            proj,
            "Supply Fans",
            FanSystemPressureDropCredits(type=credit_type, cfm=1000),
        )

    assert not any("designCredit (" in str(w.message) for w in record)
    credit = result.hvac.fanSystem[0].pressureDropCredits[0]
    assert getattr(credit, field) == 0.0
    assert credit.designCredit == design_credit


def test_add_pressure_drop_credit_no_warning_when_input_given(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = mech_ops.add_pressure_drop_credit_to_fan_system(
            proj,
            "Supply Fans",
            FanSystemPressureDropCredits(
                type=PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_PRESSURE_DROP_OF_DEVICE,
                cfm=1000,
                recoveryEffectiveness=0.7,
            ),
        )

    assert result.hvac.fanSystem[0].pressureDropCredits[0].recoveryEffectiveness == 0.7


def test_add_pressure_drop_credit_no_warning_for_cfm_only_type(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = mech_ops.add_pressure_drop_credit_to_fan_system(
            proj, "Supply Fans", FanSystemPressureDropCredits(type=SOUND, cfm=1000)
        )

    credit = result.hvac.fanSystem[0].pressureDropCredits[0]
    assert credit.recoveryEffectiveness is MISSING
    assert credit.verticalDuctLength is MISSING


def test_pressure_drop_credit_inputs_cover_every_non_fixed_type():
    """Every type without a fixed designCredit must say which input it takes."""
    from comcheck_api.constants.mechanical_constants import (
        FIXED_PRESSURE_DROP_DESIGN_CREDITS,
        PRESSURE_DROP_CREDIT_INPUTS,
    )

    for credit_type in PressureDropTypeOptions:
        if credit_type == PressureDropTypeOptions.PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED:
            continue
        assert (
            credit_type in FIXED_PRESSURE_DROP_DESIGN_CREDITS
            or credit_type in PRESSURE_DROP_CREDIT_INPUTS
        ), credit_type


def test_add_pressure_drop_credit_rejects_duplicate_type(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)
    proj = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9)
    )

    with pytest.raises(ValueError, match="already has"):
        mech_ops.add_pressure_drop_credit_to_fan_system(
            proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9)
        )


def test_add_pressure_drop_credit_rejects_unspecified_type(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)

    with pytest.raises(ValueError, match="not a valid credit type"):
        mech_ops.add_pressure_drop_credit_to_fan_system(
            proj,
            "Supply Fans",
            FanSystemPressureDropCredits(
                type=PressureDropTypeOptions.PRESSURE_DROP_CREDIT_TYPE_UNSPECIFIED
            ),
        )


def test_add_pressure_drop_credit_warns_without_brake_hp(project: ComBuilding):
    proj = mech_ops.add_fan_system_to_project(
        _fresh(project), FanSystem(description="Supply Fans")
    )

    with pytest.warns(UserWarning, match="FAN_SYSTEM_MOTOR_BRAKE_HP"):
        mech_ops.add_pressure_drop_credit_to_fan_system(
            proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9)
        )


def test_update_pressure_drop_credit_clears_calculated_value(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)
    proj = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj,
        "Supply Fans",
        FanSystemPressureDropCredits(type=MERV_9, cfm=1000, pressureDropCredit=0.5),
    )

    result = mech_ops.update_pressure_drop_credit_in_fan_system(
        proj, "Supply Fans", MERV_9, {"cfm": 2000}
    )

    credit = result.hvac.fanSystem[0].pressureDropCredits[0]
    assert credit.cfm == 2000
    assert credit.pressureDropCredit is MISSING


def test_update_pressure_drop_credit_rejects_type_and_calculated_value(
    project: ComBuilding,
):
    proj = _with_brake_hp_fan_system(project)
    proj = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9)
    )

    with pytest.raises(ValueError, match="type"):
        mech_ops.update_pressure_drop_credit_in_fan_system(
            proj, "Supply Fans", MERV_9, {"type": SOUND}
        )
    with pytest.raises(ValueError, match="pressureDropCredit"):
        mech_ops.update_pressure_drop_credit_in_fan_system(
            proj, "Supply Fans", MERV_9, {"pressureDropCredit": 1.0}
        )


def test_remove_pressure_drop_credit(project: ComBuilding):
    proj = _with_brake_hp_fan_system(project)
    proj = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=MERV_9)
    )
    proj = mech_ops.add_pressure_drop_credit_to_fan_system(
        proj, "Supply Fans", FanSystemPressureDropCredits(type=SOUND)
    )

    result = mech_ops.remove_pressure_drop_credit_from_fan_system(
        proj, "Supply Fans", MERV_9
    )

    assert [c.type for c in result.hvac.fanSystem[0].pressureDropCredits] == [SOUND]
    with pytest.raises(ValueError, match="not found"):
        mech_ops.remove_pressure_drop_credit_from_fan_system(
            result, "Supply Fans", MERV_9
        )


def test_keys_report_unset_fields_as_none(project: ComBuilding):
    proj = mech_ops.add_hvac_plant_to_project(
        _fresh(project), HVACPlant(description="Boiler Plant")
    )

    keys = mech_ops.get_hvac_plant_keys_from_project(proj)

    assert keys == [
        {
            "description": "Boiler Plant",
            "plantType": None,
            "systemType": None,
            "quantity": None,
        }
    ]


def test_update_fan_system_rejects_requirement_answer(project: ComBuilding):
    """Fan systems have no requirementAnswer field, so it's an invalid update."""
    proj = mech_ops.add_fan_system_to_project(
        _fresh(project), FanSystem(description="FS")
    )

    with pytest.raises(ValueError, match="Invalid fields in updates"):
        mech_ops.update_fan_system_in_project(proj, "FS", {"requirementAnswer": "x"})
