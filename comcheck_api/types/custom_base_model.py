import logging
import re
import typing
from copy import deepcopy
from typing import Any, Optional, Self, TypeVar

from pydantic.main import _model_construction
from pydantic import BaseModel, model_serializer, model_validator
from comcheck_api.managers.data_manager import DataManager, get_manager_class
from comcheck_api.types.null_field_defaults import null_as_default_fields
from comcheck_api.types.null_section_defaults import fill_null_sections

_PYDANTIC_MISSING: Any
try:
    from pydantic.experimental.missing_sentinel import MISSING as _PYDANTIC_MISSING
except ImportError:
    _PYDANTIC_MISSING = None

logger = logging.getLogger(__name__)

S = TypeVar("S")

# Model class -> optional fields whose type does not allow None.
_NULL_AS_UNSET_FIELDS: dict[type, frozenset[str]] = {}


def _null_as_unset_fields(cls: type[BaseModel]) -> frozenset[str]:
    """Return the fields of ``cls`` for which an input ``None`` means "not set".

    These are the optional fields (default ``MISSING``) whose type does not
    allow ``None``, such as ``FanSystemPressureDropCredits.designCredit``, and
    the fields the schema doesn't allow ``None`` in but gives a default, such
    as ``Envelope.applyWindowPctAllowanceForDaylighting``, which then get
    their default (see :mod:`comcheck_api.types.null_field_defaults`).
    """
    fields = _NULL_AS_UNSET_FIELDS.get(cls)
    if fields is None:
        unset = frozenset(
            name
            for name, field in cls.model_fields.items()
            if _PYDANTIC_MISSING is not None
            and field.default is _PYDANTIC_MISSING
            and type(None) not in typing.get_args(field.annotation)
        )
        # Fields the schema doesn't allow null in but gives a default: their
        # key is dropped too, so they get the default.
        defaulted = null_as_default_fields(cls.__name__) & cls.model_fields.keys()
        fields = unset | defaulted
        _NULL_AS_UNSET_FIELDS[cls] = fields
    return fields


class CustomBaseModel(BaseModel):
    """Base model providing structured, type-safe manipulation of nested data components.

    Extends Pydantic's :class:`~pydantic.BaseModel` with convenience methods
    for appending, updating, and removing items in list-valued sub-component
    fields (e.g. windows on a wall, skylights on a roof).  Subclasses
    automatically gain ``add_<field>`` helper methods for every field whose
    type is itself a :class:`~pydantic.BaseModel`.
    """

    _identifier: str = "id"

    @model_validator(mode="before")
    @classmethod
    def _fill_null_sections(cls, data: Any) -> Any:
        """Replace ``None`` for required sections that legacy projects store as null.

        See :mod:`comcheck_api.types.null_section_defaults`.
        """
        return fill_null_sections(cls.__name__, data)

    @model_validator(mode="before")
    @classmethod
    def _null_optional_fields_as_unset(cls, data: Any) -> Any:
        """Treat ``None`` for an optional, non-nullable field as "not set".

        The API returns ``null`` for inputs that were never set, including
        fields the schema types as non-nullable (e.g. a pressure drop credit's
        ``designCredit``). Rejecting those would make saved projects fail to
        load, so the key is dropped and the field stays ``MISSING``. The same
        is done for fields the schema requires a value in but gives a default,
        which then get the default, as COMcheck Web sends for them. Required
        fields, and fields the schema allows ``None`` in, are unaffected.
        """
        if not isinstance(data, dict):
            return data
        fields = _null_as_unset_fields(cls)
        if not fields or not any(data.get(name, 0) is None for name in fields):
            return data
        return {k: v for k, v in data.items() if not (v is None and k in fields)}

    @model_serializer(mode="plain")
    def _skip_missing_fields(self):
        if _PYDANTIC_MISSING is None:
            return self.__dict__
        return {k: v for k, v in self.__dict__.items() if v is not _PYDANTIC_MISSING}

    def __deepcopy__(self, memo=None):
        # MISSING (Sentinel) is not picklable, so copy field-by-field, passing it through as-is.
        if memo is None:
            memo = {}
        cls = self.__class__
        new_obj = cls.__new__(cls)
        memo[id(self)] = new_obj
        new_dict = {}
        for k, v in self.__dict__.items():
            if _PYDANTIC_MISSING is not None and v is _PYDANTIC_MISSING:
                new_dict[k] = v
            else:
                new_dict[k] = deepcopy(v, memo)
        object.__setattr__(new_obj, "__dict__", new_dict)
        object.__setattr__(
            new_obj,
            "__pydantic_fields_set__",
            deepcopy(self.__pydantic_fields_set__, memo),
        )
        for attr in ("__pydantic_extra__", "__pydantic_private__"):
            try:
                val = object.__getattribute__(self, attr)
                object.__setattr__(new_obj, attr, deepcopy(val, memo))
            except AttributeError:
                pass
        return new_obj

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs):
        """Automatically generate `add_<field>` methods for BaseModel-typed fields on subclasses."""
        super().__pydantic_init_subclass__(**kwargs)
        try:
            from typing import get_type_hints

            hints = get_type_hints(cls)
        except Exception:
            return

        for field_name, field_type in hints.items():
            try:
                if isinstance(field_type, type) and issubclass(field_type, BaseModel):

                    def make_adder(fn, ft):
                        """Create an adder method that sets a single BaseModel-typed field."""

                        def adder(self, instance, fn=fn, ft=ft):
                            """Set the field `fn` to `instance` on this model."""
                            setattr(self, fn, instance)
                            logger.debug("Added %s: %s", fn, instance)

                        adder.__name__ = f"add_{fn}"
                        return adder

                    setattr(
                        cls, f"add_{field_name}", make_adder(field_name, field_type)
                    )
            except TypeError:
                continue

    def append_subcomponent(
        self,
        subcomponent: S | dict,
        subcomponent_name: Optional[str] = None,
    ) -> Self:
        """
        Append a subcomponent to the corresponding subcomponent list.

        Args:
            subcomponent: The subcomponent instance to add.
            subcomponent_name: Name of the subcomponent attribute (e.g., ``"door"``).

        Returns:
            Item with the new subcomponent added.
        """

        subcomponent_type, subcomponent_name = self._get_normalized_subcomponent_info(
            subcomponent=subcomponent, subcomponent_name=subcomponent_name
        )

        current_subcomponents = self._get_subcomponent_list(subcomponent_name)
        subcomponent_manager: DataManager = get_manager_class(subcomponent_type)(
            initial_data=current_subcomponents, model_type=subcomponent_type
        )

        updated_list = subcomponent_manager.add_new(subcomponent)

        setattr(self, subcomponent_name, updated_list)

        return self

    def update_subcomponent_list(
        self,
        *,
        subcomponent_updates: Optional[S | dict] = None,
        subcomponent_id: Optional[str] = None,
        subcomponent_name: Optional[str] = None,
    ) -> Self:
        """
        Update one item in the corresponding subcomponent list.

        Args:
            subcomponent_updates: Partial updates (dict) or full model object to apply to the item.
            subcomponent_id: The unique identifier of the subcomponent to update
            subcomponent_name: Name of the subcomponent attribute (e.g., "door")

        Returns:
            Item with the subcomponent updated.

        Raises:
            ValueError: If no subcomponent has ``subcomponent_id``, if the
                updates rename it to an identifier already in use, or if the
                updates contain unknown fields or invalid values.
        """

        subcomponent_type, subcomponent_name = self._get_normalized_subcomponent_info(
            subcomponent=subcomponent_updates, subcomponent_name=subcomponent_name
        )

        current_subcomponents = self._get_subcomponent_list(subcomponent_name)
        subcomponent_manager: DataManager = get_manager_class(subcomponent_type)(
            initial_data=current_subcomponents, model_type=subcomponent_type
        )

        subcomponent_manager.modify_one(
            id_value=subcomponent_id, updates=subcomponent_updates
        )

        setattr(self, subcomponent_name, subcomponent_manager.get_all())

        return self

    def remove_from_subcomponent_list(
        self,
        *,
        subcomponent: Optional[S | dict] = None,
        subcomponent_id: Optional[str] = None,
        subcomponent_name: Optional[str] = None,
    ) -> Self:
        """
        Remove a subcomponent from a list-valued attribute by instance or ID.

        Args:
            subcomponent: The subcomponent instance to remove
            subcomponent_id: The unique identifier of the subcomponent to remove
            subcomponent_name: Name of the subcomponent attribute (e.g., "door")

        Returns:
            Item with the subcomponent removed.

        Raises:
            ValueError: If neither ``subcomponent`` nor ``subcomponent_id``
                and ``subcomponent_name`` are given, or if no subcomponent
                matches.
        """
        if subcomponent is None and (subcomponent_name and subcomponent_id) is None:
            raise ValueError(
                "Must provide either subcomponent instance or subcomponent_id and subcomponent_name"
            )

        subcomponent_type, subcomponent_name = self._get_normalized_subcomponent_info(
            subcomponent=subcomponent,
            subcomponent_name=subcomponent_name,
        )

        current_subcomponents = self._get_subcomponent_list(subcomponent_name)
        subcomponent_manager: DataManager = get_manager_class(subcomponent_type)(
            initial_data=current_subcomponents, model_type=subcomponent_type
        )

        subcomponent_identifier = subcomponent_manager._identifier

        target_id = (
            getattr(subcomponent, subcomponent_identifier)
            if subcomponent is not None
            else subcomponent_id
        )

        was_deleted = subcomponent_manager.delete_one(target_id)

        if not was_deleted:
            raise ValueError(
                f"Subcomponent with id {target_id} not found in '{subcomponent_name}'"
            )

        setattr(self, subcomponent_name, subcomponent_manager.get_all())

        return self

    def _get_normalized_subcomponent_info(
        self, subcomponent: S, subcomponent_name: str | None
    ):
        """Resolve the concrete type and attribute name for a subcomponent.

        When *subcomponent_name* is provided the type is first looked up from
        the field's annotation (unwrapping ``list[X]``, ``list[X] | None``, etc.),
        falling back to capitalising the name and looking it up in ``core_types``.
        Otherwise the type and name are derived from the *subcomponent* instance itself.

        Args:
            subcomponent: A model instance or dict representing the subcomponent.
            subcomponent_name: Optional explicit attribute name (e.g. ``"door"``).

        Returns:
            A ``(subcomponent_type, resolved_subcomponent_name)`` tuple.

        Raises:
            ValueError: If the name cannot be resolved to a known type, or if
                *subcomponent* is a dict and no *subcomponent_name* is given.
            TypeError: If *subcomponent* is neither a dict nor a
                :class:`CustomBaseModel`.
        """
        if subcomponent_name:
            from comcheck_api.types import core_types
            import types
            import typing

            # Try to extract the type from the field annotation
            cls = None
            if subcomponent_name in self.__class__.model_fields:
                field_info = self.__class__.model_fields[subcomponent_name]
                annotation = field_info.annotation

                # Unwrap list[X] | None | MISSING etc.
                origin = typing.get_origin(annotation)
                if origin is typing.Union or origin is types.UnionType:
                    # For Union types, find the list type
                    args = typing.get_args(annotation)
                    for arg in args:
                        if typing.get_origin(arg) is list:
                            annotation = arg
                            origin = list
                            break

                if origin is list:
                    # Extract the element type from list[X]
                    args = typing.get_args(annotation)
                    if args:
                        cls = args[0]

            # Fall back to capitalising the name
            if cls is None:
                class_name = subcomponent_name[0].upper() + subcomponent_name[1:]
                cls = getattr(core_types, class_name, None)
                if cls is None:
                    raise ValueError(
                        f"Unknown subcomponent type for name '{class_name}'"
                    )

            return cls, subcomponent_name
        else:
            if isinstance(subcomponent, dict):
                raise ValueError(
                    "subcomponent_name is required when subcomponent is a dict"
                )
            elif isinstance(subcomponent, CustomBaseModel):
                subcomponent_name = subcomponent.json_key()
                return type(subcomponent), subcomponent_name
            else:
                raise TypeError(
                    f"subcomponent must be a dict or CustomBaseModel instance, "
                    f"got {type(subcomponent).__name__}"
                )

    def _get_subcomponent_list(self, subcomponent_name: str):
        """Return the current list for a named subcomponent attribute.

        Args:
            subcomponent_name: Name of the list-valued field on this model.

        Returns:
            The current list value for the given attribute. ``None`` and ``MISSING`` are normalized to ``[]``.

        Raises:
            AttributeError: If the field does not exist on this model.
            TypeError: If the field value is not a list, None, or MISSING.
        """
        if subcomponent_name not in self.__class__.model_fields:
            raise AttributeError(
                f"{self.__class__.__name__} has no subcomponent list '{subcomponent_name}'"
            )

        current_subcomponents = getattr(self, subcomponent_name, [])

        # Normalize None and MISSING to []
        if current_subcomponents is None:
            return []
        if _PYDANTIC_MISSING is not None and current_subcomponents is _PYDANTIC_MISSING:
            return []

        if not isinstance(current_subcomponents, list):
            raise TypeError(
                f"{self.__class__.__name__}.{subcomponent_name} "
                f"must be a list, None, or MISSING, got {type(current_subcomponents).__name__}"
            )

        return current_subcomponents

    def get_by_path(self, path: str, default: Any = None) -> Any | None:
        """Traverse nested attributes/list indices using a dot-bracket path expression.

        Args:
            path: Dot-separated path string with optional bracket indexing,
                e.g. ``"envelope.roof[0].assemblyType"``.
            default: Value to return if any segment of the path is missing.

        Returns:
            The value at the given path, or ``default`` if not found.
        """
        current: Any = self

        # Split on dots that are not inside brackets
        parts = re.split(r"\.(?![^\[]*\])", path)

        try:
            for part in parts:
                # Handle object
                attr_match = re.match(r"^([A-Za-z_]\w*)", part)
                if attr_match:
                    attr = attr_match.group(1)
                    if not hasattr(current, attr):
                        return default
                    current = getattr(current, attr)
                    remainder = part[len(attr) :]
                else:
                    remainder = part

                # Handle brackets for possible list
                for m in re.finditer(r"\[(.*?)\]", remainder):
                    idx_str = m.group(1).strip()
                    idx = int(idx_str)
                    current = current[idx]
        except Exception:
            return default

        return current

    def require_attribute(self, path: str) -> None:
        """Assert that a nested attribute exists and is truthy.

        Args:
            path: Dot-bracket path to the attribute (see ``get_by_path``).

        Raises:
            ValueError: If the attribute is falsy or not found.
        """
        if not self.get_by_path(path):
            raise ValueError(f"'{path}' is required in project")

    @classmethod
    def json_key(cls) -> str:
        """Return the camelCase JSON key derived from the class name.

        Returns:
            Class name with the first character lowercased (e.g. ``AgWall`` → ``agWall``).
        """
        return cls.__name__[0].lower() + cls.__name__[1:]
