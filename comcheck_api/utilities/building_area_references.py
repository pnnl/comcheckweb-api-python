"""Find what refers to a building area through ``bldgUseKey``.

Envelope assemblies (roofs, walls, floors, windows, doors, skylights) and
energy credits (``efficiencyPackages``) point at a building area with
``bldgUseKey``, which must match a ``lighting.wholeBldgUse[].key``.

Windows, doors and skylights can sit nested in a wall or roof, or at the top
level of ``envelope`` (alteration projects); both places are covered.

An energy credit with ``bldgUseKey`` of ``None`` applies to the whole project
and is not an orphan. An envelope assembly must always name a building area.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator

from pydantic.experimental.missing_sentinel import MISSING

from comcheck_api.types.core_types import ComBuilding

# Envelope list name -> names of the nested lists its items hold.
ENVELOPE_LISTS: dict[str, tuple[str, ...]] = {
    "roof": ("skylight",),
    "agWall": ("window", "door"),
    "bgWall": ("window", "door"),
    "floor": (),
    "window": (),
    "door": (),
    "skylight": (),
}


@dataclass(frozen=True)
class BuildingAreaReference:
    """One item that refers to a building area.

    Attributes:
        loc: Location of the item in the project, e.g.
            ``("envelope", "agWall", 0, "window", 1)``.
        identifier: The item's identifier (``assemblyType`` for envelope
            items, ``type`` for energy credits).
        bldg_use_key: The ``bldgUseKey`` the item holds.
    """

    loc: tuple[str | int, ...]
    identifier: Any
    bldg_use_key: Any

    @property
    def path(self) -> str:
        """Dotted location, e.g. ``envelope.agWall.0.window.1``."""
        return ".".join(str(part) for part in self.loc)

    @property
    def is_envelope(self) -> bool:
        """Whether the item is an envelope assembly (not an energy credit)."""
        return self.loc[0] == "envelope"

    def __str__(self) -> str:
        return f"{self.path} ({self.identifier})"


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def iter_building_area_references(
    project: ComBuilding,
) -> Iterator[BuildingAreaReference]:
    """Yield every envelope assembly and energy credit with a ``bldgUseKey``.

    Energy credits whose ``bldgUseKey`` is ``None`` apply to the whole project
    and are skipped.

    Args:
        project: The project to scan.

    Yields:
        One :class:`BuildingAreaReference` per item.
    """
    envelope = getattr(project, "envelope", None)
    if envelope is not None:
        for list_name, nested_names in ENVELOPE_LISTS.items():
            for index, item in enumerate(_as_list(getattr(envelope, list_name, None))):
                loc: tuple[str | int, ...] = ("envelope", list_name, index)
                yield BuildingAreaReference(
                    loc, getattr(item, "assemblyType", None), item.bldgUseKey
                )
                for nested_name in nested_names:
                    for child_index, child in enumerate(
                        _as_list(getattr(item, nested_name, None))
                    ):
                        yield BuildingAreaReference(
                            (*loc, nested_name, child_index),
                            getattr(child, "assemblyType", None),
                            child.bldgUseKey,
                        )

    packages = getattr(project, "efficiencyPackages", MISSING)
    for index, package in enumerate(_as_list(packages)):
        if package.bldgUseKey is not None:
            yield BuildingAreaReference(
                ("efficiencyPackages", index),
                getattr(package, "type", None),
                package.bldgUseKey,
            )


def building_area_keys(project: ComBuilding) -> set[Any]:
    """Return the keys of every building area in ``lighting.wholeBldgUse``."""
    lighting = getattr(project, "lighting", None)
    areas = _as_list(getattr(lighting, "wholeBldgUse", None))
    return {area.key for area in areas}


def find_building_area_references(
    project: ComBuilding, building_area_key: str
) -> list[BuildingAreaReference]:
    """Return every item whose ``bldgUseKey`` is ``building_area_key``.

    Args:
        project: The project to scan.
        building_area_key: The building area ``key`` to look for.

    Returns:
        The matching references, envelope items first.
    """
    return [
        ref
        for ref in iter_building_area_references(project)
        if ref.bldg_use_key == building_area_key
    ]


def find_orphaned_building_area_references(
    project: ComBuilding,
) -> list[BuildingAreaReference]:
    """Return every item whose ``bldgUseKey`` matches no building area.

    An envelope assembly with an empty or ``None`` ``bldgUseKey`` counts as
    orphaned. A project-wide energy credit (``bldgUseKey`` of ``None``) does
    not.

    Args:
        project: The project to scan.

    Returns:
        The orphaned references.
    """
    keys = building_area_keys(project)
    return [
        ref
        for ref in iter_building_area_references(project)
        if ref.bldg_use_key not in keys
    ]


def require_building_area_unused(
    project: ComBuilding,
    building_area_key: str,
    action: str,
    include_credits: bool = True,
) -> None:
    """Raise if anything still refers to ``building_area_key``.

    Args:
        project: The project to scan.
        building_area_key: The building area ``key``.
        action: What the caller is trying to do, used in the message
            (e.g. ``"remove"``).
        include_credits: Whether energy credits count as uses.

    Raises:
        ValueError: If any item refers to the building area. The message lists
            the items.
    """
    refs = [
        ref
        for ref in find_building_area_references(project, building_area_key)
        if include_credits or ref.is_envelope
    ]
    if refs:
        listed = ", ".join(str(ref) for ref in refs)
        raise ValueError(
            f"Cannot {action} building area '{building_area_key}': it is still "
            f"used by {len(refs)} item(s): {listed}"
        )


__all__ = [
    "BuildingAreaReference",
    "ENVELOPE_LISTS",
    "building_area_keys",
    "find_building_area_references",
    "find_orphaned_building_area_references",
    "iter_building_area_references",
    "require_building_area_unused",
]
