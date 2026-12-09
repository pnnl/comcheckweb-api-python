"""Registry for unique component identifiers.

The registry tracks every ID that has been issued or imported so that
:func:`generate_id_with_prefix` never produces duplicates.

Which registry is used depends on where the call happens:

- Inside a project operation (every ``add_*`` and ``update_*`` function),
  the registry is built from the IDs already in that project, so numbering
  only depends on that project. Two projects handled by the same process (or
  by different threads or async tasks) don't affect each other. This is done
  by :func:`comcheck_api.utilities.identifier_guard.guard_project_ids`.
- Outside one, for example ``append_subcomponent`` called directly on a model,
  the process-wide default registry is used. Call :func:`reset_registry`
  between independent projects if you work that way.

:func:`id_registry_scope` makes any block of code use its own registry.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Generator

from pydantic import BaseModel


class IdRegistry:
    """A set of used IDs plus the highest number issued for each prefix."""

    def __init__(self) -> None:
        self._used_ids: set[str] = set()
        self._prefix_counters: dict[str, int] = {}

    def register(self, id: str) -> None:
        """Reserve an existing ID so it is not issued again.

        Args:
            id: The existing ID string to reserve.
        """
        if id in self._used_ids:
            return
        self._used_ids.add(id)

        prefix, number = _parse_prefix_number(id)
        if prefix and number and number > self._prefix_counters.get(prefix, 0):
            self._prefix_counters[prefix] = number

    def generate(self, prefix: str) -> str:
        """Issue a new ID of the form ``"<prefix> <n>"``.

        Args:
            prefix: The prefix string (e.g. ``"Door:Door"``).

        Returns:
            A new ID that this registry has not issued or reserved before.
        """
        counter = self._prefix_counters.get(prefix, 0) + 1
        while True:
            candidate = f"{prefix} {counter}"
            if candidate not in self._used_ids:
                self._used_ids.add(candidate)
                self._prefix_counters[prefix] = counter
                return candidate
            counter += 1

    def release(self, id: str) -> None:
        """Release an ID so it may be reused. Prefix counters are not lowered.

        Args:
            id: The ID string to release.
        """
        self._used_ids.discard(id)

    def reset(self) -> None:
        """Forget every ID and prefix counter."""
        self._used_ids.clear()
        self._prefix_counters.clear()

    def __contains__(self, id: object) -> bool:
        return id in self._used_ids


_default_registry = IdRegistry()
_current_registry: ContextVar[IdRegistry | None] = ContextVar(
    "comcheck_id_registry", default=None
)


def current_registry() -> IdRegistry:
    """Return the registry in effect: the active scope's, else the default."""
    return _current_registry.get() or _default_registry


@contextmanager
def id_registry_scope(
    registry: IdRegistry | None = None,
) -> Generator[IdRegistry, None, None]:
    """Use ``registry`` (or a new empty one) for every ID issued in the block.

    The scope is held in a :class:`~contextvars.ContextVar`, so it only
    applies to the current thread or async task.

    Args:
        registry: The registry to use. A new empty one if ``None``.

    Yields:
        The registry in effect inside the block.
    """
    registry = registry if registry is not None else IdRegistry()
    token = _current_registry.set(registry)
    try:
        yield registry
    finally:
        _current_registry.reset(token)


def registry_for_project(project: BaseModel) -> IdRegistry:
    """Build a registry holding every generated-style ID already in ``project``.

    Every model with an ID prefix (see ``get_model_info``) is visited,
    including nested ones such as windows in walls, so a new ID is unique
    across the whole project, not just within one list.

    Args:
        project: The project (or any model) to scan.

    Returns:
        A new registry with those IDs reserved.
    """
    # Imported here: data_manager imports this module.
    from comcheck_api.managers.data_manager import get_model_info

    registry = IdRegistry()

    def visit(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                visit(item)
            return
        if not isinstance(value, BaseModel):
            return
        # Read __dict__ rather than getattr: getattr on deprecated fields warns.
        fields = value.__dict__
        info = get_model_info(type(value))
        if info and info.id_prefix:
            current = fields.get(info.identifier)
            if isinstance(current, str) and current:
                registry.register(current)
        for name in type(value).model_fields:
            visit(fields.get(name))

    visit(project)
    return registry


def has_active_scope() -> bool:
    """Whether an :func:`id_registry_scope` is active in this thread or task."""
    return _current_registry.get() is not None


def register_existing_id(id: str) -> None:
    """Reserve an existing ID in the current registry.

    Args:
        id: The existing ID string to reserve.
    """
    current_registry().register(id)


def generate_id_with_prefix(prefix: str) -> str:
    """Issue a new ``"<prefix> <n>"`` ID from the current registry.

    Args:
        prefix: The prefix string (e.g. ``"Door:Door"``).

    Returns:
        A new unique ID string.
    """
    return current_registry().generate(prefix)


def release_id(id: str) -> None:
    """Release an ID in the current registry so it may be reused.

    Args:
        id: The ID string to release.
    """
    current_registry().release(id)


def reset_registry() -> None:
    """Clear the current registry (the default one outside any scope)."""
    current_registry().reset()


def _parse_prefix_number(id: str) -> tuple[str, int | None]:
    """Parse a prefix and optional trailing number from a composite ID.

    Args:
        id: An ID string such as ``"Door:Door 5"``.

    Returns:
        A ``(prefix, number)`` tuple where *number* is ``None`` when the ID
        has no trailing integer.
    """
    parts = id.rsplit(" ", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return parts[0], int(parts[1])
    return id, None


__all__ = [
    "IdRegistry",
    "current_registry",
    "generate_id_with_prefix",
    "has_active_scope",
    "id_registry_scope",
    "register_existing_id",
    "registry_for_project",
    "release_id",
    "reset_registry",
]
