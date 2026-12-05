"""Renewable energy constants for COMcheck projects."""

from comcheck_api.types.core_types import (
    OffsiteRenewableProcurement,
    OffsiteRenewableProcurementType,
    RenewableSystem,
    RenewableSystemTypeOptions,
    RenewableSystemCapacityUnitOptions,
)

DEFAULT_RENEWABLE_SYSTEM: RenewableSystem = RenewableSystem(
    description="Renewable System",
    # COMcheck Web starts a new system as unspecified; set the actual type.
    renewableSystemType=RenewableSystemTypeOptions.RENEWABLE_SYSTEM_TYPE_UNSPECIFIED,
    renewableSystemCapacity=0.0,  # in renewableSystemCapacityUnit (W here)
    renewableSystemCapacityUnit=RenewableSystemCapacityUnitOptions.RENEWABLE_SYSTEM_UNIT_WATT,
)

DEFAULT_OFFSITE_RENEWABLE_PROCUREMENT: OffsiteRenewableProcurement = (
    OffsiteRenewableProcurement(
        description="Offsite Procurement",
        offsiteRenewableProcurementType=OffsiteRenewableProcurementType.OFFSITE_RENEWABLE_PROCUREMENT_UNSPECIFIED,
        offsiteRenewableEnergy=0.0,  # kWh per year
    )
)
