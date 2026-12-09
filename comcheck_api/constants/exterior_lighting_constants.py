"""Exterior lighting constants for COMcheck projects."""

from comcheck_api.types.core_types import (
    ExteriorLightingSpace,
    ExteriorUse,
    ExteriorUseTypeOptions,
)

DEFAULT_EXTERIOR_AREA: ExteriorUse = ExteriorUse(
    areaDescription="Ext Area 1",  # identifier for the exterior area
    exteriorType=ExteriorUseTypeOptions.EXTERIOR_PARKING_AREA,
    useQuantity=0.0,  # in the type's unit (ft2, ft of door width, ...)
    # isTradable and quantityUnits are left out: the backend works them out
    # from exteriorType. powerDensity (the allowance per unit) is calculated.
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
