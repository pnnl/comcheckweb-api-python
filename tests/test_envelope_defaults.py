"""The envelope templates start blank, apart from an assembly type."""

import pytest

from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_bg_wall_template,
    get_default_door_template,
    get_default_floor_template,
    get_default_roof_template,
    get_default_skylight_template,
    get_default_thermal_bridge_template,
    get_default_window_template,
)
from comcheck_api.types.core_types import MISSING, OrientationOptions

ASSEMBLY_TEMPLATES = {
    "roof": (get_default_roof_template, "roofType"),
    "agWall": (get_default_ag_wall_template, "wallType"),
    "bgWall": (get_default_bg_wall_template, "wallType"),
    "floor": (get_default_floor_template, "floorType"),
    "window": (get_default_window_template, "frameType"),
    "door": (get_default_door_template, "doorType"),
    "skylight": (get_default_skylight_template, "frameType"),
}

# U-factor, SHGC and VT fields on each template. 0 would describe a perfect
# assembly, so they start as None.
PERFORMANCE_FIELDS = {
    "roof": ["propUValue"],
    "agWall": ["propUValue", "effectiveUFactor"],
    "bgWall": ["propUValue"],
    "floor": ["propUValue"],
    "window": ["propUValue", "propShgc", "propVt", "preAltPropUval", "preAltPropShgc"],
    "door": ["propUValue", "propShgc", "propVt", "preAltPropUval", "preAltPropShgc"],
    "skylight": [
        "propUValue",
        "propShgc",
        "propVt",
        "preAltPropUval",
        "preAltPropShgc",
    ],
}


def _unset(value) -> bool:
    return value is None or value is MISSING or getattr(value, "value", "") is None


def test_skylight_template_has_a_metal_frame():
    skylight = get_default_skylight_template().model_dump(mode="json")
    assert skylight["frameType"] == "METAL"
    assert skylight["curbType"] == "CURB_SKYLIGHT"
    assert skylight["perfDataType"] == "PERF_TYPE_OTHER"
    assert skylight["glazingType"] is None


def test_window_template_is_a_non_operable_metal_window():
    # The engine needs windowOpenType for most codes, so the window starts
    # with one rather than None.
    window = get_default_window_template().model_dump(mode="json")
    assert window["frameType"] == "METAL"
    assert window["windowOpenType"] == "NON_OPERABLE_WINDOW"
    assert window["perfDataType"] == "PERF_TYPE_OTHER"
    assert window["glazingType"] is None


@pytest.mark.parametrize("name", ASSEMBLY_TEMPLATES)
def test_assembly_template_has_no_building_area(name):
    # The add_*_to_project operations set bldgUseKey to the building area.
    template, _ = ASSEMBLY_TEMPLATES[name]
    assert template().bldgUseKey == ""


@pytest.mark.parametrize("name", ASSEMBLY_TEMPLATES)
def test_assembly_template_has_no_area(name):
    template, _ = ASSEMBLY_TEMPLATES[name]
    assert template().grossArea in (0, None)


@pytest.mark.parametrize("name", ASSEMBLY_TEMPLATES)
def test_assembly_template_has_no_orientation(name):
    template, _ = ASSEMBLY_TEMPLATES[name]
    assert template().orientation == OrientationOptions.UNSPECIFIED_ORIENTATION


@pytest.mark.parametrize(
    "name, field",
    [(name, field) for name, fields in PERFORMANCE_FIELDS.items() for field in fields],
)
def test_assembly_template_performance_values_are_unset(name, field):
    template, _ = ASSEMBLY_TEMPLATES[name]
    assert getattr(template(), field) is None


def test_assembly_templates_claim_no_insulation():
    for name in ("roof", "agWall", "bgWall", "floor"):
        template, _ = ASSEMBLY_TEMPLATES[name]
        assembly = template()
        assert assembly.cavityRValue in (0, None), name
        assert assembly.continuousRValue in (0, None), name


# The fields set on each template; every other field is None. bgWall's
# grossArea and wall heights are 0 because the model requires numbers there.
TEMPLATE_SET_FIELDS = {
    "roof": {"roofType": "ABOVE_DECK_ROOF", "skylight": []},
    "floor": {
        "floorType": "UNHEATED_SLAB_ON_GRADE",
        "insulationPosition": "NO_INSULATION",
    },
    "door": {"doorType": "INSUL_METAL_DOOR", "perfDataType": "PERF_TYPE_OTHER"},
    "agWall": {
        "wallType": "WOOD_FRAME_16_AG_WALL",
        "otherWallType": "NONE",
        "agWallConstructionDetailsType": "NONE",
        "window": [],
        "door": [],
        "thermalBridge": [],
    },
    "bgWall": {
        "wallType": "CONCRETE_BG_WALL",
        "concreteDensity": 95,
        "concreteThickness": 6,
        "window": [],
        "door": [],
        "grossArea": 0.0,
        "wallHeight": 0.0,
        "wallHeightBelowGrade": 0.0,
    },
}


@pytest.mark.parametrize("name", TEMPLATE_SET_FIELDS)
def test_template_set_fields(name):
    template, _ = ASSEMBLY_TEMPLATES[name]
    data = template().model_dump(mode="json")
    set_fields = {k: v for k, v in data.items() if v is not None}
    assert set_fields == {
        "assemblyType": data["assemblyType"],
        "bldgUseKey": "",
        "description": "",
        "orientation": "UNSPECIFIED_ORIENTATION",
        **TEMPLATE_SET_FIELDS[name],
    }


def test_thermal_bridge_template_is_blank():
    bridge = get_default_thermal_bridge_template()
    for field in (
        "thermalBridgeType",
        "thermalBridgeCategory",
        "thermalBridgeComplianceType",
        "psiFactor",
        "chiFactor",
        "thermalBridgeLength",
        "numberOfPoints",
    ):
        assert _unset(getattr(bridge, field)), field
