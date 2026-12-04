"""Mechanical system constants for COMcheck projects."""

from comcheck_api.types.core_types import (
    HVACSystem,
    FanSystem,
    Fan,
    HVACPlant,
    ServiceWaterHeatingSystem,
    HeatingEquipmentTypeOptions,
    CoolingEquipmentTypeOptions,
    CondenserTypeOptions,
    DistributionTypeOptions,
    EconomizerTypeOptions,
    EconomizerExceptionOptions,
    FanControlOptions,
    FuelTypeOptions,
    ZoneLayoutOptions,
    HeatPumpTypeOptions,
    FanSystemComplianceMethodOptions,
    FanTypeOptions,
    FanVolumeTypeOptions,
    PressureDropTypeOptions,
    FanEfficiencyExceptionTypeOptions,
    PlantTypeOptions,
    HeatingPlantTypeOptions,
    BoilerDraftTypeOptions,
    CompliancePathOptions,
    EquipmentEfficiencyRequirementExceptionOptions,
    SWHSystemTypeOptions,
    SWHFuelTypeOptions,
    SWHSystemDrawPatternTypeOptions,
    SWHSystemSubTypeOptions,
)

# Field structure follows the UI's Add dialog (add-water-heater/initial-state.ts).
# Equipment types and sizes are the most common values in projects submitted
# on COMcheck Web (sample of 1,449 recent submissions, December 2026).
# Proposed efficiencies stay 0: users must enter the rated values of the
# equipment they install.
# Electric storage is the most common water heater (44%).
DEFAULT_WATER_HEATER: ServiceWaterHeatingSystem = ServiceWaterHeatingSystem(
    description="",
    systemType="Water Heater",
    swhSystemType=SWHSystemTypeOptions.STORAGE_WATER_HEATER,
    fuelType=SWHFuelTypeOptions.ELECTRIC,
    quantity=1,
    storageCapacity=30.0,  # gal
    propSwhEquipEfficiency=0.0,
    circulationPump=False,
    heatTraceTapeInstalled=False,
    poolSystem=False,
    # Only applies when poolSystem is true; submitted projects leave it null.
    heatPumpPoolHeater=None,
    combinedSystem=False,
    inputRating=6.0,  # kW for electric (kBtu/h for gas or oil)
    swhSystemDrawPatternType=SWHSystemDrawPatternTypeOptions.UNKNOWN_DRAW_PATTERN,
    swhSystemSubType=SWHSystemSubTypeOptions.WATER_HEATER_STANDARD,
    efficiencyRequirementException=EquipmentEfficiencyRequirementExceptionOptions.EFF_EXCEPTION_UNSPECIFIED,
    altExemptType=None,
)

# Field structure follows the UI's Add dialog (add-hvac/initial-form-state.ts).
# Equipment types and sizes are the most common values in projects submitted
# on COMcheck Web (sample of 1,449 recent submissions, December 2026).
# Proposed efficiencies stay 0: users must enter the rated values of the
# equipment they install.
# No HVAC system type dominates; this is a packaged rooftop unit with a gas
# furnace, air-cooled condenser and air economizer (the most common
# single-package combination), sized at its median capacities.
DEFAULT_HVAC_SYSTEM: HVACSystem = HVACSystem(
    description="",
    systemType="HVAC",
    condenser=CondenserTypeOptions.AIR_COOLED,
    constVolMixingBox=False,
    coolingEquipCapacity=90.0,  # kBtu/hr
    coolingEquipment=CoolingEquipmentTypeOptions.ROOFTOP_PACKAGE_UNIT,
    descriptionCoolEquip="Cooling Equip",
    descriptionHeatEquip="Heating Equip",
    distribution=DistributionTypeOptions.SINGLE_DUCT,
    economizer=EconomizerTypeOptions.AIR_ECONOMIZER,
    economizerException=EconomizerExceptionOptions.NO_ECONOMIZER_EXCEPTION,
    electricReheat=False,
    fanControl=FanControlOptions.UNKNOWN_FAN_CONTROL,
    fanPoweredVav=False,
    fanSystemKey=None,
    fuel=FuelTypeOptions.GAS,
    heatingEquipCapacity=150.0,  # kBtu/hr
    heatingEquipment=HeatingEquipmentTypeOptions.CENTRAL_FURNACE,
    heatPump=HeatPumpTypeOptions.NO_HEATPUMP_TYPE,
    hydronicReheat=False,
    isHeatingSysWeatherized=False,
    perimeterSystem=False,
    propCoolingEquipEfficiencyPartial=0.0,
    propCoolingEquipEfficiency=0.0,
    propHeatingEquipEfficiency=0.0,
    quantity=1,
    quantityCoolEquip=1,
    quantityHeatEquip=1,
    reheatRecoolCoil=False,
    returnFanHp=0.0,
    steamReheat=False,
    supplyFanHp=0.0,
    supplyStaticPressure=0.0,
    totalFanHp=0.0,
    varAirBox=False,
    varAirVolMixingBox=False,
    zone=ZoneLayoutOptions.SINGLE_ZONE,
    altExemptType=None,
    spaceHeatingSystemException=None,
)

# Field structure follows the UI's Add dialog (add-plant/initial-values.ts,
# toBoiler). A gas-fired hot water boiler with forced draft is the most common
# heating plant in submitted projects; 1,000 kBtu/hr is its median capacity.
# The proposed efficiency stays 0: users must enter the boiler's rating.
DEFAULT_HVAC_PLANT: HVACPlant = HVACPlant(
    description="",
    systemType="HEATING_PLANT",
    plantType=PlantTypeOptions.HEATING_PLANT,
    heatingPlant=HeatingPlantTypeOptions.HOTWATER_PLANT,
    heatingPlantCapacity=1000.0,  # kBtu/hr
    boilerFuel=FuelTypeOptions.GAS,
    boilerDraftType=BoilerDraftTypeOptions.FORCED_DRAFT,
    quantity=1,
    propHeatingPlantEfficiency=0.0,
    twoPipeSystem=False,
    waterloopHeatPump=False,
    compliancePath=CompliancePathOptions.COMPLIANCE_PATH_A,
    efficiencyRequirementException=EquipmentEfficiencyRequirementExceptionOptions.EFF_EXCEPTION_UNSPECIFIED,
    altExemptType=None,
)

# Field structure follows the UI's Add dialog (add-fan-system/initial-values.ts).
# Nameplate HP is the most common compliance method (72%), and 95% of
# submitted fan systems don't serve an allowance area with flow control.
DEFAULT_FAN_SYSTEM: FanSystem = FanSystem(
    description="",
    description2="",
    complyMethod=FanSystemComplianceMethodOptions.FAN_SYSTEM_MOTOR_NAMEPLATE_HP,
    hasPressureDropCredits=False,
    pressureDropCredits=[],
    fan=[],
    servesAllowanceAreaWithFlowControl=False,
)

# Field structure follows the UI's Add dialog (fanUnderEdit). A constant-volume
# supply fan is the most common fan in submitted projects; 3,000 cfm and 3 HP
# are typical for it. Efficiencies stay 0.
DEFAULT_FAN: Fan = Fan(
    description="",
    fanType=FanTypeOptions.FAN_TYPE_SUPPLY,
    fanVolumeType=FanVolumeTypeOptions.FAN_VOLUME_TYPE_CONSTANT,
    volume=3000.0,  # cfm
    designBrakeHp=0.0,
    brakeHp=0.0,
    nameplateHp=3.0,
    fanEfficiency=0.0,
    totalFanEfficiency=0.0,
    fanDesignEfficiency=0.0,
    fanEfficiencyExceptionType=FanEfficiencyExceptionTypeOptions.FAN_EFFICIENCY_EXCEPTION_TYPE_UNSPECIFIED,
)


# designCredit that COMcheck Web sets for each pressure drop credit type
# (front-end-ui add-fan-system/credit-logic-util.ts). For these types the value
# is fixed: the engine applies it and the UI doesn't let users change it.
# add_pressure_drop_credit_to_fan_system fills it in, as the UI does.
FIXED_PRESSURE_DROP_DESIGN_CREDITS: dict[PressureDropTypeOptions, float] = {
    PressureDropTypeOptions.FULLY_DUCTED_RETURN_ANDOR_EXHAUST_AIR_SYSTEMS: 0.5,
    PressureDropTypeOptions.FULLY_DUCTED_RETURN_ANDOR_EXHAUST_AIR_SYSTEMS_IN_LABORATORIES_OR_VIVARIUM_SYSTEMS: 2.15,
    PressureDropTypeOptions.RETURN_ANDOR_EXHAUST_AIR_FLOW_CONTROL_DEVICES: 0.5,
    PressureDropTypeOptions.PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12: 0.5,
    PressureDropTypeOptions.PARTICULATE_FILTRATION_CREDIT_MERV_13_THRU_15: 0.9,
    PressureDropTypeOptions.COIL_RUNAROUND_LOOP: 0.6,
    PressureDropTypeOptions.SOUND_ATTENUATION_SECTION: 0.15,
    PressureDropTypeOptions.EXHAUST_SYSTEM_SERVING_FUME_HOODS: 0.35,
    PressureDropTypeOptions.LABORATORY_AND_VIVARIUM_EXHAUST_SYSTEMS_IN_HIGH_RISE_BUILDINGS: 0.25,
    PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_OTHER_THAN_COIL_RUNAROUND_LOOP: 0.5,
}

# Pressure drop credit types whose designCredit the user enters (the device's
# pressure drop). The UI starts them at 0.0; the credit is 0 until it's set.
VARIABLE_PRESSURE_DROP_CREDIT_TYPES: frozenset[PressureDropTypeOptions] = frozenset({
    PressureDropTypeOptions.EXHAUST_FILTERS_SCRUBBERS_OR_OTHER_EXHAUST_TREATMENT,
    PressureDropTypeOptions.PARTICULATE_FILTRATION_CREDIT_MERV_16_AND_GREATER_AND_ELECTRONICALLY_ENHANCED_FILTERS,
    PressureDropTypeOptions.CARBON_AND_OTHER_GAS_PHASE_AIR_CLEANERS,
    PressureDropTypeOptions.BIOSAFETY_CABINET,
    PressureDropTypeOptions.EVAPORATIVE_HUMIDIFIER_COOLER_IN_SERIES_WITH_ANOTHER_COOLING_COIL,
    PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_PRESSURE_DROP_OF_DEVICE,
})
