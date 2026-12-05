"""Interior lighting constants for COMcheck projects."""

from comcheck_api.types.core_types import (
    ActivityUse,
    ActivityTypeOptions,
    Fixture,
    InteriorLightingSpace,
    LightingTypeOptions,
)

DEFAULT_INTERIOR_SPACE_AREA: ActivityUse = ActivityUse(
    key="__unset__",  # key is a placeholder — callers must set it to the parent WholeBldgUse.key
    areaDescription="Space 1",  # identifier for the ActivityUse within its parent WholeBldgUse
    # The website's first space type; choose the space's actual type.
    activityType=ActivityTypeOptions.ACTIVITY_BANK_ACTIVITY,
    floorArea=0.0,  # ft2, must be set (the website requires at least 1)
    ceilingHeight=0.0,  # ft, only used by codes that ask for it; 0 otherwise
    # powerDensity and internalLoad come from activityType and are left unset.
    interiorLightingSpace=InteriorLightingSpace(
        altExemptType=None,
        description="",
        numFixturesAlteredOrAdded=0,
        postAltTotalWattage=0.0,  # W
        preAltNumberFixtures=0,
        preAltTotalWattage=0.0,  # W
        allowanceType=None,
        exemptionType=None,
        allowanceFloorArea=0.0,  # ft2
        rcrFloorToWorkplaneHeight=0.0,  # ft
        rcrPerimeter=0.0,  # ft
        rcrWorkplaneToLuminaireHeight=0.0,  # ft
        fixture=[],
    ),
)

DEFAULT_FIXTURE: Fixture = Fixture(
    description="",
    fixtureType="Fixture",  # identifier, unique within the lighting space
    lightingType=LightingTypeOptions.LED,
    fixtureWattage=0.0,  # W per fixture
    quantity=1,
    lightingControl=[],
)
