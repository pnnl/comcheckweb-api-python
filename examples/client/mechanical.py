"""Example of calculating mechanical efficiency requirements with the COMcheck API client."""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.defaults import (
    get_default_fan_template,
    get_default_hvac_plant_template,
    get_default_hvac_system_template,
    get_default_project_template,
    get_default_water_heater_template,
)
from comcheck_api.types.core_types import (
    CondenserTypeOptions,
    CoolingEquipmentTypeOptions,
    EconomizerTypeOptions,
    EnergyCodeOptions,
    FanTypeOptions,
    FanVolumeTypeOptions,
    FuelTypeOptions,
    HeatingEquipmentTypeOptions,
    SWHFuelTypeOptions,
    SWHSystemTypeOptions,
    ZoneLayoutOptions,
    FanSystem,
    FanSystemPressureDropCredits,
    Fan,
    HVAC,
)

# Initialize client
load_dotenv(override=True)
client = COMcheckClient()
api_key = os.getenv("COM_API_KEY") or "your-api-key-here"
client.set_api_key(api_key)

# Build an IECC 2024 project
project = get_default_project_template()
project.control.code = EnergyCodeOptions.CEZ_IECC2024
energy_code = str(project.control.code)

# The templates hold starting values (types unknown, numbers 0). Each example sets the type fields first, then the fields that
# depend on them, then sizes. The required efficiencies the API returns come
# with their units.


def supply_fan(description: str) -> Fan:
    """A constant-volume supply fan: 4,000 cfm, 5 HP nameplate, 3.5 HP design brake, FEI 1.1."""
    fan = get_default_fan_template()
    fan.description = description
    fan.fanType = FanTypeOptions.FAN_TYPE_SUPPLY
    fan.fanVolumeType = FanVolumeTypeOptions.FAN_VOLUME_TYPE_CONSTANT
    fan.volume = 4000.0  # cfm
    fan.nameplateHp = 5.0  # HP
    fan.designBrakeHp = 3.5  # HP, for the brake HP method
    fan.fanEfficiency = 1.1  # FEI (the fan's rating)
    return fan


# Example 1: Calculate water heater efficiency requirements
print("=== Water Heater Efficiency ===")
water_heater = get_default_water_heater_template()
water_heater.description = "Domestic Hot Water"
water_heater.swhSystemType = SWHSystemTypeOptions.STORAGE_WATER_HEATER
water_heater.fuelType = SWHFuelTypeOptions.GAS
water_heater.inputRating = 199.0  # kBtu/h for gas (kW for electric)
water_heater.storageCapacity = 100.0  # gallons
efficiency = client.calculate_water_heater_efficiency(water_heater, energy_code)
for desc, eff in efficiency.items():
    print(f"{desc}: {eff.minEfficiency} - {eff.maxEfficiency} {eff.efficiencyUnits}")

# Example 2: Calculate HVAC system efficiency requirements
print("\n=== HVAC System Efficiency ===")
hvac_system = get_default_hvac_system_template()
hvac_system.description = "Rooftop Unit 1"
hvac_system.quantity = 2
hvac_system.coolingEquipment = CoolingEquipmentTypeOptions.ROOFTOP_PACKAGE_UNIT
hvac_system.condenser = CondenserTypeOptions.AIR_COOLED
hvac_system.coolingEquipCapacity = 90.0  # kBtu/h
hvac_system.heatingEquipment = HeatingEquipmentTypeOptions.CENTRAL_FURNACE
hvac_system.fuel = FuelTypeOptions.GAS
hvac_system.heatingEquipCapacity = 150.0  # kBtu/h
hvac_system.economizer = EconomizerTypeOptions.AIR_ECONOMIZER
hvac_system.zone = ZoneLayoutOptions.SINGLE_ZONE
hvac_eff = client.calculate_hvac_system_efficiency(hvac_system, energy_code)
for desc, eff in hvac_eff.items():
    print(f"{desc}:")
    print(f"  Cooling: {eff.minCoolingEfficiency} {eff.coolingEfficiencyUnits}")
    if eff.minHeatingEfficiency:
        print(f"  Heating: {eff.minHeatingEfficiency} {eff.heatingEfficiencyUnits}")

# Example 3: Validate economizer requirements
print("\n=== Economizer Validation ===")
validation = client.validate_hvac_system_economizer(hvac_system, energy_code)
print(f"Complies: {validation.complies}")
print(f"Limit without economizer: {validation.coolCapLimitNoEconomizer}")

# Example 4: Calculate plant efficiency requirements
print("\n=== Plant Efficiency ===")
plant = get_default_hvac_plant_template()  # starts as a hot water heating plant
plant.description = "Boiler 1"
plant.boilerFuel = FuelTypeOptions.GAS
plant.heatingPlantCapacity = 1000.0  # kBtu/h
plant_eff = client.calculate_plant_efficiency(plant, energy_code)
for desc, eff in plant_eff.items():
    print(f"{desc}:")
    if eff.plantMinHeatingEfficiency:
        print(
            f"  Minimum heating efficiency: {eff.plantMinHeatingEfficiency} {eff.heatingEfficiencyUnits}"
        )
    if eff.plantRequiredCoolingEfficiency:
        print(f"  Required cooling efficiency: {eff.plantRequiredCoolingEfficiency}")

# Example 5: Calculate fan pressure drop credit
print("\n=== Fan Pressure Drop Credit ===")
# The credit scales with the air volume through the filter, so it is 0
# unless cfm is set.
credit = FanSystemPressureDropCredits(
    type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
    cfm=4000.0,
)
credit_value = client.calculate_fan_pressure_drop_credit(credit, energy_code)
print(f"Pressure drop credit: {credit_value}")

# Example 6: Check fan system compliance
print("\n=== Fan System Compliance ===")
fan_system = FanSystem(
    description="Supply Fan System 1",
    complyMethod="FAN_SYSTEM_MOTOR_NAMEPLATE_HP",
    fan=[supply_fan("Supply Fan 1")],
)
compliance = client.check_fan_system_compliance(fan_system, energy_code)
print(f"Complies: {compliance.complies}")
print(f"Method: {compliance.complyMethod}")
print(f"Proposed: {compliance.proposed}, Max allowed: {compliance.maxAllowed}")
print(f"Message: {compliance.complianceMessage}")

# Example 7: Calculate a fan's maximum motor nameplate HP
print("\n=== Fan Maximum Nameplate HP ===")
# Only designBrakeHp and brakeHp are sent; brakeHp defaults to 0 when unset.
fan = supply_fan("Supply Fan 1")
max_hp = client.calculate_fan_maximum_allowable_hp(fan, energy_code)
print(f"Maximum motor nameplate HP: {max_hp}")

# Example 8: Project write-back for fan system compliance
print("\n=== Update Fan System Compliance in Project ===")
project.hvac = HVAC(
    hvacSystem=[],
    hvacPlant=[],
    fanSystem=[
        FanSystem(
            description="Main Supply Fan System",
            complyMethod="FAN_SYSTEM_MOTOR_BRAKE_HP",
            fan=[supply_fan("Supply Fan 1")],
            pressureDropCredits=[
                FanSystemPressureDropCredits(
                    type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
                    cfm=4000.0,
                )
            ],
        )
    ],
)

# Brake HP method: the engine calculates each fan's brakeHp (maximum bhp) and
# maxNameplateHp from designBrakeHp, so don't enter them. Run this before the
# compliance check, which fails until brakeHp is filled in.
project = client.update_fan_maximum_allowable_hp(project, "Main Supply Fan System")
fs = project.hvac.fanSystem[0]
fan = fs.fan[0]
print(f"Updated fan brake HP: {fan.brakeHp}, max nameplate HP: {fan.maxNameplateHp}")

# Update pressure drop credit values
project = client.update_fan_pressure_drop_credits(project, "Main Supply Fan System")
credit = fs.pressureDropCredits[0]
print(f"Updated pressure drop credit: {credit.pressureDropCredit}")

# Update compliance fields
project = client.update_fan_system_compliance(project, "Main Supply Fan System")
fs = project.hvac.fanSystem[0]
print(f"Updated fan system - Complies: {fs.complies}, Method: {fs.complyMethod}")

client.close()
