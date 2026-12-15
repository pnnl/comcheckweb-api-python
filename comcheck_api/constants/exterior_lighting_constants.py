"""Exterior lighting constants for COMcheck projects."""

from comcheck_api.types.core_types import (
    ExteriorLightingSpace,
    ExteriorUse,
    ExteriorUseTypeOptions,
)

DEFAULT_EXTERIOR_AREA: ExteriorUse = ExteriorUse(
    areaDescription="Ext Area 1",  # identifier for the exterior area
    exteriorType=ExteriorUseTypeOptions.EXTERIOR_PARKING_AREA,
    # True for the default type (a parking area is tradable). Compliance and
    # the report use the engine's value for exteriorType whatever is saved,
    # but the COMcheck Web exterior lighting page uses the saved value.
    isTradable=True,
    useQuantity=0.0,  # in the type's unit (ft2, ft of door width, ...)
    # quantityUnits is left out: the backend works it out from exteriorType.
    # powerDensity (the allowance per unit) is calculated.
    powerDensity=0.0,
    exteriorLightingSpace=ExteriorLightingSpace(
        description="",
        numFixturesAlteredOrAdded=0,
        postAltTotalWattage=0.0,  # W
        preAltNumberFixtures=0,
        preAltTotalWattage=0.0,  # W
        altExemptType=None,
        fixture=[],
    ),
)
