"""The ID registry is scoped to one project inside project operations (#6)."""

import threading

import pytest

from comcheck_api.defaults import (
    get_default_ag_wall_template,
    get_default_building_area_template,
    get_default_project_template,
    get_default_window_template,
)
from comcheck_api.project_operations import (
    project_building_area_operations as ba_ops,
    project_envelope_operations as env_ops,
)
from comcheck_api.utilities import id_registry
from comcheck_api.utilities.id_registry import (
    IdRegistry,
    current_registry,
    generate_id_with_prefix,
    id_registry_scope,
    registry_for_project,
)
from comcheck_api.utilities.identifier_guard import guard_project_ids


def _project_with_area():
    project = get_default_project_template()
    area = get_default_building_area_template()
    return ba_ops.add_building_area_to_project(project, area), area.key


def _add_walls(project, area_key, count):
    for _ in range(count):
        wall = get_default_ag_wall_template()
        wall.assemblyType = None  # let the library number it
        project = env_ops.add_ag_wall_to_project(project, area_key, wall)
    return project


def _add_window(project, area_key, wall_index):
    window = get_default_window_template()
    window.assemblyType = None
    wall = project.envelope.agWall[wall_index]
    return env_ops.add_window_to_project(project, area_key, window, wall)


def test_numbering_does_not_depend_on_other_projects():
    project_a, key_a = _project_with_area()
    project_a = _add_walls(project_a, key_a, 5)

    project_b, key_b = _project_with_area()
    project_b = _add_walls(project_b, key_b, 1)

    assert project_a.envelope.agWall[-1].assemblyType == "Ext Wall:Ext Wall 5"
    assert project_b.envelope.agWall[0].assemblyType == "Ext Wall:Ext Wall 1"


def test_project_operations_leave_default_registry_untouched():
    project, key = _project_with_area()
    _add_walls(project, key, 2)

    assert "Ext Wall:Ext Wall 1" not in current_registry()
    assert generate_id_with_prefix("Ext Wall:Ext Wall") == "Ext Wall:Ext Wall 1"


def test_ids_are_unique_across_nested_lists():
    """A window on the second wall must not reuse the first wall's window ID."""
    project, key = _project_with_area()
    project = _add_walls(project, key, 2)
    project = _add_window(project, key, 0)
    project = _add_window(project, key, 1)

    first = project.envelope.agWall[0].window[0].assemblyType
    second = project.envelope.agWall[1].window[0].assemblyType
    assert (first, second) == ("Window:Window 1", "Window:Window 2")


def test_numbering_continues_after_loaded_ids():
    project, key = _project_with_area()
    project = _add_walls(project, key, 1)
    project.envelope.agWall[0].assemblyType = "Ext Wall:Ext Wall 7"

    project = _add_walls(project, key, 1)

    assert project.envelope.agWall[-1].assemblyType == "Ext Wall:Ext Wall 8"


def test_registry_for_project_reserves_nested_ids():
    project, key = _project_with_area()
    project = _add_walls(project, key, 1)
    project = _add_window(project, key, 0)

    registry = registry_for_project(project)

    assert "Ext Wall:Ext Wall 1" in registry
    assert "Window:Window 1" in registry
    assert registry.generate("Window:Window") == "Window:Window 2"


def test_scope_is_restored_after_an_error():
    @guard_project_ids
    def failing(project):
        generate_id_with_prefix("X")
        raise RuntimeError("boom")

    project, _ = _project_with_area()
    with pytest.raises(RuntimeError):
        failing(project)

    assert current_registry() is id_registry._default_registry
    assert "X 1" not in current_registry()


def test_nested_operations_share_the_outer_scope():
    seen = []

    @guard_project_ids
    def inner(project):
        seen.append(current_registry())
        return project

    @guard_project_ids
    def outer(project):
        seen.append(current_registry())
        return inner(project)

    project, _ = _project_with_area()
    outer(project)

    assert seen[0] is seen[1]
    assert seen[0] is not id_registry._default_registry


def test_explicit_scope():
    registry = IdRegistry()
    with id_registry_scope(registry):
        assert generate_id_with_prefix("Door:Door") == "Door:Door 1"
    assert "Door:Door 1" in registry
    assert "Door:Door 1" not in current_registry()


def test_scopes_are_per_thread():
    results = {}
    barrier = threading.Barrier(2)

    def work(name):
        with id_registry_scope():
            barrier.wait()
            results[name] = [generate_id_with_prefix("Roof:Roof") for _ in range(3)]

    threads = [threading.Thread(target=work, args=(n,)) for n in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    expected = ["Roof:Roof 1", "Roof:Roof 2", "Roof:Roof 3"]
    assert results == {"a": expected, "b": expected}
