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
    interior lighting space initialized. ``powerDensity`` is 0: the backend
    gives the lighting power density from ``wholeBldgType`` and the energy
    code, so you don't need to set it.  Each call gets a fresh unique ``key``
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

    An above-deck roof (``ABOVE_DECK_ROOF``) with nothing else entered: every
    other field is ``None``, except ``orientation``
    (``UNSPECIFIED_ORIENTATION``), an empty ``description`` and no skylights.
    Set the actual roof type, ``grossArea`` and R-values, then calculate the
    U-factor with :meth:`~comcheck_api.client.COMcheckClient.update_uvalues`.
    Left uninsulated, the calculated U-factor is that of an uninsulated roof.
    ``highAlbedoRoofReqType`` is ``None``: whether a cool roof applies depends
    on the energy code, climate zone and roof type. Where it's required (under
    ASHRAE 90.1, insulation entirely above deck in climate zones 0-3), set it,
    or the engine reports "Invalid Assembly Type(s)": the roof's cool-roof
    option (with its solar reflectance or index and thermal emittance), an
    exemption, or ``HA_ROOF_DATA_NOT_AVAILABLE``.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``Roof`` instance.
    """
    return copy.deepcopy(DEFAULT_ROOF)


def get_default_ag_wall_template() -> AgWall:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.AgWall` template.

    A wood-frame wall at 16 in. on center (``WOOD_FRAME_16_AG_WALL``) with
    nothing else entered: the orientation is
    unspecified, and the area, R-values, ``propUValue`` and
    ``effectiveUFactor`` are ``None``. Set the actual wall type, orientation,
    area and R-values, then calculate the U-factors with
    :meth:`~comcheck_api.client.COMcheckClient.update_uvalues`. For an
    ``OTHER_AG_WALL``, enter ``propUValue`` yourself: ``update_uvalues``
    doesn't calculate it for "other" types.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``AgWall`` instance.
    """
    return copy.deepcopy(DEFAULT_AG_WALL)


def get_default_floor_template() -> Floor:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Floor` template.

    An uninsulated unheated slab on grade (``UNHEATED_SLAB_ON_GRADE`` with
    ``insulationPosition`` ``NO_INSULATION``); every other field is ``None``
    except an unspecified orientation. A slab-on-grade floor needs an
    ``insulationPosition``: without one the engine calculates an F-factor of
    0, so :meth:`~comcheck_api.client.COMcheckClient.update_uvalues` raises.
    For slab-on-grade
    floors ``grossArea`` is the slab perimeter in ft, not an area, and
    ``propUValue`` is an F-factor.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``Floor`` instance.
    """
    return copy.deepcopy(DEFAULT_FLOOR)


def get_default_bg_wall_template() -> BgWall:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.BgWall` template.

    A concrete basement wall (``CONCRETE_BG_WALL``) of medium-weight
    concrete, 6 in. thick (``concreteDensity`` 95 lb/ft³,
    ``concreteThickness`` 6 in.); every other field is ``None`` except an
    unspecified orientation and ``grossArea``, ``wallHeight`` and
    ``wallHeightBelowGrade``, which are 0 because the model requires numbers
    for them. Set ``wallHeight``: with a height of 0 the engine calculates a
    U-factor of 0, so
    :meth:`~comcheck_api.client.COMcheckClient.update_uvalues` raises.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``BgWall`` instance.
    """
    return copy.deepcopy(DEFAULT_BG_WALL)


def get_default_skylight_template() -> Skylight:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Skylight` template.

    Starts as a curbed skylight (``CURB_SKYLIGHT``) with a ``METAL`` frame,
    no glazing type, 0 sq ft gross area, and no ``propUValue``, ``propShgc``
    or ``propVt``. Set ``frameType`` and ``curbType`` to match the skylight, and
    enter the product's rated values; ``propVt`` must be greater than 0.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``Skylight`` instance.
    """
    return copy.deepcopy(DEFAULT_SKYLIGHT)


def get_default_window_template() -> Window:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Window` template.

    Starts as a non-operable window (``windowOpenType``
    ``NON_OPERABLE_WINDOW``) with a ``METAL`` frame, no glazing type, an
    unspecified orientation, 0 sq ft gross area, and no ``propUValue``,
    ``propShgc`` or ``propVt``. Set ``frameType`` and ``windowOpenType`` to
    match the window, and enter the product's rated values; ``propVt`` must
    be greater than 0.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``Window`` instance.
    """
    return copy.deepcopy(DEFAULT_WINDOW)


def get_default_door_template() -> Door:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Door` template.

    An insulated metal door (``INSUL_METAL_DOOR``). The area, ``propUValue``
    and every other field are ``None`` except an unspecified orientation.

    ``assemblyType`` is empty, so the ``add_*_to_project`` operation
    generates a name; set one to name it yourself (see
    ``project_envelope_operations``).

    Returns:
        A new ``Door`` instance.
    """
    return copy.deepcopy(DEFAULT_DOOR)


def get_default_thermal_bridge_template() -> ThermalBridge:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.ThermalBridge` template.

    Starts blank: no type,
    category or compliance type, and no psi factor, chi factor or length. It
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

    These are starting values, not a finished space: set ``activityType``
    (the template's bank activity is a placeholder, not a suggestion) and
    ``floorArea`` (ft2, 0 here), and
    ``ceilingHeight`` (ft) when the energy code uses it (see "Fields that
    depend on each other" under Interior Lighting in the Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.common_types.InteriorSpace` instance.
    """
    return copy.deepcopy(DEFAULT_INTERIOR_SPACE_AREA)


def get_default_fixture_template() -> Fixture:
    """Return a deep copy of the default :class:`~comcheck_api.types.core_types.Fixture` template.

    Starts as ``fixtureType`` "Fixture", LED,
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

    Starts as a parking area with ``isTradable`` ``True``, a ``useQuantity``
    of 0 and an empty
    :class:`~comcheck_api.types.core_types.ExteriorLightingSpace`. Set
    ``exteriorType``, then ``useQuantity`` in that type's unit, and set
    ``isTradable`` to whether that type is tradable. If you don't, it stays
    ``True``: compliance checks and the report still use the right value for
    the type, but the exterior lighting page in COMcheck Web shows the area
    under the wrong total. Leave out ``quantityUnits``: the backend works it
    out from the type (see "Fields that depend on each other" under Exterior
    Lighting in the Project Defaults docs).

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

    Starts as an unspecified type with a capacity
    of 0.0 W. Set ``renewableSystemType`` and ``renewableSystemCapacity`` in
    ``renewableSystemCapacityUnit`` (W unless you change the unit).

    Returns:
        A new :class:`~comcheck_api.types.core_types.RenewableSystem` instance.
    """
    return copy.deepcopy(DEFAULT_RENEWABLE_SYSTEM)


def get_default_offsite_renewable_procurement_template() -> OffsiteRenewableProcurement:
    """Return a deep copy of the default offsite renewable procurement template.

    Starts as an unspecified type with 0.0
    kWh per year. Set ``offsiteRenewableProcurementType`` and
    ``offsiteRenewableEnergy`` (kWh per year).

    Returns:
        A new :class:`~comcheck_api.types.core_types.OffsiteRenewableProcurement` instance.
    """
    return copy.deepcopy(DEFAULT_OFFSITE_RENEWABLE_PROCUREMENT)


def get_default_hvac_system_template() -> HVACSystem:
    """Return a deep copy of the default HVAC system template.

    Defaults to no cooling or heating equipment (``NO_COOLING_EQUIPMENT``,
    ``NO_HEATING_EQUIPMENT``) with an unknown fuel and condenser, no
    economizer, single-duct distribution, 0 capacities and efficiencies, and
    no fan system assigned.

    These are starting values, not a finished system: set the type fields first, then the fields that depend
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

    These are starting values, not a finished fan: set the type fields first, then the fields that depend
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

    These are starting values, not a finished plant: set the type fields first, then the fields that depend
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

    These are starting values, not a finished water heater: set the type fields first, then the fields that depend
    on them (see "Fields that depend on each other" under Mechanical in the
    Project Defaults docs).

    Returns:
        A new :class:`~comcheck_api.types.core_types.ServiceWaterHeatingSystem` instance.
    """
    return copy.deepcopy(DEFAULT_WATER_HEATER)
