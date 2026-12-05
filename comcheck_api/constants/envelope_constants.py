"""Envelope constants for COMcheck projects."""

from uuid import uuid4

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
from comcheck_api.utilities.common import get_random_number

DEFAULT_WINDOW: Window = Window.model_validate(
    {
        "adjacentSpaceBuildingType": "WHOLE_BUILDING_OFFICE",
        "adjacentSpaceType": "ADJACENT_SPACE_EXTERIOR",
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "altExemptType": None,
        "assemblyType": "Window:Default Window",
        "bldgUseKey": str(uuid4()),
        "constructionType": "NON_RESIDENTIAL",
        "description": "",
        "exemptionType": "ENV_EXEMPTION_NONE",
        "frameType": "METAL",
        "glazingMaterialType": "GLASS_GLAZING_MAT",
        "glazingType": "TRIPLE_PANE",
        "grossArea": 300,  # ft2
        "isSiteShading": False,
        "orientation": "NORTH",
        "perfDataType": "PERF_TYPE_NFRC",
        "preAltPropShgc": 0.25,
        "preAltPropUval": 0.35,
        "productId": "WIN-001",
        "productType": "FACTORY_ASSEMBLED_WINDOW",
        "propProjectionFactor": 0.5,  # overhang depth / window height
        "propShgc": 0.25,  # SHGC
        "propUValue": 0.35,  # Btu/(h·ft2·°F)
        "propVt": 0.65,  # visible transmittance
        "solarType": "CLEAR",
        "windowOpenType": "NON_OPERABLE_WINDOW",
        "cavityRValue": 0,
        "continuousRValue": 0,
    }
)

DEFAULT_DOOR: Door = Door.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "altExemptType": None,
        "assemblyType": "Door:Default Door",
        "bldgUseKey": str(uuid4()),
        "cavityRValue": 0,
        "continuousRValue": 0,
        "constructionType": None,
        "description": None,
        "doorEntranceType": "ENTRANCE_DOOR",
        "doorOpenType": "SWINGING_DOOR",
        "doorType": "INSUL_METAL_DOOR",
        "exemptionType": None,
        "frameType": None,
        "glazingMaterialType": None,
        "glazingType": None,
        "grossArea": 23,  # ft2
        "isSiteShading": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "perfDataType": None,
        "preAltPropShgc": 0,
        "preAltPropUval": None,
        "productId": None,
        "productType": None,
        "propProjectionFactor": 0,
        "propShgc": 0,
        "propUValue": 0.37,  # Btu/(h·ft2·°F)
        "propVt": None,
        "solarType": None,
    }
)

DEFAULT_SKYLIGHT: Skylight = Skylight.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "assemblyType": "Skylight:Default Skylight",
        "bldgUseKey": "",
        "curbType": "NO_CURB_SKYLIGHT",
        "description": "",
        "exemptionType": None,
        "frameType": "METAL",
        "glazingMaterialType": "GLASS_GLAZING_MAT",
        "glazingType": "DOUBLE_PANE_LOWE",
        "grossArea": 100,  # ft2
        "isSiteShading": None,
        "orientation": "UNSPECIFIED_ORIENTATION",
        "perfDataType": None,
        "preAltPropShgc": 0,
        "productId": None,
        "productType": None,
        "propProjectionFactor": 0,
        "propShgc": 0.35,  # SHGC
        "propUValue": 0.5,  # Btu/(h·ft2·°F)
        "propVt": None,
        "solarType": "TINTED",
    }
)

DEFAULT_ROOF: Roof = Roof.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "assemblyType": "Roof:Default Roof",
        "bldgUseKey": str(uuid4()),
        "cavityRValue": 0,
        "continuousRValue": 37,  # h·ft2·°F/Btu
        "description": "",
        "exemptionType": None,
        "grossArea": 6000,  # ft2
        "highAlbedoRoofReqType": "HA_ROOF_REQ_UNSPECIFIED",  # no cool-roof exemption claimed
        "orientation": "UNSPECIFIED_ORIENTATION",
        "propUValue": 0.026,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "purlinSpacing": 0,
        "roofInsulType": None,
        "roofType": "ABOVE_DECK_ROOF",
        "skylight": [],
        "solarReflectance": 0,
        "solarReflectanceIndex": 0,
        "thermalEmittance": 0,
    }
)

DEFAULT_FLOOR: Floor = Floor.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "altExemptType": None,
        "assemblyType": "Floor:Default Floor",
        "bldgUseKey": str(uuid4()),
        "cavityRValue": 0,
        "constructionType": None,
        "continuousRValue": 15,  # h·ft2·°F/Btu
        "depthOfInsulation": 4,  # code: 1–4 = ft of perimeter insulation, 93–99 = fully insulated
        "description": "",
        "exemptionType": None,
        "floorExposedFrameType": None,
        "floorType": "HEATED_SLAB_ON_GRADE",
        "grossArea": 320,  # slab perimeter in ft for slab-on-grade floors, ft2 otherwise
        "hasEdgeInsul": None,
        "insulationPosition": "VERTICAL",
        "orientation": "UNSPECIFIED_ORIENTATION",
        "propUValue": 0.72,  # F-factor, Btu/(h·ft·°F), for slabs; calculated by client.update_uvalues
        "slabFullInsulBelowMinRValue": 0,
    }
)

DEFAULT_AG_WALL: AgWall = AgWall.model_validate(
    {
        "adjacentSpaceType": None,
        "agWallConstructionDetailsType": "NONE",
        "agWallExteriorFinishDetailsType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "assemblyType": "Ext Wall:Default Exterior Wall",
        "bldgUseKey": str(uuid4()),
        "cavityRValue": 20,  # h·ft2·°F/Btu
        "cmuType": None,
        "concreteDensity": 0,
        "concreteThickness": 0,
        "continuousRValue": 10,  # h·ft2·°F/Btu
        "description": "",
        "door": [],
        "effectiveUFactor": 0.048,  # calculated by client.update_uvalues
        "exemptionType": None,
        "furringType": None,
        "grossArea": 4800,  # ft2, including windows and doors
        "heatCapacity": 0,
        "insulationPosition": None,
        "nextToUncondSpace": None,
        "orientation": "NORTH",
        "otherWallType": "NONE",
        "propUValue": 0.048,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "thermalBridge": [],
        "thermalBridgeAdjustmentFactor": None,
        "thermalBridgeExceptionType": "THERMAL_BRIDGE_EXCEPTION_NONE",
        "wallType": "METAL_FRAME_24_AG_WALL",
        "window": [],
    }
)

DEFAULT_THERMAL_BRIDGE: ThermalBridge = ThermalBridge.model_validate(
    {
        "chiFactor": 0,
        "id": get_random_number(),
        "numberOfPoints": 0,
        "psiFactor": 0.177,  # Btu/(h·ft·°F)
        "thermalBridgeCategory": "THERMAL_BRIDGE_LINEAR",
        "thermalBridgeComplianceType": "THERMAL_BRIDGE_PRESCRIPTIVE",
        "thermalBridgeLength": 100,  # ft
        "thermalBridgeType": "THERMAL_BRIDGE_FLOOR_TO_WALL_INTERSECTION",
    }
)

DEFAULT_BG_WALL: BgWall = BgWall.model_validate(
    {
        "adjacentSpaceType": None,
        "allowanceType": "ENV_ALLOWANCE_NONE",
        "altExemptType": None,
        "assemblyType": "Basement:Default Basement",
        "bldgUseKey": "",
        "cavityRValue": 20,  # h·ft2·°F/Btu
        "cmuType": None,
        "concreteDensity": 95,  # lb/ft3, one of 85, 95, 115, 135, 144 (95 = medium weight)
        "concreteThickness": 6,  # in., one of 3–12
        "constructionType": None,
        "continuousRValue": 10,  # h·ft2·°F/Btu
        "description": "",
        "door": [],
        "exemptionType": None,
        "furringType": "WOOD_FURRING",
        "grossArea": 3000,  # ft2
        "heatCapacity": 0,
        "insulationPosition": None,
        "orientation": "NORTH",
        "propUValue": 0.037,  # Btu/(h·ft2·°F), calculated by client.update_uvalues
        "wallHeight": 9,  # ft
        "wallHeightBelowGrade": 6,  # ft
        "wallType": "CONCRETE_BG_WALL",
        "window": [],
    }
)

DEFAULT_ENVELOPE: Envelope = Envelope(
    agWall=[], bgWall=[], roof=[], floor=[], door=[], window=[], skylight=[]
)

# TODO: add values to other assemblies
DEFAULT_ASSEMBLIES = {
    "Window": DEFAULT_WINDOW,
    "Roof": DEFAULT_ROOF,
    "Skylight": DEFAULT_SKYLIGHT,
    "AgWall": DEFAULT_AG_WALL,
    "BgWall": DEFAULT_BG_WALL,
    "Door": DEFAULT_DOOR,
    "Floor": DEFAULT_FLOOR,
}
