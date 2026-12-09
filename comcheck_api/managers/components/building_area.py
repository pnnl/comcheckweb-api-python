"""Building area list manager for COMcheck projects."""

from typing import Any
from uuid import uuid4

from pydantic import BaseModel

from comcheck_api.types.core_types import WholeBldgUse
from comcheck_api.managers.data_manager import DataManager


class BuildingAreaListManager(DataManager[WholeBldgUse]):
    """Manager for WholeBldgUse (building area) items.

    On top of the generic :class:`DataManager` behavior, this manager:

    - generates a UUID ``key`` for a new building area that has none, and
    - requires ``areaDescription`` to be unique across building areas, since
      interior lighting results are keyed by description.
    """

    model_type = WholeBldgUse

    def _validate_item(self, item: WholeBldgUse | dict[str, Any]) -> WholeBldgUse:
        """Fill in a missing ``key`` before validating, since ``key`` is required."""
        if isinstance(item, dict) and item.get("key") in (None, ""):
            item = {**item, "key": str(uuid4())}
        return super()._validate_item(item)

    def generate_identifier(self, item: WholeBldgUse, strict: bool = True) -> None:
        """Assign a UUID ``key`` when missing and enforce unique descriptions.

        Args:
            item: The building area being added.
            strict: See :meth:`DataManager.generate_identifier`. Description
                uniqueness is only enforced when ``strict`` is ``True`` so that
                existing project data still loads.

        Raises:
            ValueError: If ``strict`` and the key or ``areaDescription`` is
                already in use.
        """
        if item.key is None or item.key == "":
            item.__dict__["key"] = str(uuid4())

        if strict:
            self._require_unique_description(getattr(item, "areaDescription", None))

        super().generate_identifier(item, strict=strict)

    def modify_one(
        self, id_value: Any, updates: WholeBldgUse | dict[str, Any]
    ) -> WholeBldgUse:
        """Update a building area, rejecting a description another area uses."""
        new_desc = (
            updates.get("areaDescription")
            if isinstance(updates, dict)
            else (
                getattr(updates, "areaDescription", None)
                if isinstance(updates, BaseModel)
                else None
            )
        )
        self._require_unique_description(new_desc, exclude_key=id_value)
        return super().modify_one(id_value, updates)

    def _require_unique_description(
        self, area_description: Any, exclude_key: Any = None
    ) -> None:
        """Raise if another building area already has ``area_description``."""
        if not isinstance(area_description, str) or not area_description:
            return
        for area in self._data:
            if exclude_key is not None and area.key == exclude_key:
                continue
            if getattr(area, "areaDescription", None) == area_description:
                raise ValueError(
                    f"areaDescription '{area_description}' already exists in wholeBldgUse."
                )
