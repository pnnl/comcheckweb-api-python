"""Fields whose ``null`` from the API is loaded as the field's default.

Projects saved before the API validated against ``comCheck.schema.json`` can
store ``null`` in fields the schema (and the COMcheck Web backend) require a
value for, such as ``Envelope.applyWindowPctAllowanceForDaylighting``. The
API returns them as ``null``, and saving such a project back unchanged would
be rejected. COMcheck Web sends a value for them instead (``?? false``), and
the package does the same: when a project is loaded, a ``null`` in one of
these fields is replaced with the field's default.

The fields are read from the bundled schema: those that don't allow ``null``
and have a non-null default. The generated models type them as nullable, so
the schema is the only place that says ``null`` isn't valid.
``assemblyType`` is excluded: it is the component's unique name, which a
default can't stand in for.
"""

import json
from functools import cache
from importlib.resources import files
from typing import Any

_NEVER_DEFAULTED = frozenset({"assemblyType"})


@cache
def _definitions() -> dict[str, Any]:
    schema = files("comcheck_api.schemas").joinpath("comCheck.schema.json")
    return json.loads(schema.read_text(encoding="utf-8"))["definitions"]


def _resolve(prop: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in prop:
        name = prop["$ref"].rsplit("/", 1)[-1]
        prop = {**_definitions()[name], **{k: v for k, v in prop.items() if k != "$ref"}}
    return prop


def _allows_null(prop: dict[str, Any]) -> bool:
    prop = _resolve(prop)
    for key in ("anyOf", "oneOf"):
        if key in prop:
            return any(_allows_null(option) for option in prop[key])
    if "enum" in prop:
        return None in prop["enum"]
    kind = prop.get("type")
    if kind is None:
        return "properties" not in prop and "items" not in prop
    return kind == "null" or (isinstance(kind, list) and "null" in kind)


@cache
def null_as_default_fields(model_name: str) -> frozenset[str]:
    """Return the fields of ``model_name`` whose ``null`` means "use the default"."""
    properties = (_definitions().get(model_name) or {}).get("properties") or {}
    return frozenset(
        name
        for name, prop in properties.items()
        if name not in _NEVER_DEFAULTED
        and prop.get("default") is not None
        and not _allows_null(prop)
    )
