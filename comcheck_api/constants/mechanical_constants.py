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

DEFAULT_WATER_HEATER: ServiceWaterHeatingSystem = ServiceWaterHeatingSystem(
    description="",
    systemType="Water Heater",
    swhSystemType=SWHSystemTypeOptions.STORAGE_WATER_HEATER,
    fuelType=SWHFuelTypeOptions.UNKNOWN_FUEL,
    quantity=1,
    storageCapacity=0.0,  # gallons
    propSwhEquipEfficiency=0.0,  # standby loss for electric, % Et otherwise
    circulationPump=False,
    heatTraceTapeInstalled=False,
    poolSystem=False,
    # Only applies when poolSystem is true; leave it unset otherwise.
    heatPumpPoolHeater=None,
    combinedSystem=False,
    inputRating=75.0,  # kBtu/h for gas or oil, kW for electric
    swhSystemDrawPatternType=SWHSystemDrawPatternTypeOptions.UNKNOWN_DRAW_PATTERN,
    swhSystemSubType=SWHSystemSubTypeOptions.WATER_HEATER_STANDARD,
    efficiencyRequirementException=EquipmentEfficiencyRequirementExceptionOptions.EFF_EXCEPTION_UNSPECIFIED,
    altExemptType=None,
)

DEFAULT_HVAC_SYSTEM: HVACSystem = HVACSystem(
    description="",
    systemType="HVAC",
    condenser=CondenserTypeOptions.UNKNOWN_CONDENSER,
    constVolMixingBox=False,
    coolingEquipCapacity=0.0,  # kBtu/h (tons for some system types)
    coolingEquipment=CoolingEquipmentTypeOptions.NO_COOLING_EQUIPMENT,
    descriptionCoolEquip="Cooling Equip",
    descriptionHeatEquip="Heating Equip",
    distribution=DistributionTypeOptions.SINGLE_DUCT,
    economizer=EconomizerTypeOptions.NO_ECONOMIZER,
    economizerException=EconomizerExceptionOptions.NO_ECONOMIZER_EXCEPTION,
    electricReheat=False,
    fanControl=FanControlOptions.UNKNOWN_FAN_CONTROL,
    fanPoweredVav=False,
    fanSystemKey=None,
    fuel=FuelTypeOptions.UNKNOWN_FUEL,
    heatingEquipCapacity=0.0,  # kBtu/h
    heatingEquipment=HeatingEquipmentTypeOptions.NO_HEATING_EQUIPMENT,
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
    zone=ZoneLayoutOptions.UNKNOWN_ZONE,
    altExemptType=None,
    spaceHeatingSystemException=None,
)

DEFAULT_HVAC_PLANT: HVACPlant = HVACPlant(
    description="",
    systemType="HEATING_PLANT",
    plantType=PlantTypeOptions.HEATING_PLANT,
    heatingPlant=HeatingPlantTypeOptions.HOTWATER_PLANT,
    heatingPlantCapacity=100.0,  # kBtu/h
    boilerDraftType=BoilerDraftTypeOptions.FORCED_DRAFT,
    quantity=1,
    propHeatingPlantEfficiency=0.0,
    twoPipeSystem=False,
    waterloopHeatPump=False,
    compliancePath=CompliancePathOptions.COMPLIANCE_PATH_A,
    efficiencyRequirementException=EquipmentEfficiencyRequirementExceptionOptions.EFF_EXCEPTION_UNSPECIFIED,
    altExemptType=None,
)

DEFAULT_FAN_SYSTEM: FanSystem = FanSystem(
    description="",
    description2="",
    complyMethod=FanSystemComplianceMethodOptions.FAN_SYSTEM_MOTOR_NAMEPLATE_HP,
    hasPressureDropCredits=False,
    pressureDropCredits=[],
    fan=[],
    servesAllowanceAreaWithFlowControl=None,
)

DEFAULT_FAN: Fan = Fan(
    description="",
    fanType=FanTypeOptions.FAN_TYPE_UNSPECIFIED,
    fanVolumeType=FanVolumeTypeOptions.FAN_VOLUME_TYPE_UNSPECIFIED,
    volume=0.0,  # cfm
    # Inputs: nameplateHp (the motor's rated HP) and, for the brake HP method,
    # designBrakeHp (the fan's bhp at design conditions).
    # For the brake HP method, client.update_fan_maximum_allowable_hp
    # calculates brakeHp (maximum bhp) and maxNameplateHp (largest motor
    # allowed); neither needs to be entered. Leave brakeHp at 0; it stays 0
    # rather than None because the backend rejects a saved null for it.
    # maxNameplateHp may be left out.
    designBrakeHp=0.0,  # HP
    brakeHp=0.0,  # HP, calculated by client.update_fan_maximum_allowable_hp
    nameplateHp=0.0,  # HP
    fanEfficiency=0.0,  # FEI (FEG in older codes)
    totalFanEfficiency=0.0,  # %
    fanDesignEfficiency=0.0,  # %
    fanEfficiencyExceptionType=FanEfficiencyExceptionTypeOptions.FAN_EFFICIENCY_EXCEPTION_TYPE_UNSPECIFIED,
)


# designCredit for the pressure drop credit types whose value is fixed: the
# engine applies it, and add_pressure_drop_credit_to_fan_system fills it in.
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

# The input the user enters for each pressure drop credit type, besides cfm,
# and what it is, as COMcheck Web asks for it (front-end-ui
# credit-logic-util.ts labelChoice). Types not listed only need cfm.
# designCredit is the device's pressure drop in in. w.c.; for the types that
# take it, it isn't in FIXED_PRESSURE_DROP_DESIGN_CREDITS.
PRESSURE_DROP_CREDIT_INPUTS: dict[PressureDropTypeOptions, tuple[str, str]] = {
    PressureDropTypeOptions.EXHAUST_FILTERS_SCRUBBERS_OR_OTHER_EXHAUST_TREATMENT: (
        "designCredit",
        "pressure drop at design conditions, in. w.c.",
    ),
    PressureDropTypeOptions.EVAPORATIVE_HUMIDIFIER_COOLER_IN_SERIES_WITH_ANOTHER_COOLING_COIL: (
        "designCredit",
        "pressure drop at design conditions, in. w.c.",
    ),
    PressureDropTypeOptions.BIOSAFETY_CABINET: (
        "designCredit",
        "pressure drop at design conditions, in. w.c.",
    ),
    PressureDropTypeOptions.PARTICULATE_FILTRATION_CREDIT_MERV_16_AND_GREATER_AND_ELECTRONICALLY_ENHANCED_FILTERS: (
        "designCredit",
        "clean filter pressure drop, in. w.c.",
    ),
    PressureDropTypeOptions.CARBON_AND_OTHER_GAS_PHASE_AIR_CLEANERS: (
        "designCredit",
        "clean filter pressure drop, in. w.c.",
    ),
    PressureDropTypeOptions.LABORATORY_AND_VIVARIUM_EXHAUST_SYSTEMS_IN_HIGH_RISE_BUILDINGS: (
        "verticalDuctLength",
        "vertical duct length, ft",
    ),
    PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_OTHER_THAN_COIL_RUNAROUND_LOOP: (
        "recoveryEffectiveness",
        "energy recovery effectiveness, a fraction from 0 to 1",
    ),
    PressureDropTypeOptions.HEAT_RECOVERY_DEVICE_PRESSURE_DROP_OF_DEVICE: (
        "recoveryEffectiveness",
        "energy recovery effectiveness, a fraction from 0 to 1",
    ),
}
