"""Module for project default templates/values."""

import copy
from typing import NoReturn
from uuid import uuid4

from comcheck_api.constants.building_area_constants import DEFAULT_BUILDING_AREA
from comcheck_api.constants.interior_lighting_constants import (
    DEFAULT_INTERIOR_SPACE_AREA,
    DEFAULT_FIXTURE,
)
from comcheck_api.constants.exterior_lighting_constants import (
    DEFAULT_EXTERIOR_AREA,
)
from comcheck_api.constants.renewable_constants import (
    DEFAULT_RENEWABLE_SYSTEM,
    DEFAULT_OFFSITE_RENEWABLE_PROCUREMENT,
)
from comcheck_api.constants.mechanical_constants import (
    DEFAULT_HVAC_SYSTEM,
    DEFAULT_FAN_SYSTEM,
    DEFAULT_FAN,
    DEFAULT_HVAC_PLANT,
    DEFAULT_WATER_HEATER,
)
from comcheck_api.constants.envelope_constants import (
    DEFAULT_AG_WALL,
    DEFAULT_BG_WALL,
    DEFAULT_DOOR,
    DEFAULT_FLOOR,
    DEFAULT_ROOF,
    DEFAULT_SKYLIGHT,
    DEFAULT_THERMAL_BRIDGE,
    DEFAULT_WINDOW,
)

from comcheck_api.constants.common_constants import PROJECT_TEMPLATE
from comcheck_api.types.common_types import ExteriorArea, InteriorSpace
from comcheck_api.types.core_types import (
    AgWall,
    BgWall,
    ComBuilding,
    Door,
    Fan,
    FanSystem,
    Fixture,
    Floor,
    HVACPlant,
    HVACSystem,
    OffsiteRenewableProcurement,
    RenewableSystem,
    Roof,
    ServiceWaterHeatingSystem,
    Skylight,
    ThermalBridge,
    WholeBldgUse,
    Window,
)

# from comcheck_api.constants.lighting_constants import DEFAULT_FIXTURE_SCHEDULE


def get_default_project_template() -> ComBuilding:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.ComBuilding` template.

    The template is pre-populated with sensible defaults for location
    (Boulder, CO), envelope, lighting, HVAC, and other required sections.

    Returns:
        A new ``ComBuilding`` instance ready to be customized.
    """
    return copy.deepcopy(PROJECT_TEMPLATE)


def get_default_building_area_template() -> WholeBldgUse:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.WholeBldgUse` template.

    Defaults to an *Automotive Facility* with 1 000 sq ft floor area and
    interior lighting space initialized.  Each call gets a fresh unique ``key``
    and a unique ``areaDescription`` (UUID suffix appended) so multiple areas
    can be added to a project without colliding on either field.

    Returns:
        A new ``WholeBldgUse`` instance.
    """
    area = copy.deepcopy(DEFAULT_BUILDING_AREA)
    uid = str(uuid4())
    area.key = uid
    area.areaDescription = f"{DEFAULT_BUILDING_AREA.areaDescription} {uid[:8]}"
    return area


def get_default_roof_template() -> Roof:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Roof` template.

    Defaults to an above-deck roof with 6 000 sq ft gross area and
    R-37 continuous insulation (U-0.026). ``highAlbedoRoofReqType`` is
    unspecified, so no cool-roof exemption is claimed; set it, and the solar
    reflectance and thermal emittance it needs, for the actual roof.

    Returns:
        A new ``Roof`` instance.
    """
    return copy.deepcopy(DEFAULT_ROOF)


def get_default_ag_wall_template() -> AgWall:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.AgWall` template.

    Defaults to a metal-frame 24-inch above-grade wall with 4 800 sq ft
    gross area, R-20 cavity / R-10 continuous insulation.

    Returns:
        A new ``AgWall`` instance.
    """
    return copy.deepcopy(DEFAULT_AG_WALL)


def get_default_floor_template() -> Floor:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Floor` template.

    Defaults to a heated slab-on-grade floor with a 320 ft slab perimeter
    (for slabs ``grossArea`` is the perimeter in ft, not an area) and R-15
    insulation 4 ft deep.

    Returns:
        A new ``Floor`` instance.
    """
    return copy.deepcopy(DEFAULT_FLOOR)


def get_default_bg_wall_template() -> BgWall:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.BgWall` template.

    Defaults to a concrete below-grade wall with 3 000 sq ft gross area,
    R-20 cavity / R-10 continuous insulation, and wood furring.

    Returns:
        A new ``BgWall`` instance.
    """
    return copy.deepcopy(DEFAULT_BG_WALL)


def get_default_skylight_template() -> Skylight:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Skylight` template.

    Defaults to a no-curb, double-pane low-E skylight with 100 sq ft
    gross area, U-0.50 and SHGC 0.35.

    Returns:
        A new ``Skylight`` instance.
    """
    return copy.deepcopy(DEFAULT_SKYLIGHT)


def get_default_window_template() -> Window:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Window` template.

    Defaults to a triple-pane, non-operable, metal-frame window with
    300 sq ft gross area and NFRC performance data.

    Returns:
        A new ``Window`` instance.
    """
    return copy.deepcopy(DEFAULT_WINDOW)


def get_default_door_template() -> Door:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Door` template.

    Defaults to a swinging, insulated metal entrance door with 23 sq ft
    gross area.

    Returns:
        A new ``Door`` instance.
    """
    return copy.deepcopy(DEFAULT_DOOR)


def get_default_thermal_bridge_template() -> ThermalBridge:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.ThermalBridge` template.

    Defaults to a prescriptive linear floor-to-wall intersection thermal
    bridge with a psi factor of 0.177 Btu/(h·ft·°F) and 100 ft length. It
    has no ``id``: the backend assigns one when the project is saved.

    Returns:
        A new ``ThermalBridge`` instance.
    """
    return copy.deepcopy(DEFAULT_THERMAL_BRIDGE)


def get_default_interior_space_template() -> InteriorSpace:
    """Return a deep copy of the default interior lighting space template.

    In the COMcheck API schema, an interior lighting space is represented by
    the :class:`~comcheck_api.types.core_types.ActivityUse` model, aliased as
    :class:`~comcheck_api.types.common_types.InteriorSpace`.  This corresponds
    to what the COMcheck web app calls an *Interior Lighting Space*.

    The ``key`` field is set to ``"__unset__"`` — pass the template directly to
    :func:`~comcheck_api.project_operations.project_interior_lighting_operations.add_interior_space_to_project`,
    which sets the key to the parent building area automatically.

    These are the starting values of COMcheck Web's Add Spaces dialog, not a
    finished space: set ``activityType`` (the template's bank activity is the
    website's first choice, not a guess) and ``floorArea`` (ft2, 0 here), and
    ``ceilingHeight`` (ft) when the energy code uses it (see "Fields that
    depend on each other" under Interior Lighting in the Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.common_types.InteriorSpace` instance.
    """
    return copy.deepcopy(DEFAULT_INTERIOR_SPACE_AREA)


def get_default_fixture_template() -> Fixture:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Fixture` template.

    Starts as COMcheck Web's new fixture: ``fixtureType`` "Fixture", LED,
    0 W, quantity 1, no lighting controls. Set ``fixtureType`` (unique within
    the lighting space), ``fixtureWattage`` (W per fixture) and ``quantity``.

    Returns:
        A new ``Fixture`` instance.
    """
    return copy.deepcopy(DEFAULT_FIXTURE)


def get_default_exterior_area_template() -> ExteriorArea:
    """Return a deep copy of the default exterior lighting area template.

    In the COMcheck API schema, an exterior lighting area is represented by
    the :class:`~comcheck_api.types.core_types.ExteriorUse` model, aliased as
    :class:`~comcheck_api.types.common_types.ExteriorArea`.  This corresponds
    to what the COMcheck web app calls an *Exterior Lighting Area*.

    Starts as a parking area with a ``useQuantity`` of 0 and an empty
    :class:`~comcheck_api.types.core_types.ExteriorLightingSpace`. Set
    ``exteriorType``, then ``useQuantity`` in that type's unit. Leave out
    ``isTradable`` and ``quantityUnits``: the backend works them out from the
    type (see "Fields that depend on each other" under Exterior Lighting in
    the Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.common_types.ExteriorArea` instance.
    """
    return copy.deepcopy(DEFAULT_EXTERIOR_AREA)


def get_default_fixture_schedule_template() -> NoReturn:
    """Return a default fixture schedule template with a unique key.

    .. warning::
        Not yet implemented — raises :exc:`NotImplementedError`.
    """
    # TODO: Implement when DEFAULT_FIXTURE_SCHEDULE constant is available
    # return {**DEFAULT_FIXTURE_SCHEDULE, "scheduleFixtureKey": str(uuid4())}
    raise NotImplementedError("DEFAULT_FIXTURE_SCHEDULE constant not yet implemented")


def get_default_renewable_system_template() -> RenewableSystem:
    """Return a deep copy of the default renewable system template.

    Starts as COMcheck Web's new system: an unspecified type with a capacity
    of 0.0 W. Set ``renewableSystemType`` and ``renewableSystemCapacity`` in
    ``renewableSystemCapacityUnit`` (W unless you change the unit).

    Returns:
        A new :class:`~comcheck_api.types.core_types.RenewableSystem` instance.
    """
    return copy.deepcopy(DEFAULT_RENEWABLE_SYSTEM)


def get_default_offsite_renewable_procurement_template() -> OffsiteRenewableProcurement:
    """Return a deep copy of the default offsite renewable procurement template.

    Starts as COMcheck Web's new procurement: an unspecified type with 0.0
    kWh per year. Set ``offsiteRenewableProcurementType`` and
    ``offsiteRenewableEnergy`` (kWh per year).

    Returns:
        A new :class:`~comcheck_api.types.core_types.OffsiteRenewableProcurement` instance.
    """
    return copy.deepcopy(DEFAULT_OFFSITE_RENEWABLE_PROCUREMENT)


def get_default_hvac_system_template() -> HVACSystem:
    """Return a deep copy of the default HVAC system template.

    Defaults to an unknown cooling and heating equipment with no economizer,
    single-duct distribution, and no fan system assigned.

    These are the starting values of COMcheck Web's Add dialog, not a
    finished system: set the type fields first, then the fields that depend
    on them (see "Fields that depend on each other" under Mechanical in the
    Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.core_types.HVACSystem` instance.
    """
    return copy.deepcopy(DEFAULT_HVAC_SYSTEM)


def get_default_fan_system_template() -> FanSystem:
    """Return a deep copy of the default fan system template.

    Defaults to motor nameplate HP compliance method with no fans and no
    pressure drop credits.

    Returns:
        A new :class:`~comcheck_api.types.core_types.FanSystem` instance.
    """
    return copy.deepcopy(DEFAULT_FAN_SYSTEM)


def get_default_fan_template() -> Fan:
    """Return a deep copy of the default fan template.

    Defaults to an unspecified fan type with 0.0 volume and no efficiency data.

    These are the starting values of COMcheck Web's Add dialog, not a
    finished fan: set the type fields first, then the fields that depend
    on them (see "Fields that depend on each other" under Mechanical in the
    Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.core_types.Fan` instance.
    """
    return copy.deepcopy(DEFAULT_FAN)


def get_default_hvac_plant_template() -> HVACPlant:
    """Return a deep copy of the default HVAC plant template.

    Defaults to a heating plant with hot water boiler (100 kBtu/hr capacity)
    and forced draft.

    These are the starting values of COMcheck Web's Add dialog, not a
    finished plant: set the type fields first, then the fields that depend
    on them (see "Fields that depend on each other" under Mechanical in the
    Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.core_types.HVACPlant` instance.
    """
    return copy.deepcopy(DEFAULT_HVAC_PLANT)


def get_default_water_heater_template() -> ServiceWaterHeatingSystem:
    """Return a deep copy of the default service water heating system template.

    Defaults to a storage water heater with unknown fuel type, 1 quantity,
    0 storage capacity, and a 75 input rating (kBtu/h for gas or oil,
    kW for electric).

    These are the starting values of COMcheck Web's Add dialog, not a
    finished water heater: set the type fields first, then the fields that depend
    on them (see "Fields that depend on each other" under Mechanical in the
    Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.core_types.ServiceWaterHeatingSystem` instance.
    """
    return copy.deepcopy(DEFAULT_WATER_HEATER)
