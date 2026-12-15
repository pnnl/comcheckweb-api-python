"""Generic data manager with JSON schema validation."""

import copy
import json
from pathlib import Path
from typing import (
    Any,
    Generic,
    List,
    Type,
    TYPE_CHECKING,
    TypeVar,
    cast,
)
from collections import namedtuple

from pydantic import BaseModel
from pydantic.experimental.missing_sentinel import MISSING
from comcheck_api.utilities.id_registry import (
    register_existing_id,
    generate_id_with_prefix,
)

if TYPE_CHECKING:
    # Imported for typing only — importing at runtime would create a cycle
    # (custom_base_model imports DataManager).
    from comcheck_api.types.custom_base_model import CustomBaseModel

# All managed models are CustomBaseModel subclasses, so the item type carries
# the Pydantic API (model_validate/model_dump/model_fields) plus json_key().
T = TypeVar("T", bound="CustomBaseModel")
S = TypeVar("S", bound="CustomBaseModel")


class DataManager(Generic[T]):
    """Generic data manager for storing and validating typed data items.

    This class provides CRUD operations on a collection of items with:

    - Validation against the item's Pydantic model
    - Unique identifier enforcement
    - Type-safe operations

    Args:
        initial_data: Initial list of items to populate the manager.
        model_type: Pydantic model class for the managed items.
        schema_path: Path to a JSON schema file. It is loaded if it exists,
            but items are validated against ``model_type``, not the schema.
    """

    model_type: Type["CustomBaseModel"] | None = None

    def __init__(
        self,
        initial_data: list[T] | None = [],
        model_type: Type["CustomBaseModel"] | None = None,
        schema_path: str | Path = "../schemas/comCheck.schema.json",
    ):
        """Initialize the data manager.

        Args:
            initial_data: Items to pre-populate the manager with.
            model_type: Pydantic model class for the managed items.
                Falls back to the class-level ``model_type`` attribute.
            schema_path: Path to a JSON schema file for validation.
        """
        self._data: list[T] = []
        self._schema: dict[str, Any] | None = None

        self._initialize_metadata(model_type)
        self._initialize_schema(schema_path)
        self._initialize_data(initial_data or [])

    def _initialize_metadata(
        self, model_type: Type["CustomBaseModel"] | None = None
    ) -> None:
        """Resolve and store the model type and its ID field information.

        Args:
            model_type: Explicit model class; falls back to the class-level ``model_type``.

        Raises:
            ValueError: If no model type is available or no ID info is found for it.
        """
        self.model_type = model_type or self.__class__.model_type
        if self.model_type is None:
            raise ValueError(
                f"{self.__class__.__name__} requires a model_type "
                "either as a class variable or via initialization."
            )

        id_info = get_model_info(self.model_type)
        if id_info:
            self._identifier = id_info.identifier
            self._id_prefix = id_info.id_prefix
        else:
            raise ValueError(
                f"No ID info found for model class {self.model_type.__name__}"
            )

    def _initialize_schema(self, schema_path: str | Path) -> None:
        """Load the JSON schema from disk if the file exists.

        Args:
            schema_path: Path to the JSON schema file.
        """
        if schema_path:
            schema_path = Path(schema_path)
            if schema_path.exists():
                with open(schema_path, "r", encoding="utf-8") as f:
                    self._schema = json.load(f)

    def _initialize_data(self, initial_data: list[T] = []) -> None:
        """Populate the manager with an initial list of items.

        Args:
            initial_data: Items to add via ``add_new`` on startup.
        """
        for item in initial_data:
            self._add(item, strict=False)

    def _validate_item(self, item: T | dict[str, Any]) -> T:
        """Validate an item against the JSON schema reference.

        Args:
            item: The item to validate.

        Returns:
            A model instance.

        Raises:
            ValidationError: If validation fails.
        """
        assert self.model_type is not None  # guaranteed by _initialize_metadata
        model_instance: "CustomBaseModel"
        if isinstance(item, self.model_type):
            model_instance = item
        else:
            model_instance = self.model_type.model_validate(item)

        return cast(T, model_instance)

    def _get_identifier_value(self, item: T) -> Any:
        """Extract the identifier value from an item.

        Args:
            item: The item to extract the identifier from.

        Returns:
            The identifier value.
        """
        return getattr(item, self._identifier, None)

    def add_new(self, item: T | dict[str, Any]) -> list[T]:
        """Add a new item to the data array.

        If the item has no identifier and the model has an ID prefix, a unique
        identifier is generated. An identifier supplied by the caller is kept
        as-is.

        Args:
            item: The item to add.

        Returns:
            The updated data array.

        Raises:
            ValueError: If an item with the same identifier already exists,
                or if an envelope ``assemblyType`` starts with another
                category.
            ValidationError: If model validation fails.
        """
        return self._add(item, strict=True)

    def _add(self, item: T | dict[str, Any], *, strict: bool) -> list[T]:
        """Validate, assign an identifier to, and append an item.

        Args:
            item: The item to add.
            strict: When ``True``, a duplicate caller-supplied identifier
                raises ``ValueError``. When ``False`` (used while loading
                existing data), the legacy behavior applies: duplicates get a
                freshly generated identifier when the model has an ID prefix
                and are kept as-is otherwise.

        Returns:
            The updated data array.
        """
        model_instance = self._validate_item(item)

        if item:
            self.generate_identifier(model_instance, strict=strict)

            self._data.append(copy.deepcopy(model_instance))

        return self.get_all()

    def _with_category(self, value: Any) -> Any:
        """Return an envelope ``assemblyType`` with its category prefix.

        An ``assemblyType`` is ``"<category>:<name>"``, e.g.
        ``"Ext Wall:North Wall"``; COMcheck Web reads the category from the
        part before the first colon. A value without a colon is treated as
        the name and gets the category of the managed model. Other
        identifiers, and empty or non-string values, are returned unchanged.

        Args:
            value: The identifier value supplied by the caller.

        Returns:
            The identifier with the category prefix.

        Raises:
            ValueError: If the value starts with a different category.
        """
        if (
            self._identifier != "assemblyType"
            or not self._id_prefix
            or ":" not in self._id_prefix
        ):
            return value
        if not isinstance(value, str) or not value.strip():
            return value
        category = self._id_prefix.split(":", 1)[0]
        if ":" not in value:
            return f"{category}:{value.strip()}"
        given = value.split(":", 1)[0].strip()
        if given != category:
            raise ValueError(
                f"{getattr(self.model_type, '__name__', 'Item')} {self._identifier} '{value}' starts "
                f"with '{given}:', but it must start with '{category}:'. Give just "
                f"the name (e.g. 'North') and the '{category}:' prefix is added."
            )
        return value

    def _existing_identifiers(self) -> set[Any]:
        """Return the identifiers of every item currently managed."""
        return {self._get_identifier_value(existing) for existing in self._data}

    def generate_identifier(self, item: T, strict: bool = True) -> None:
        """Ensure the item has a valid and unique identifier.

        If the identifier is missing or not a string and the model has an ID
        prefix, a new unique one is generated via the ID registry.

        Args:
            item: The item whose identifier should be validated or assigned.
            strict: When ``True``, a caller-supplied identifier that matches an
                existing item raises ``ValueError``. When ``False``, it is
                replaced with a generated one (or kept, if there is no prefix).

        Raises:
            Exception: If the item is already present in the managed list.
            ValueError: If ``strict`` and the identifier is already in use.
        """
        if any(existing is item for existing in self._data):
            raise Exception("Item already exists in managed list")

        current = getattr(item, self._identifier, None)
        if strict:
            normalized = self._with_category(current)
            if normalized != current:
                item.__dict__[self._identifier] = normalized
                current = normalized
        # An unset (MISSING) identifier is no identifier: e.g. a new thermal
        # bridge has no id until the backend assigns one, so several new ones
        # on the same wall must not count as duplicates of each other.
        has_identifier = (
            current is not None and current is not MISSING and current != ""
        )
        is_duplicate = has_identifier and current in self._existing_identifiers()

        if strict and is_duplicate:
            raise ValueError(
                f"{type(item).__name__} with {self._identifier} '{current}' already exists"
            )

        if self._id_prefix is None:
            return

        if has_identifier and isinstance(current, str) and not is_duplicate:
            register_existing_id(current)
            return

        new_id = generate_id_with_prefix(self._id_prefix)

        item.__dict__[self._identifier] = new_id

    def add_subcomponent(
        self,
        parent: T,
        subcomponent: S,
    ) -> T:
        """
        Add a new subcomponent to a parent item.

        Args:
            parent: The parent item (e.g., BgWall)
            subcomponent: The subcomponent to add (e.g., Door)

        Returns:
            Updated parent with the new subcomponent added.
        """
        subcomponent_type = type(subcomponent)

        subcomponent_name = subcomponent.json_key()

        current_subcomponents: List[S] = getattr(parent, subcomponent_name, [])

        subcomponent_manager: DataManager[S] = get_manager_class(subcomponent_type)(
            initial_data=current_subcomponents, model_type=subcomponent_type
        )

        parent.__dict__[subcomponent_name] = subcomponent_manager.add_new(subcomponent)
        updated = self.modify_one(self._get_identifier_value(parent), parent)
        return updated

    def get_all(self) -> list[T]:
        """Get all items.

        Returns:
            A deep copy of the data array.
        """
        return copy.deepcopy(self._data)

    def get_by_identifier(self, id_value: Any) -> T | None:
        """Find an item by its identifier.

        Args:
            id_value: The value of the identifier to search for.

        Returns:
            The found item, or None if not found.
        """
        for item in self._data:
            if self._get_identifier_value(item) == id_value:
                return copy.deepcopy(item)
        return None

    def delete_one(self, id_value: Any) -> bool:
        """Delete an item by its identifier.

        Args:
            id_value: The value of the identifier to delete.

        Returns:
            True if an item was deleted, False otherwise.
        """
        initial_length = len(self._data)
        self._data = [
            item for item in self._data if self._get_identifier_value(item) != id_value
        ]
        return len(self._data) != initial_length

    def modify_one(self, id_value: Any, updates: T | dict[str, Any]) -> T:
        """Modify an existing item by its identifier.

        If the identifier changes, ensures no duplicates exist in the data array.

        Args:
            id_value: The current identifier value.
            updates: Partial updates (dict) or full model object to apply to the item.

        Returns:
            The updated item.

        Raises:
            ValueError: If the item is not found, if the updated identifier
                already exists, or if ``updates`` has unknown fields or
                values that fail validation.
        """
        item_index = None
        for i, item in enumerate(self._data):
            if self._get_identifier_value(item) == id_value:
                item_index = i
                break

        if item_index is None:
            raise ValueError(f"Item with {self._identifier} '{id_value}' not found")

        # Convert updates to dict if it's a model object
        updates_dict: dict[str, Any] = (
            updates.model_dump(mode="json", exclude_unset=True)
            if isinstance(updates, BaseModel)
            else updates
        )

        # A new assemblyType given as just a name gets its category prefix
        if self._identifier in updates_dict:
            normalized = self._with_category(updates_dict[self._identifier])
            if normalized != updates_dict[self._identifier]:
                updates_dict = {**updates_dict, self._identifier: normalized}

        # If identifier is changing, validate its uniqueness
        new_identifier = updates_dict.get(self._identifier)
        if new_identifier and new_identifier != id_value:
            if any(
                self._get_identifier_value(existing) == new_identifier
                for existing in self._data
            ):
                raise ValueError(
                    f"Item with {self._identifier} '{new_identifier}' already exists"
                )

        original = self._data[item_index]

        # Validate that all keys in updates_dict are valid fields
        model_fields = type(original).model_fields
        invalid_fields = set(updates_dict.keys()) - set(model_fields.keys())
        if invalid_fields:
            raise ValueError(f"Invalid fields in updates: {invalid_fields}")

        # Validate partial updates by attempting to construct with merged data
        # This will raise Pydantic ValidationError if types don't align
        # Get only the model fields to avoid serializing dynamically added methods
        original_dict = original.model_dump(mode="python", by_alias=False)
        merged = {**original_dict, **updates_dict}
        try:
            updated_item = type(original).model_validate(merged)
        except Exception as e:
            raise ValueError(
                f"Validation failed for updates to {self._identifier} '{id_value}': {str(e)}"
            ) from e

        self._data[item_index] = copy.deepcopy(updated_item)  # Protect internal state
        return copy.deepcopy(
            updated_item
        )  # Protect returned object from external mutation


IdInfo = namedtuple("IdInfo", ["identifier", "id_prefix"])


def get_model_info(model_class: Type[BaseModel]) -> IdInfo | None:
    """Return the identifier field name and ID prefix for a known model class.

    Args:
        model_class: The Pydantic model class to look up.

    Returns:
        An ``IdInfo`` namedtuple with ``identifier`` and ``id_prefix`` fields,
        or ``None`` if the class is not registered.
    """
    from comcheck_api.types.core_types import (
        ActivityUse,
        Door,
        ExteriorUse,
        Roof,
        Window,
        BgWall,
        AgWall,
        Floor,
        Skylight,
        ThermalBridge,
        WholeBldgUse,
        RenewableSystem,
        OffsiteRenewableProcurement,
        HVACSystem,
        FanSystem,
        HVACPlant,
        ServiceWaterHeatingSystem,
        Fan,
    )

    MODEL_TO_ID_INFO = {
        ActivityUse: IdInfo(identifier="areaDescription", id_prefix="Space"),
        ExteriorUse: IdInfo(identifier="areaDescription", id_prefix="Ext Area"),
        Door: IdInfo(identifier="assemblyType", id_prefix="Door:Door"),
        Roof: IdInfo(identifier="assemblyType", id_prefix="Roof:Roof"),
        Window: IdInfo(identifier="assemblyType", id_prefix="Window:Window"),
        BgWall: IdInfo(identifier="assemblyType", id_prefix="Basement:Basement"),
        AgWall: IdInfo(identifier="assemblyType", id_prefix="Ext Wall:Ext Wall"),
        Floor: IdInfo(identifier="assemblyType", id_prefix="Floor:Floor"),
        Skylight: IdInfo(identifier="assemblyType", id_prefix="Skylight:Skylight"),
        ThermalBridge: IdInfo(identifier="id", id_prefix=None),
        WholeBldgUse: IdInfo(identifier="key", id_prefix=None),
        RenewableSystem: IdInfo(identifier="description", id_prefix="Renewable System"),
        OffsiteRenewableProcurement: IdInfo(
            identifier="description", id_prefix="Offsite Procurement"
        ),
        HVACSystem: IdInfo(identifier="description", id_prefix="HVAC System"),
        FanSystem: IdInfo(identifier="description", id_prefix="Fan System"),
        HVACPlant: IdInfo(identifier="description", id_prefix="Plant"),
        ServiceWaterHeatingSystem: IdInfo(
            identifier="description", id_prefix="Water Heater"
        ),
        Fan: IdInfo(identifier="description", id_prefix="Fan"),
    }
    return MODEL_TO_ID_INFO.get(model_class)


def get_manager_class(model_class: Type[BaseModel]) -> Type[DataManager]:
    """Return the list manager class to use for items of ``model_class``.

    Models with extra list rules (such as unique building area descriptions)
    have a dedicated :class:`DataManager` subclass; everything else uses the
    generic :class:`DataManager`.

    Args:
        model_class: The Pydantic model class of the list items.

    Returns:
        The manager class to instantiate for a list of ``model_class`` items.
    """
    # Imported lazily: the component managers import core_types, which
    # imports this module via custom_base_model.
    from comcheck_api.managers.components.building_area import (
        BuildingAreaListManager,
    )
    from comcheck_api.types.core_types import WholeBldgUse

    managers: dict[Type[BaseModel], Type[DataManager]] = {
        WholeBldgUse: BuildingAreaListManager,
    }
    return managers.get(model_class, DataManager)
