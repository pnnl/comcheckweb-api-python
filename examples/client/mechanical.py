"""Example of calculating mechanical efficiency requirements with the COMcheck API client."""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.defaults import (
    get_default_hvac_plant_template,
    get_default_hvac_system_template,
    get_default_project_template,
    get_default_water_heater_template,
)
from comcheck_api.types.core_types import (
    CondenserTypeOptions,
    CoolingEquipmentTypeOptions,
    EnergyCodeOptions,
    FuelTypeOptions,
    HeatingEquipmentTypeOptions,
    SWHFuelTypeOptions,
    SWHSystemTypeOptions,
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

# Example 1: Calculate water heater efficiency requirements
print("=== Water Heater Efficiency ===")
water_heater = get_default_water_heater_template()
water_heater.description = "Domestic Hot Water"
water_heater.swhSystemType = SWHSystemTypeOptions.STORAGE_WATER_HEATER
water_heater.fuelType = SWHFuelTypeOptions.GAS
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
hvac_system.coolingEquipCapacity = 80.0  # kBtu/hr
hvac_system.heatingEquipment = HeatingEquipmentTypeOptions.CENTRAL_FURNACE
hvac_system.fuel = FuelTypeOptions.GAS
hvac_system.heatingEquipCapacity = 100.0  # kBtu/hr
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
print(f"Limit without economizer: {validation.coolingCapLimitNoEconomizer}")

# Example 4: Calculate plant efficiency requirements
print("\n=== Plant Efficiency ===")
plant = get_default_hvac_plant_template()  # gas hot water boiler, 1,000 kBtu/hr
plant.description = "Boiler 1"
plant_eff = client.calculate_plant_efficiency(plant, energy_code)
for desc, eff in plant_eff.items():
    print(f"{desc}:")
    if eff.plantMinHeatingEfficiency:
        print(f"  Minimum heating efficiency: {eff.plantMinHeatingEfficiency} {eff.heatingEfficiencyUnits}")
    if eff.plantRequiredCoolingEfficiency:
        print(f"  Required cooling efficiency: {eff.plantRequiredCoolingEfficiency}")

# Example 5: Calculate fan pressure drop credit
print("\n=== Fan Pressure Drop Credit ===")
# The credit scales with airflow, so it is 0 unless cfm is set.
credit = FanSystemPressureDropCredits(
    type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
    cfm=1000.0,
)
credit_value = client.calculate_fan_pressure_drop_credit(credit, energy_code)
print(f"Pressure drop credit: {credit_value}")

# Example 6: Check fan system compliance
print("\n=== Fan System Compliance ===")
fan_system = FanSystem(
    description="Supply Fan System 1",
    complyMethod="FAN_SYSTEM_MOTOR_NAMEPLATE_HP",
)
compliance = client.check_fan_system_compliance(fan_system, energy_code)
print(f"Complies: {compliance.complies}")
print(f"Method: {compliance.complyMethod}")
print(f"Proposed: {compliance.proposed}, Max allowed: {compliance.maxAllowed}")
print(f"Message: {compliance.complianceMessage}")

# Example 7: Calculate fan maximum allowable HP
print("\n=== Fan Maximum Allowable HP ===")
# Only designBrakeHp and brakeHp are sent; brakeHp defaults to 0 when unset.
fan = Fan(
    description="Supply Fan 1",
    designBrakeHp=5.0,
)
max_hp = client.calculate_fan_maximum_allowable_hp(fan, energy_code)
print(f"Maximum allowable nameplate HP: {max_hp}")

# Example 8: Project write-back for fan system compliance
print("\n=== Update Fan System Compliance in Project ===")
project.hvac = HVAC(
    hvacSystem=[],
    hvacPlant=[],
    fanSystem=[
        FanSystem(
            description="Main Supply Fan System",
            complyMethod="FAN_SYSTEM_MOTOR_NAMEPLATE_HP",
            fan=[Fan(description="Supply Fan 1", designBrakeHp=5.0)],
            pressureDropCredits=[
                FanSystemPressureDropCredits(
                    type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
                    cfm=1000.0,
                )
            ],
        )
    ],
)

# Update compliance fields
project = client.update_fan_system_compliance(project, "Main Supply Fan System")
fs = project.hvac.fanSystem[0]
print(f"Updated fan system - Complies: {fs.complies}, Method: {fs.complyMethod}")

# Update pressure drop credit values
project = client.update_fan_pressure_drop_credits(project, "Main Supply Fan System")
credit = fs.pressureDropCredits[0]
print(f"Updated pressure drop credit: {credit.pressureDropCredit}")

# Update maximum allowable HP on each fan
project = client.update_fan_maximum_allowable_hp(project, "Main Supply Fan System")
fan = fs.fan[0]
print(f"Updated fan max nameplate HP: {fan.maxNameplateHp}")

client.close()
