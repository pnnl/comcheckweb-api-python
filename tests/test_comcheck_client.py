"""Live tests for COMcheckClient.

These hit the real COMcheck Web API and need a valid ``COM_API_KEY``. They
skip (rather than fail) when no key is set or the key is rejected, so the
offline suite stays green; provide a valid key to exercise them. Set
``REQUIRE_LIVE_API=1`` (as the scheduled integration workflow does) to make
those cases fail instead of skip.

None of these tests write to the account: projects are built locally from
the default templates, and ``update_project`` / ``start_run_simulation`` with
a project id are left to the ``--integration`` project operation tests.
"""

import json
import os
import shutil
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

import pytest
from dotenv import load_dotenv

from tests.conftest import record_live_id

from comcheck_api import (
    project_building_area_operations as ba_ops,
    project_credit_operations as cr_ops,
    project_envelope_operations as env_ops,
    project_interior_lighting_operations as il_ops,
)
from comcheck_api.client import COMcheckClient
from comcheck_api.defaults import (
    get_default_building_area_template,
    get_default_hvac_plant_template,
    get_default_hvac_system_template,
    get_default_interior_space_template,
    get_default_project_template,
    get_default_water_heater_template,
)
from comcheck_api.exceptions import COMCheckHTTPError
from comcheck_api.types import SimulationStatus
from comcheck_api.types.api_types import (
    EconomizerValidation,
    EnergyCreditResult,
    FanSystemComplianceResult,
    HVACSystemEfficiency,
    PlantEfficiency,
    WaterHeaterEfficiency,
)
from comcheck_api.types.core_types import (
    HVAC,
    ActivityTypeOptions,
    CondenserTypeOptions,
    CoolingEquipmentTypeOptions,
    EfficiencyPackage,
    EnergyCodeOptions,
    Fan,
    FanSystem,
    FanSystemPressureDropCredits,
    FuelTypeOptions,
    HeatingEquipmentTypeOptions,
    HVACSystem,
    IECC2024EnergyCreditTypeOptions as Credit,
    RenewableExceptionOptions,
    SWHFuelTypeOptions,
    SWHSystemTypeOptions,
)
from tests.envelope_assemblies import (
    example_ag_wall,
    example_bg_wall,
    example_floor,
    example_roof,
)

# Load environment variables
load_dotenv()

MECHANICAL_CODE = str(EnergyCodeOptions.CEZ_IECC2024)
SIMULATION_TIMEOUT_SECONDS = 300
SIMULATION_POLL_SECONDS = 5

# Request bodies are saved here, one folder per test (cleared at the start of
# each test), so a payload can be inspected or replayed against the API.
PAYLOAD_DIR = Path(__file__).parent / "test_data" / "payloads"
# Longest response printed per call; full project bodies are large.
PRINT_LIMIT = 4000


def _skip_or_fail(reason: str) -> None:
    """Skip the live test, or fail it when ``REQUIRE_LIVE_API`` is set."""
    if os.getenv("REQUIRE_LIVE_API") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


def _live(call, *args, **kwargs):
    """Run a live API call, skipping (or failing) the test if the key is rejected."""
    try:
        return call(*args, **kwargs)
    except COMCheckHTTPError as exc:
        if exc.status_code in (401, 403):
            _skip_or_fail(
                f"COM_API_KEY rejected ({exc.status_code}); skipping live test."
            )
        raise


@pytest.fixture(scope="module")
def client():
    """Fixture to create and configure COMcheckClient."""
    api_key = os.getenv("COM_API_KEY")
    if not api_key:
        _skip_or_fail("COM_API_KEY is not set; skipping live client tests.")

    client = COMcheckClient()
    client.set_api_key(api_key)
    _recorder.attach(client)
    yield client
    client.close()


class _ApiRecorder:
    """Print every API response and save every request body as JSON.

    Hooks sit on the client's underlying ``httpx.Client``, so calls the client
    makes internally (e.g. the u-value refresh in ``start_run_simulation``)
    are recorded too. Run pytest with ``-s`` to see the output live.
    """

    def __init__(self) -> None:
        self.test_name = "unknown"
        self.call_number = 0
        self.base_path = ""

    def attach(self, client: COMcheckClient) -> None:
        http = client._service._get_client()
        self.base_path = urlparse(str(http.base_url)).path.rstrip("/")
        http.event_hooks = {
            "request": [self.on_request],
            "response": [self.on_response],
        }

    def start(self, test_name: str) -> None:
        self.test_name = test_name
        self.call_number = 0
        shutil.rmtree(PAYLOAD_DIR / test_name, ignore_errors=True)

    def _endpoint(self, request: httpx.Request) -> str:
        path = request.url.path
        if path.startswith(self.base_path):
            path = path[len(self.base_path) :]
        return path or "/"

    def on_request(self, request: httpx.Request) -> None:
        self.call_number += 1
        if not request.content:
            return
        try:
            body = json.loads(request.content)
        except ValueError:
            return
        slug = self._endpoint(request).strip("/").replace("/", "_")
        out = (
            PAYLOAD_DIR
            / self.test_name
            / f"{self.call_number:02d}_{request.method}_{slug}.json"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(body, indent=2) + "\n")

    def on_response(self, response: httpx.Response) -> None:
        response.read()
        request = response.request
        query = f"?{request.url.query.decode()}" if request.url.query else ""
        try:
            text = json.dumps(response.json(), indent=2)
        except ValueError:
            text = response.text
        if len(text) > PRINT_LIMIT:
            text = (
                f"{text[:PRINT_LIMIT]}\n... ({len(text) - PRINT_LIMIT} more characters)"
            )
        print(
            f"\n[{self.test_name} #{self.call_number}] {request.method} "
            f"{self._endpoint(request)}{query} -> {response.status_code}\n{text}"
        )


_recorder = _ApiRecorder()


@pytest.fixture(autouse=True)
def _record_api_calls(request):
    """Point the recorder at the running test."""
    _recorder.start(request.node.name)
    yield


# ---------------------------------------------------------------------------
# Project helpers
# ---------------------------------------------------------------------------


def _project_with_interior_spaces():
    """Default project with one building area holding two interior spaces."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_90_1_2022

    area = get_default_building_area_template()
    area.areaDescription = "Office Area"
    project = ba_ops.add_building_area_to_project(project, area)

    first = get_default_interior_space_template()
    first.areaDescription = "Open Office"
    first.activityType = ActivityTypeOptions.ACTIVITY_COMMON_OFFICE_OPEN
    first.floorArea = 2000.0
    project = il_ops.add_interior_space_to_project(project, area.key, first)

    second = get_default_interior_space_template()
    second.areaDescription = "Conference Room"
    second.activityType = ActivityTypeOptions.ACTIVITY_COMMON_CONFERENCE_HALL
    second.floorArea = 500.0
    project = il_ops.add_interior_space_to_project(project, area.key, second)
    return project


def _project_with_assemblies():
    """Default 90.1-2022 project with one ag wall, bg wall, roof and floor."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_90_1_2022
    project = ba_ops.add_building_area_to_project(
        project, get_default_building_area_template()
    )
    key = str(project.lighting.wholeBldgUse[0].key)
    project = env_ops.add_ag_wall_to_project(project, key, example_ag_wall())
    project = env_ops.add_bg_wall_to_project(project, key, example_bg_wall())
    project = env_ops.add_roof_to_project(project, key, example_roof())
    project = env_ops.add_floor_to_project(project, key, example_floor())
    return project


def _project_with_energy_credit():
    """IECC 2024 project with one building area and one energy credit.

    Returns the project and the building area key.
    """
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2024
    project = ba_ops.add_building_area_to_project(
        project, get_default_building_area_template()
    )
    key = str(project.lighting.wholeBldgUse[0].key)
    project = cr_ops.add_energy_credit_to_project(
        project,
        key,
        EfficiencyPackage(
            type=Credit.EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_FENESTRATION
        ),
    )
    return project, key


def _rooftop_unit(description: str, cooling_capacity: float = 80.0) -> HVACSystem:
    """Gas-heated, air-cooled rooftop unit built from the default template."""
    system = get_default_hvac_system_template()
    system.description = description
    system.coolingEquipment = CoolingEquipmentTypeOptions.ROOFTOP_PACKAGE_UNIT
    system.condenser = CondenserTypeOptions.AIR_COOLED
    system.coolingEquipCapacity = cooling_capacity  # kBtu/hr
    system.heatingEquipment = HeatingEquipmentTypeOptions.CENTRAL_FURNACE
    system.fuel = FuelTypeOptions.GAS
    system.heatingEquipCapacity = 100.0  # kBtu/hr
    return system


FAN_SYSTEM_NAME = "Main Supply Fan System"


def _project_with_fan_system(comply_method="FAN_SYSTEM_MOTOR_NAMEPLATE_HP"):
    """IECC 2024 project with one fan system, fan and credit."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2024
    project.hvac = HVAC(
        hvacSystem=[],
        hvacPlant=[],
        fanSystem=[
            FanSystem(
                description=FAN_SYSTEM_NAME,
                complyMethod=comply_method,
                fan=[Fan(description="Supply Fan 1", designBrakeHp=5.0)],
                pressureDropCredits=[
                    FanSystemPressureDropCredits(
                        type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
                        cfm=1000.0,
                    )
                ],
            )
        ],
    )
    return project


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def test_fetch_project_list(client: COMcheckClient):
    """Test fetching the project list."""
    project_list = _live(client.list_projects)
    assert isinstance(project_list, list)


def test_fetch_single_project(client: COMcheckClient):
    """Test fetching a single project, as a model and as JSON, if any exist."""
    project_list = _live(client.list_projects)
    if not project_list or not (project_id := project_list[0].get("_id")):
        pytest.skip("No projects in the account to fetch.")
    record_live_id(project_id)

    project = client.get_project(project_id)
    assert project is not None

    project_json = client.get_project(project_id, mode="json")
    assert isinstance(project_json, dict)


# ---------------------------------------------------------------------------
# Interior lighting
# ---------------------------------------------------------------------------


def test_calculate_interior_space_allowed_wattage(client: COMcheckClient):
    """Test calculating allowed wattage for a single InteriorSpace in a project."""
    project = _project_with_interior_spaces()

    result = _live(
        client.calculate_interior_space_allowed_wattage, project, "Open Office"
    )
    assert isinstance(result, dict)
    assert "spaceAllowedWattage" in result


def test_calculate_interior_spaces_allowed_wattage(client: COMcheckClient):
    """Test calculating allowed wattage for every InteriorSpace in a project."""
    project = _project_with_interior_spaces()

    result = _live(client.calculate_interior_spaces_allowed_wattage, project)
    assert isinstance(result, dict)
    assert "Open Office" in result
    assert "Conference Room" in result


# ---------------------------------------------------------------------------
# Envelope u-values
# ---------------------------------------------------------------------------


def test_update_uvalues(client: COMcheckClient):
    """Test that u-values are calculated and written back onto each assembly."""
    project = _project_with_assemblies()

    result = _live(client.update_uvalues, project)

    assert result is project
    envelope = project.envelope
    for assemblies in (envelope.agWall, envelope.bgWall, envelope.roof, envelope.floor):
        assert assemblies, "expected one assembly of each type"
        for assembly in assemblies:
            assert isinstance(assembly.propUValue, float)
            assert assembly.propUValue > 0
    for wall in envelope.agWall:
        assert isinstance(wall.effectiveUFactor, float)
        assert wall.effectiveUFactor > 0


# ---------------------------------------------------------------------------
# Mechanical
# ---------------------------------------------------------------------------


def test_calculate_water_heater_efficiency(client: COMcheckClient):
    """Test water heater efficiency requirements for a gas storage heater."""
    water_heater = get_default_water_heater_template()
    water_heater.description = "Domestic Hot Water"
    water_heater.swhSystemType = SWHSystemTypeOptions.STORAGE_WATER_HEATER
    water_heater.fuelType = SWHFuelTypeOptions.GAS

    result = _live(
        client.calculate_water_heater_efficiency, water_heater, MECHANICAL_CODE
    )

    assert set(result) == {"Domestic Hot Water"}
    assert isinstance(result["Domestic Hot Water"], WaterHeaterEfficiency)


def test_calculate_hvac_system_efficiency(client: COMcheckClient):
    """Test HVAC efficiency requirements for two systems in one request."""
    systems = [_rooftop_unit("Rooftop Unit 1"), _rooftop_unit("Rooftop Unit 2", 150.0)]

    result = _live(client.calculate_hvac_system_efficiency, systems, MECHANICAL_CODE)

    assert set(result) == {"Rooftop Unit 1", "Rooftop Unit 2"}
    for efficiency in result.values():
        assert isinstance(efficiency, HVACSystemEfficiency)


def test_validate_hvac_system_economizer(client: COMcheckClient):
    """Test economizer validation for a rooftop unit with no economizer."""
    result = _live(
        client.validate_hvac_system_economizer,
        _rooftop_unit("Rooftop Unit 1"),
        MECHANICAL_CODE,
    )

    assert isinstance(result, EconomizerValidation)
    assert result.complies is not None


def test_calculate_plant_efficiency(client: COMcheckClient):
    """Test plant efficiency requirements for the default hot water boiler plant."""
    plant = get_default_hvac_plant_template()
    plant.description = "Boiler 1"

    result = _live(client.calculate_plant_efficiency, plant, MECHANICAL_CODE)

    assert set(result) == {"Boiler 1"}
    assert isinstance(result["Boiler 1"], PlantEfficiency)


def test_calculate_fan_pressure_drop_credit(client: COMcheckClient):
    """Test the pressure drop credit for a MERV 9-12 filter.

    The credit scales with airflow, so it is 0 unless ``cfm`` is set.
    """
    credit = FanSystemPressureDropCredits(
        type="PARTICULATE_FILTRATION_CREDIT_MERV_9_THRU_12",
        cfm=1000.0,
    )

    result = _live(client.calculate_fan_pressure_drop_credit, credit, MECHANICAL_CODE)

    assert isinstance(result, float)
    assert result > 0


def test_check_fan_system_compliance(client: COMcheckClient):
    """Test fan system compliance for a nameplate-HP fan system."""
    fan_system = FanSystem(
        description="Supply Fan System 1",
        complyMethod="FAN_SYSTEM_MOTOR_NAMEPLATE_HP",
    )

    result = _live(client.check_fan_system_compliance, fan_system, MECHANICAL_CODE)

    assert isinstance(result, FanSystemComplianceResult)
    assert result.complies is not None


def test_calculate_fan_maximum_allowable_hp(client: COMcheckClient):
    """Test the maximum nameplate HP for a fan with a design brake HP."""
    fan = Fan(description="Supply Fan 1", designBrakeHp=5.0)

    result = _live(client.calculate_fan_maximum_allowable_hp, fan, MECHANICAL_CODE)

    assert isinstance(result, float)
    assert result > 0


def test_update_fan_system_compliance(client: COMcheckClient):
    """Test that fan system compliance is written back onto the project."""
    project = _project_with_fan_system()

    result = _live(client.update_fan_system_compliance, project, FAN_SYSTEM_NAME)

    assert result is project
    fan_system = project.hvac.fanSystem[0]
    assert fan_system.description == FAN_SYSTEM_NAME
    assert fan_system.complies is not None


def test_update_fan_pressure_drop_credits(client: COMcheckClient):
    """Test that pressure drop credit values are written back onto the project."""
    project = _project_with_fan_system()

    result = _live(client.update_fan_pressure_drop_credits, project, FAN_SYSTEM_NAME)

    assert result is project
    (credit,) = project.hvac.fanSystem[0].pressureDropCredits
    assert isinstance(credit.pressureDropCredit, float)
    assert credit.pressureDropCredit > 0


def test_update_fan_maximum_allowable_hp(client: COMcheckClient):
    """Test that each fan's brake HP and maximum nameplate HP are written back."""
    project = _project_with_fan_system("FAN_SYSTEM_MOTOR_BRAKE_HP")

    result = _live(client.update_fan_maximum_allowable_hp, project, FAN_SYSTEM_NAME)

    assert result is project
    (fan,) = project.hvac.fanSystem[0].fan
    # With no brakeHp entered, the engine uses the design brake HP.
    assert fan.brakeHp == 5.0
    assert isinstance(fan.maxNameplateHp, float)
    assert fan.maxNameplateHp >= fan.brakeHp
    assert fan.designBrakeHp == 5.0


def test_brake_hp_fan_system_complies_after_update(client: COMcheckClient):
    """A brake HP fan system fails until update_fan_maximum_allowable_hp runs."""
    fan = Fan(
        description="Supply Fan 1",
        fanType="FAN_TYPE_SUPPLY",
        fanVolumeType="FAN_VOLUME_TYPE_CONSTANT",
        volume=4000.0,  # cfm
        nameplateHp=5.0,
        fanEfficiency=1.1,  # FEI
        designBrakeHp=3.5,
    )
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2024
    project.hvac = HVAC(
        hvacSystem=[],
        hvacPlant=[],
        fanSystem=[
            FanSystem(
                description=FAN_SYSTEM_NAME,
                complyMethod="FAN_SYSTEM_MOTOR_BRAKE_HP",
                fan=[fan],
                pressureDropCredits=[],
            )
        ],
    )

    before = _live(
        client.check_fan_system_compliance, project.hvac.fanSystem[0], MECHANICAL_CODE
    )
    assert before.complies is False

    _live(client.update_fan_maximum_allowable_hp, project, FAN_SYSTEM_NAME)
    after = _live(
        client.check_fan_system_compliance, project.hvac.fanSystem[0], MECHANICAL_CODE
    )

    assert project.hvac.fanSystem[0].fan[0].brakeHp == 3.5
    assert after.complies is True


# ---------------------------------------------------------------------------
# Energy credits
# ---------------------------------------------------------------------------


def test_calculate_energy_credits(client: COMcheckClient):
    """Test calculating the proposed and required credits of a project."""
    project, _ = _project_with_energy_credit()
    before = project.model_dump(mode="json")

    result = _live(client.calculate_energy_credits, project)

    assert isinstance(result, EnergyCreditResult)
    assert result.required is not None
    assert result.proposed is not None
    assert project.model_dump(mode="json") == before


def test_calculate_single_energy_credit(client: COMcheckClient):
    """Test calculating one credit on its own leaves the project untouched."""
    project, key = _project_with_energy_credit()
    before = project.model_dump(mode="json")

    result = _live(
        client.calculate_single_energy_credit,
        project,
        key,
        EfficiencyPackage(
            type=Credit.EFF_PACKAGE_ENERGY_CREDIT_IECC2024_REDUCE_AIR_INFILTRATION,
            airInfiltration=0.25,
            airInfiltrationMeasurementType="AIR_INFILTRATION_MEASUREMENT_75PA",
        ),
    )

    assert isinstance(result, EnergyCreditResult)
    assert result.proposed is not None
    # Only the trial credit was calculated, not the one already in the project.
    credit_types = {credit.creditType for credit in result.energyCredits}
    assert (
        str(Credit.EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_FENESTRATION.value)
        not in credit_types
    )
    assert project.model_dump(mode="json") == before


# ---------------------------------------------------------------------------
# Renewables
# ---------------------------------------------------------------------------


def test_area_for_renewable(client: COMcheckClient):
    """Test calculating renewable areas for a default project."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2021

    result = _live(client.area_for_renewable, project)
    assert result is project


def test_renewable_capacity(client: COMcheckClient):
    """Test calculating renewable capacity for a default project."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2021

    result = _live(client.renewable_capacity, project)
    assert result is project


def test_set_renewable_exception(client: COMcheckClient):
    """Test setting a renewable exception and refreshing capacity."""
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_IECC2021
    exception = RenewableExceptionOptions.RENEWABLE_ONSITE_EXCEPTION_LOW_SOLAR_RAD

    result = _live(client.set_renewable_exception, project, exception)

    assert result is project
    assert project.renewable.renewableException == exception


# ---------------------------------------------------------------------------
# Compliance, requirements and report
# ---------------------------------------------------------------------------


def _compliance_project():
    project = get_default_project_template()
    project.control.code = EnergyCodeOptions.CEZ_90_1_2022
    return project


def test_check_UA_compliance(client: COMcheckClient):
    """Test the UA path compliance check returns a result payload."""
    result = _live(client.check_UA_compliance, _compliance_project())
    assert result is not None


def test_check_requirements(client: COMcheckClient):
    """Test the requirements check returns a result payload."""
    result = _live(client.check_requirements, _compliance_project())
    assert result is not None


def test_generate_report(client: COMcheckClient, tmp_path):
    """Test generating a report and downloading the PDF."""
    result = _live(
        client.generate_report,
        _compliance_project(),
        download=True,
        download_dir=str(tmp_path),
    )

    assert result is not None
    assert result["url"]
    assert result["fileName"]
    pdf = tmp_path / result["fileName"]
    assert pdf.read_bytes().startswith(b"%PDF")


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------


def test_simulation_round_trip(client: COMcheckClient):
    """Test starting a simulation, polling it to completion and reading results.

    No project id is passed, so nothing is saved to the account. The project
    needs envelope assemblies because ``start_run_simulation`` refreshes
    u-values first, and the u-value endpoint rejects an empty envelope.
    """
    session_id = _live(client.start_run_simulation, _project_with_assemblies())
    assert session_id

    deadline = time.monotonic() + SIMULATION_TIMEOUT_SECONDS
    status = client.get_simulation_status(session_id)
    while status["status"] not in (SimulationStatus.SUCCESS, SimulationStatus.FAILED):
        if time.monotonic() > deadline:
            pytest.fail(
                f"Simulation {session_id} did not finish within "
                f"{SIMULATION_TIMEOUT_SECONDS}s (last status: {status['status']})."
            )
        time.sleep(SIMULATION_POLL_SECONDS)
        status = client.get_simulation_status(session_id)

    assert status["sessionId"] == session_id
    assert status["status"] == SimulationStatus.SUCCESS, status.get("message")

    result = client.get_simulation_result(session_id)
    assert result["sessionId"] == session_id
    assert result["performanceRating"] is not None
