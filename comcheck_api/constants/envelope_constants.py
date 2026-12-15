"""Envelope constants for COMcheck projects.

The envelope templates start blank: almost every field is ``None``, with an
unspecified orientation. The roof, wall, floor and door templates have a
construction type (``ABOVE_DECK_ROOF``, ``WOOD_FRAME_16_AG_WALL``,
``CONCRETE_BG_WALL``, ``UNHEATED_SLAB_ON_GRADE`` and ``INSUL_METAL_DOOR``);
with no insulation entered, their calculated U-factors are those of
uninsulated assemblies. The window template is a non-operable
(``NON_OPERABLE_WINDOW``) ``METAL`` window, and the skylight template a
curbed (``CURB_SKYLIGHT``) ``METAL`` skylight.
``assemblyType`` (the component's name) is ``""``, so the
``add_*_to_project`` operations generate one.
``bldgUseKey`` is ``""``; the ``add_*_to_project`` operations set it to the
building area. Set the project's values before checking compliance.

Performance values (U-factors, SHGC, VT, psi and chi factors) start as
``None`` rather than 0: a U-factor or SHGC of 0 describes a perfect assembly,
so a forgotten 0 would pass compliance.
"""

from comcheck_api.types.core_types import (
    AgWall,
    BgWall,
    Door,
    Envelope,
    Floor,
    Roof,
    Skylight,
    ThermalBridge,
    Window,
)

DEFAULT_WINDOW: Window = Window.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "constructionType": None,
        "description": "",
        "exemptionType": None,
        "frameType": "METAL",
        "glazingMaterialType": None,
        "glazingType": None,
        "grossArea": 0,  # ft2
        "isSiteShading": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "perfDataType": "PERF_TYPE_OTHER",  # what COMcheck Web saves
        "preAltPropShgc": None,  # SHGC before the alteration
        "preAltPropUval": None,  # Btu/(h·ft2·°F) before the alteration
        "productId": None,
        "productType": None,
        "propProjectionFactor": 0,  # overhang depth / window height
        "propShgc": None,  # SHGC
        "propUValue": None,  # Btu/(h·ft2·°F)
        "propVt": None,  # visible transmittance
        "solarType": None,
        "windowOpenType": "NON_OPERABLE_WINDOW",  # most codes need one
        "cavityRValue": 0,
        "continuousRValue": 0,
    }
)

DEFAULT_DOOR: Door = Door.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": None,
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "cavityRValue": None,
        "continuousRValue": None,
        "constructionType": None,
        "description": "",
        "doorEntranceType": None,
        "doorOpenType": None,
        "doorType": "INSUL_METAL_DOOR",
        "exemptionType": None,
        "frameType": None,
        "glazingMaterialType": None,
        "glazingType": None,
        "grossArea": None,  # ft2
        "isSiteShading": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "perfDataType": "PERF_TYPE_OTHER",
        "preAltPropShgc": None,  # SHGC before the alteration
        "preAltPropUval": None,  # Btu/(h·ft2·°F) before the alteration
        "productId": None,
        "productType": None,
        "propProjectionFactor": None,
        "propShgc": None,  # SHGC, for glass doors
        "propUValue": None,  # Btu/(h·ft2·°F)
        "propVt": None,
        "solarType": None,
    }
)

DEFAULT_SKYLIGHT: Skylight = Skylight.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "assemblyType": "",
        "bldgUseKey": "",
        "curbType": "CURB_SKYLIGHT",
        "description": "",
        "exemptionType": None,
        "frameType": "METAL",
        "glazingMaterialType": None,
        "glazingType": None,
        "grossArea": 0,  # ft2
        "isSiteShading": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "perfDataType": "PERF_TYPE_OTHER",  # what COMcheck Web saves
        "preAltPropShgc": None,  # SHGC before the alteration
        "preAltPropUval": None,  # Btu/(h·ft2·°F) before the alteration
        "productId": None,
        "productType": None,
        "propProjectionFactor": 0,
        "propShgc": None,  # SHGC
        "propUValue": None,  # Btu/(h·ft2·°F)
        "propVt": None,  # visible transmittance
        "solarType": None,
    }
)

DEFAULT_ROOF: Roof = Roof.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": None,
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "cavityRValue": None,  # h·ft2·°F/Btu
        "constructionType": None,
        "continuousRValue": None,  # h·ft2·°F/Btu
        "description": "",
        "exemptionType": None,
        "grossArea": None,  # ft2
        "highAlbedoRoofReqType": None,  # depends on code, climate zone and roof
        "orientation": "UNSPECIFIED_ORIENTATION",
        "otherRoofType": None,
        "propUValue": None,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "purlinSpacing": None,
        "roofInsulType": None,
        "roofType": "ABOVE_DECK_ROOF",
        "skylight": [],
        "solarReflectance": None,
        "solarReflectanceIndex": None,
        "thermalEmittance": None,
    }
)

DEFAULT_FLOOR: Floor = Floor.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": None,
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "cavityRValue": None,  # h·ft2·°F/Btu
        "constructionType": None,
        "continuousRValue": None,  # h·ft2·°F/Btu
        "depthOfInsulation": None,  # code: 1–4 = ft of perimeter insulation, 93–99 = fully insulated
        "description": "",
        "exemptionType": None,
        "floorExposedFrameType": None,
        "floorType": "UNHEATED_SLAB_ON_GRADE",
        "grossArea": None,  # slab perimeter in ft for slab-on-grade floors, ft2 otherwise
        "hasEdgeInsul": None,
        "insulationPosition": "NO_INSULATION",
        "orientation": "UNSPECIFIED_ORIENTATION",
        "propUValue": None,  # F-factor, Btu/(h·ft·°F), for slabs; calculated by client.update_uvalues
        "slabFullInsulBelowMinRValue": None,
    }
)

DEFAULT_AG_WALL: AgWall = AgWall.model_validate(
    {
        "adjacentSpaceType": None,
        "agWallConstructionDetailsType": "NONE",
        "agWallExteriorFinishDetailsType": None,
        "allowanceType": None,
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "cavityRValue": None,  # h·ft2·°F/Btu
        "cmuType": None,
        "concreteDensity": None,
        "concreteThickness": None,
        "constructionType": None,
        "continuousRValue": None,  # h·ft2·°F/Btu
        "description": "",
        "door": [],
        "effectiveUFactor": None,  # calculated by client.update_uvalues
        "exemptionType": None,
        "furringType": None,
        "grossArea": None,  # ft2, including windows and doors
        "heatCapacity": None,
        "insulationPosition": None,
        "nextToUncondSpace": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "otherWallType": "NONE",
        "propUValue": None,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "thermalBridge": [],
        "thermalBridgeAdjustmentFactor": None,
        "thermalBridgeExceptionType": None,
        "wallType": "WOOD_FRAME_16_AG_WALL",
        "window": [],
    }
)

# No id: the backend assigns one when the project is saved.
DEFAULT_THERMAL_BRIDGE: ThermalBridge = ThermalBridge.model_validate(
    {
        "chiFactor": None,  # Btu/(h·°F), for point thermal bridges
        "numberOfPoints": None,
        "psiFactor": None,  # Btu/(h·ft·°F), for linear thermal bridges
        "thermalBridgeCategory": None,
        "thermalBridgeComplianceType": None,
        "thermalBridgeLength": None,  # ft
        "thermalBridgeType": None,
    }
)

DEFAULT_BG_WALL: BgWall = BgWall.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": None,
        "altExemptType": None,
        "assemblyType": "",
        "bldgUseKey": "",
        "cavityRValue": None,  # h·ft2·°F/Btu
        "cmuType": None,
        "concreteDensity": 95,  # lb/ft3, one of 85, 95, 115, 135, 144 (95 = medium weight)
        "concreteThickness": 6,  # in., one of 3–12
        "constructionType": None,
        "continuousRValue": None,  # h·ft2·°F/Btu
        "description": "",
        "door": [],
        "exemptionType": None,
        "furringType": None,
        "grossArea": 0,  # ft2
        "heatCapacity": None,
        "insulationPosition": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "propUValue": None,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "wallHeight": 0,  # ft
        "wallHeightBelowGrade": 0,  # ft
        "wallType": "CONCRETE_BG_WALL",
        "window": [],
    }
)

DEFAULT_ENVELOPE: Envelope = Envelope(
    agWall=[], bgWall=[], roof=[], floor=[], door=[], window=[], skylight=[]
)

DEFAULT_ASSEMBLIES = {
    "Window": DEFAULT_WINDOW,
    "Roof": DEFAULT_ROOF,
    "Skylight": DEFAULT_SKYLIGHT,
    "AgWall": DEFAULT_AG_WALL,
    "BgWall": DEFAULT_BG_WALL,
    "Door": DEFAULT_DOOR,
    "Floor": DEFAULT_FLOOR,
}
