"""Project-level ID guard: keep item identifiers unique and non-empty.

Every list item with a generated ID (see ``get_model_info``: ``assemblyType``
for envelope items, ``areaDescription`` for interior spaces and exterior
areas, ``description`` for mechanical and renewable items) is looked up by
that identifier, so two items sharing one, or an item without one, can no
longer be found reliably.

Where an identifier must be unique follows how the operations look items up:

- windows, doors and skylights are found anywhere in the project (nested in a
  wall or roof, or at the top level of ``envelope``), so their identifiers are
  unique per model type across the whole project;
- every other item is found within its own list (interior spaces within their
  building area, fans within their fan system...), so its identifier is
  unique within that list.

:func:`guard_project_ids` wraps every ``add_*`` and ``update_*`` project
operation. While the operation runs, generated IDs are numbered from the IDs
already in its project (see :mod:`comcheck_api.utilities.id_registry`).
Afterwards, the project it returns is checked against the one it was given.
Only problems the operation introduced are reported: duplicates already
present in loaded project data are kept, as the list managers do when
loading.
"""

from __future__ import annotations

import functools
from collections import defaultdict
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

from comcheck_api.utilities.id_registry import (
    has_active_scope,
    id_registry_scope,
    registry_for_project,
)

F = TypeVar("F", bound=Callable[..., Any])

# Model names whose identifiers are unique across the whole project.
PROJECT_WIDE_MODELS = frozenset({"Window", "Door", "Skylight"})


def identifier_problems(project: BaseModel) -> list[str]:
    """Return a description of every duplicate or empty identifier.

    Args:
        project: The project (or any model) to scan.

    Returns:
        One message per problem, sorted, e.g.
        ``"assemblyType 'Window:Window 1' is used by envelope.agWall.0.window.0
        and envelope.agWall.1.window.0"``.
    """
    return sorted(_problems(project).values())


def _problems(project: BaseModel) -> dict[tuple[Any, ...], str]:
    """Map a stable key for each problem to its message.

    The key holds the scope, the field and the identifier (or the item's path
    for a missing identifier), not the paths of the duplicates, so a problem
    that was already there matches itself after an update.
    """
    # Imported here: data_manager imports the id registry, which imports models.
    from comcheck_api.managers.data_manager import get_model_info

    # scope -> identifier -> paths
    scopes: dict[tuple[str, str], dict[Any, list[str]]] = defaultdict(
        lambda: defaultdict(list)
    )
    problems: dict[tuple[Any, ...], str] = {}

    def visit(value: Any, path: str) -> None:
        if isinstance(value, list):
            for index, item in enumerate(value):
                visit(item, f"{path}.{index}" if path else str(index))
            return
        if not isinstance(value, BaseModel):
            return
        # Read __dict__ rather than getattr: getattr on deprecated fields warns.
        fields = value.__dict__
        info = get_model_info(type(value))
        if info and info.id_prefix:
            identifier = fields.get(info.identifier)
            model_name = type(value).__name__
            if not isinstance(identifier, str) or not identifier.strip():
                problems[("missing", path)] = (
                    f"{path} ({model_name}) has no {info.identifier}"
                )
            else:
                list_path = path.rsplit(".", 1)[0]
                scope = model_name if model_name in PROJECT_WIDE_MODELS else list_path
                scopes[(scope, info.identifier)][identifier].append(path)
        for name in type(value).model_fields:
            visit(fields.get(name), f"{path}.{name}" if path else name)

    visit(project, "")

    for (scope, field), by_identifier in scopes.items():
        for identifier, paths in by_identifier.items():
            if len(paths) > 1:
                problems[("duplicate", scope, field, identifier)] = (
                    f"{field} '{identifier}' is used by {' and '.join(paths)}"
                )
    return problems


def require_no_new_identifier_problems(
    before: BaseModel, after: BaseModel
) -> None:
    """Raise if ``after`` has duplicate or empty identifiers ``before`` didn't.

    Args:
        before: The project as given to the operation.
        after: The project the operation is about to return.

    Raises:
        ValueError: Listing every new problem.
    """
    old = _problems(before)
    new = sorted(
        message for key, message in _problems(after).items() if key not in old
    )
    if new:
        raise ValueError("Change rejected: " + "; ".join(new))


def guard_project_ids(func: F) -> F:
    """Decorate a project operation with the project-level ID guard.

    The decorated function's first argument must be the project, and it must
    return the changed project (operations work on a copy). The decorator:

    1. runs the operation with a registry built from the project's own IDs
       (:func:`~comcheck_api.utilities.id_registry.registry_for_project`), so
       generated IDs don't depend on other projects in the process and are
       unique across this one;
    2. raises ``ValueError`` if the result has a duplicate or empty
       identifier that the input didn't. The caller's project is unchanged.

    When a guarded operation calls another one, the inner call runs inside
    the outer one's registry and is checked as part of the outer result.
    """

    @functools.wraps(func)
    def wrapper(project: Any, *args: Any, **kwargs: Any) -> Any:
        if has_active_scope():
            return func(project, *args, **kwargs)
        with id_registry_scope(registry_for_project(project)):
            updated = func(project, *args, **kwargs)
        require_no_new_identifier_problems(project, updated)
        return updated

    return wrapper  # type: ignore[return-value]


__all__ = [
    "PROJECT_WIDE_MODELS",
    "guard_project_ids",
    "identifier_problems",
    "require_no_new_identifier_problems",
]
