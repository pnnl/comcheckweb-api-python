import re
import sys
from pathlib import Path
from typing import List
from dotenv import load_dotenv

import pytest

from comcheck_api.types.custom_base_model import CustomBaseModel
from comcheck_api.utilities.id_registry import reset_registry

load_dotenv()

# Add comcheck_api directory to Python path
comcheck_api_path = Path(__file__).parent.parent / "comcheck_api"
sys.path.insert(0, str(comcheck_api_path))


@pytest.fixture(autouse=True)
def reset_id_registry_before_test(request):
    if "no_reset" in request.keywords:
        # Skip resetting for tests marked with @pytest.mark.no_reset
        yield
    else:
        reset_registry()
        yield


def pytest_addoption(parser):
    parser.addoption(
        "--integration",
        action="store_true",
        default=False,
        help="Run integration tests (enable apply_and_reload)",
    )


# Ids of live projects the tests read. Integration runs publish their output
# in GitHub Actions logs, which are public, so failures must not show them.
_LIVE_IDS: set[str] = set()

# Ids in model reprs (``id=206015``), dicts and JSON (``'_id': 206015``) and
# request paths (``/project/206015``).
_ID_PATTERNS = [
    (re.compile(r"\b(\w*[iI]d=)\d+"), r"\1<id>"),
    (re.compile(r"""(['"]\w*[iI]d['"]\s*:\s*['"]?)\d+"""), r"\1<id>"),
    (re.compile(r"(/projects?/)\d+"), r"\1<id>"),
]


def record_live_id(value) -> None:
    """Hide ``value``, a live project's id, from integration test output."""
    if value is not None and str(value).strip():
        _LIVE_IDS.add(str(value).strip())


def hide_ids(text: str) -> str:
    """Replace project and component ids in ``text`` with ``<id>``."""
    for pattern, replacement in _ID_PATTERNS:
        text = pattern.sub(replacement, text)
    for value in _LIVE_IDS:
        text = re.sub(rf"(?<![\w-]){re.escape(value)}(?![\w-])", "<id>", text)
    return text


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """In ``--integration`` runs, hide ids in failure reports and captured output."""
    outcome = yield
    report = outcome.get_result()
    if not item.config.getoption("--integration") or not report.failed:
        return
    report.longrepr = hide_ids(str(report.longrepr))
    report.sections = [(name, hide_ids(text)) for name, text in report.sections]


class SampleChildModel(CustomBaseModel):
    _identifier: str = "id"
    id: str
    name: str
    value: int


class SampleParentModel(CustomBaseModel):
    _identifier: str = "id"
    id: str
    name: str
    value: int
    sampleChildModel: List[SampleChildModel]


def create_id(*, component_name: str = "Test", id_suffix: str = "1") -> str:
    return f"{component_name}:{component_name} {id_suffix}"


def create_sample_child(id_suffix: str = "1") -> SampleChildModel:
    return SampleChildModel(
        id=create_id(component_name="Child", id_suffix=id_suffix),
        name="Sample Child",
        value=42,
    )


def create_sample_parent(
    id_suffix: str = "1", child_list: list[SampleChildModel] = []
) -> SampleParentModel:
    return SampleParentModel(
        id=create_id(component_name="Parent", id_suffix=id_suffix),
        name="Sample Parent",
        value=42,
        sampleChildModel=child_list,
    )


@pytest.fixture
def child(id_suffix: str = "1") -> SampleChildModel:
    return create_sample_child(id_suffix=id_suffix)


@pytest.fixture
def parent(id_suffix: str = "1") -> SampleParentModel:
    return create_sample_parent(id_suffix=id_suffix)
