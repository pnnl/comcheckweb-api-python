"""Defaults for required sections that legacy project data stores as ``null``.

Projects saved before a section existed in COMcheck Web can come back from the
API with that section set to ``null`` (for example ``renewable`` on projects last
saved in 2023). The generated models in :mod:`comcheck_api.types.core_types`
require these sections, so such projects would fail validation.

:class:`~comcheck_api.types.custom_base_model.CustomBaseModel` replaces a
``None`` value for a field listed here with a copy of its default before
validation. The next save then writes a valid section.

This module is hand-written (``core_types`` is generated) and must not import
the generated models.
"""

from copy import deepcopy
from typing import Any

DEFAULT_RENEWABLE: dict[str, Any] = {
    "renewableException": "RENEWABLE_ONSITE_EXCEPTION_NONE",
    "numberOfFloors": 1,
    "largestThreeFloorArea": 0,
    "requiredCapacity": 0,
    "proposedCapacity": 0,
    "roofAreaForRenewable": 0,
    "requiredOffsiteRenewableEnergy": 0,
    "proposedOffsiteRenewableEnergy": 0,
    "renewableSystem": [],
    "offsiteRenewableProcurement": [],
}

# Model class name -> {field name: default used when the input value is None}
NULL_SECTION_DEFAULTS: dict[str, dict[str, Any]] = {
    "ComBuilding": {"renewable": DEFAULT_RENEWABLE},
}


def fill_null_sections(model_name: str, data: Any) -> Any:
    """Return ``data`` with ``None`` sections replaced by their defaults.

    Args:
        model_name: Name of the model class being validated.
        data: Raw input to the model validator.

    Returns:
        ``data`` unchanged if nothing needs filling, otherwise a shallow copy
        with the defaults filled in.
    """
    defaults = NULL_SECTION_DEFAULTS.get(model_name)
    if not defaults or not isinstance(data, dict):
        return data
    missing = [name for name in defaults if name in data and data[name] is None]
    if not missing:
        return data
    filled = dict(data)
    for name in missing:
        filled[name] = deepcopy(defaults[name])
    return filled
