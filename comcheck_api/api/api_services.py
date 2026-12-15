"""COMCheck API service module for making HTTP requests to the COMCheck API."""

"""Note: Service layer accepts raw data types (dicts) as inputs to stay simple and
HTTP-library-friendly, but returns validated Pydantic models to provide type safety
and catch API schema mismatches at the boundary."""

import logging
import os
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Dict, List, NoReturn, Optional, Tuple

import httpx

from comcheck_api.exceptions import (
    COMCheckHTTPError,
    COMCheckConnectionError,
    COMCheckValidationError,
)
from comcheck_api.types.api_types import (
    RunSimulationResponse,
    SimulationStatusResponse,
    SimulationResultResponse,
)

try:
    CLIENT_VERSION = version("comcheck_api")
except PackageNotFoundError:
    # Running from a source checkout without an installed distribution.
    CLIENT_VERSION = "unknown"


class COMCheckApiService:
    """Low-level HTTP service for the COMcheck Web API.

    Handles authentication, request construction, response parsing, and
    error mapping.  Methods accept raw dicts as inputs and return either
    raw dicts or validated Pydantic response models.

    Can be used as a context manager::

        with COMCheckApiService(api_key="key") as svc:
            data = svc.get_project("123")
    """

    def __init__(self, api_key: str) -> None:
        """Initialize COMCheck API service.

        Args:
            api_key: API key for authentication

        Raises:
            ValueError: If API key is not provided
        """
        if not api_key:
            raise ValueError(
                "COM_API_KEY is not set. Please provide it as a constructor parameter "
                "or set it in your environment variables."
            )
        self.api_key = api_key
        self.base_url: str = os.getenv(
            "COMCHECK_API_URL", "https://comcheck.energycode.pnl.gov/checkweb-api/COM"
        )
        self._client: Optional[httpx.Client] = None
        self._code_based_on: Dict[Tuple[str, str], bool] = {}

    def _get_client(self) -> httpx.Client:
        """Get or create HTTP client instance.

        Returns:
            Configured httpx.Client instance
        """
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                headers=self._prepare_headers(),
                timeout=30.0,
            )
        return self._client

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare headers for API requests.

        Returns:
            HTTP headers dictionary
        """
        return {
            "x-api-key": self.api_key,
            "x-client-version": CLIENT_VERSION,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _handle_api_error(self, error: Exception) -> NoReturn:
        """Handle API errors with detailed logging and raise custom exceptions.

        Args:
            error: The error object to handle

        Raises:
            COMCheckHTTPError: For HTTP status errors
            COMCheckConnectionError: For connection/request errors
            COMCheckValidationError: For validation errors
        """
        logger = logging.getLogger(__name__)

        if isinstance(error, httpx.HTTPStatusError):
            logger.error(
                "HTTP error occurred (Status: %s): %s\nResponse body: %s",
                error.response.status_code,
                error,
                error.response.text,
                exc_info=True,
                extra={
                    "response_data": error.response.text,
                    "response_headers": dict(error.response.headers),
                },
            )
            raise COMCheckHTTPError(
                status_code=error.response.status_code,
                message=error.response.reason_phrase,
                response_data=error.response.text,
            ) from error
        elif isinstance(error, httpx.RequestError):
            logger.error(
                "Request error occurred: %s",
                error,
                exc_info=True,
                extra={"request": str(error.request)},
            )
            raise COMCheckConnectionError(
                f"Failed to connect to COMcheck API: {str(error)}"
            ) from error
        else:
            logger.error("Unexpected error: %s", error, exc_info=True)
            raise

    def get_project(self, project_id: str) -> Dict[str, Any]:
        """Get a single project by ID.

        Args:
            project_id: The project ID to retrieve

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.get(f"/project/{project_id}")
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def get_project_list(self) -> Dict[str, Any]:
        """Get a list of all projects.

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.get("/projects")
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def update_project(
        self, project_id: str, project_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update a project by ID.

        Args:
            project_id: The project ID to update
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.put(f"/project/{project_id}", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def assemblies_uvalue(
        self, uvalue_data: Dict[str, Any], energy_code: str
    ) -> Dict[str, Any]:
        """Calculate u-values for all envelope assemblies (bulk endpoint).

        Args:
            uvalue_data: The request body: the project ``location`` and the
                envelope assembly lists,
                ``{"location": {...}, "agWall": [...], "roof": [...], ...}``.
                The location is required because the required u-values
                depend on the climate zone.
            energy_code: The energy code for the api end point path

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/assemblies/uvalues", json=uvalue_data
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def interior_space_allowed_wattage(
        self, project_data: Dict[str, Any], energy_code: str, area_description: str
    ) -> Dict[str, Any]:
        """Calculate allowed wattage for a single interior lighting space.

        Args:
            project_data: The whole project to send in the request body
            energy_code: The energy code for the api end point path
            area_description: The ``areaDescription`` of the interior space
                (``activityUse``) in the project to calculate

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/activity-use/allowed-wattage",
                params={"areaDescription": area_description},
                json=project_data,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def interior_spaces_allowed_wattage(
        self, project_data: Dict[str, Any], energy_code: str
    ) -> Dict[str, Any]:
        """Calculate allowed wattage for every interior lighting space in a project.

        Args:
            project_data: The whole project to send in the request body
            energy_code: The energy code for the api end point path

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/activity-uses/allowed-wattage",
                json=project_data,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def check_UA_compliance(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check UA path compliance for a project.

        Args:
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/compliance", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def check_requirements(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check requirements for a project.

        Args:
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/requirements", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def generate_report(self, report_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a PDF report for a project.

        The API stores the generated PDF in S3 and returns a presigned URL
        to download it.

        Args:
            report_data: The report request body, containing ``building`` (the
                project data) and the ``envelope``, ``extlighting``,
                ``intlighting``, and ``mechanical`` section flags, plus the
                ``useBackstopCompliance`` flag.

        Returns:
            API response as a dictionary with ``url`` (the presigned S3 URL),
            ``expires``, and ``fileName``

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/report", json=report_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def start_run_simulation(
        self, project_data: Dict[str, Any]
    ) -> RunSimulationResponse:
        """Start a simulation.

        Args:
            project_data: The project data to send in the request body

        Returns:
            RunSimulationResponse with session information

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/compliance/start-run-simulation", json=project_data
            )
            response.raise_for_status()
            return RunSimulationResponse.model_validate(response.json())
        except Exception as error:
            self._handle_api_error(error)

    def get_simulation_status(self, session_id: str) -> SimulationStatusResponse:
        """Get status of a simulation.

        Args:
            session_id: The session ID of the simulation

        Returns:
            SimulationStatusResponse with status information

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.get(
                f"/compliance/get-status-simulation?sessionId={session_id}"
            )
            response.raise_for_status()
            return SimulationStatusResponse.model_validate(response.json())
        except Exception as error:
            self._handle_api_error(error)

    def get_simulation_result(self, session_id: str) -> SimulationResultResponse:
        """Get result of a simulation.

        Args:
            session_id: The session ID of the simulation

        Returns:
            SimulationResultResponse with simulation results

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.get(
                f"/compliance/get-result-simulation?sessionId={session_id}"
            )
            response.raise_for_status()
            return SimulationResultResponse.model_validate(response.json())
        except Exception as error:
            self._handle_api_error(error)

    def is_code_based_on(self, base_code: str, code: str) -> bool:
        """Return whether ``code`` is ``base_code`` or is based on it.

        Calls ``GET /{code}/is-code-based-on?baseCode={base_code}``. Code
        lineage doesn't change, so each pair is asked once and the answer is
        cached.

        Args:
            base_code: The energy code to look for, e.g. ``"CEZ_90_1_2013"``.
            code: The energy code to check, e.g. ``"CEZ_NYC2025_9012022"``.

        Returns:
            The API's answer; ``False`` for a base code it doesn't know.

        Raises:
            COMCheckHTTPError: If the API returns an error status, e.g. 400
                when ``code`` isn't a COMcheck energy code
            COMCheckConnectionError: If the request fails
        """
        key = (base_code, code)
        if key not in self._code_based_on:
            try:
                response = self._get_client().get(
                    f"/{code}/is-code-based-on", params={"baseCode": base_code}
                )
                response.raise_for_status()
                self._code_based_on[key] = response.json().get("data") is True
            except Exception as error:
                self._handle_api_error(error)
        return self._code_based_on[key]

    def renewable_capacity(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate required and proposed renewable capacity for a project.

        Args:
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary. ``data`` holds
            ``requiredRenewableCapacity``, ``proposedRenewableCapacity``,
            ``requiredOffsiteRenewableProcurementEnergy``,
            ``proposedOffsiteRenewableProcurementEnergy``, and
            ``renewableComplianceStatus``.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/renewable/renewable-capacity", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def area_for_renewable(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate the building areas used for renewable requirements.

        Args:
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary. ``data`` holds
            ``largestThreeFloorArea`` and ``roofAreaForRenewable``.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/renewable/area-for-renewable", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def update_energy_credits(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate the proposed and required energy credits for a project.

        Args:
            project_data: The project data to send in the request body

        Returns:
            API response data as dictionary. ``data`` holds ``energyCredits``,
            ``proposed``, ``required``, ``proposedRenewableAndLoadMgmt``,
            ``requiredRenewableAndLoadMgmt``, ``warnings``, and ``userAlerts``.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post("/update-energy-credits", json=project_data)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def water_heater_efficiency(
        self,
        swh_data: Dict[str, Any] | List[Dict[str, Any]],
        energy_code: str,
        water_heater_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calculate efficiency for water heater systems.

        Args:
            swh_data: ServiceWaterHeatingSystem data or list of systems
            energy_code: The energy code for the endpoint path
            water_heater_name: Optional name to match a system description

        Returns:
            API response data as dictionary. ``data`` is a dict keyed by
            system description, with ``minEfficiency``, ``maxEfficiency``,
            and ``efficiencyUnits``.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            params = (
                {"waterHeaterName": water_heater_name} if water_heater_name else None
            )
            response = client.post(
                f"/{energy_code}/mechanical/water-heaters/efficiency",
                json=swh_data,
                params=params,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def hvac_system_efficiency(
        self,
        hvac_data: Dict[str, Any] | List[Dict[str, Any]],
        energy_code: str,
        hvac_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calculate efficiency for HVAC systems.

        Args:
            hvac_data: HVACSystem data or list of systems
            energy_code: The energy code for the endpoint path
            hvac_name: Optional name to match a system description

        Returns:
            API response data as dictionary. ``data`` is a dict keyed by
            system description, with efficiency fields.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            params = {"hvacName": hvac_name} if hvac_name else None
            response = client.post(
                f"/{energy_code}/mechanical/hvac-systems/efficiency",
                json=hvac_data,
                params=params,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def hvac_system_economizers_validation(
        self, hvac_data: Dict[str, Any], energy_code: str
    ) -> Dict[str, Any]:
        """Validate economizer requirements for an HVAC system.

        Args:
            hvac_data: Single HVACSystem data
            energy_code: The energy code for the endpoint path

        Returns:
            API response data as dictionary. ``data`` holds the economizer
            validation fields (``coolCapLimitNoEconomizer``,
            ``coolCapNoReqLimit``, ``coolCapNoEconomizer``, ``complies``).

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/mechanical/hvac-systems/economizers-validation",
                json=hvac_data,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def plant_efficiency(
        self,
        plant_data: Dict[str, Any] | List[Dict[str, Any]],
        energy_code: str,
        plant_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calculate efficiency for HVAC plants.

        Args:
            plant_data: HVACPlant data or list of plants
            energy_code: The energy code for the endpoint path
            plant_name: Optional name to match a plant description

        Returns:
            API response data as dictionary. ``data`` is a dict keyed by
            plant description, with efficiency fields.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            params = {"plantName": plant_name} if plant_name else None
            response = client.post(
                f"/{energy_code}/mechanical/plants/efficiency",
                json=plant_data,
                params=params,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def fan_pressure_drop_credit(
        self,
        credit_data: Dict[str, Any],
        energy_code: str,
        fan_pressure_credit_type: str,
    ) -> Dict[str, Any]:
        """Calculate pressure drop credit for a fan system.

        Args:
            credit_data: FanSystemPressureDropCredits data without type field
            energy_code: The energy code for the endpoint path
            fan_pressure_credit_type: The credit type (required query param)

        Returns:
            API response data as dictionary. ``data`` holds
            ``pressureDropCredit``.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/mechanical/fan-systems/fan-pressure-credit",
                json=credit_data,
                params={"fanPressureCreditType": fan_pressure_credit_type},
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def fan_system_compliance(
        self, fan_system_data: Dict[str, Any], energy_code: str
    ) -> Dict[str, Any]:
        """Check compliance for a fan system.

        Args:
            fan_system_data: Single FanSystem data
            energy_code: The energy code for the endpoint path

        Returns:
            API response data as dictionary. ``data`` holds compliance fields.

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/mechanical/fan-systems/compliance",
                json=fan_system_data,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def fan_maximum_allowable_hp(
        self, fan_data: Dict[str, Any], energy_code: str
    ) -> Dict[str, Any]:
        """Calculate maximum allowable horsepower for a fan.

        Args:
            fan_data: A single object with ``designBrakeHp`` and ``brakeHp``.
                Both keys are required; the endpoint returns a server error
                if ``brakeHp`` is absent or if a list is sent.
            energy_code: The energy code for the endpoint path

        Returns:
            API response data as dictionary. ``data`` holds ``brakeHp`` (the
            maximum BHP) and ``maxNameplateHp`` (the largest motor allowed
            for it).

        Raises:
            COMCheckHTTPError: If the API returns an error status
            COMCheckConnectionError: If the request fails
        """
        try:
            client = self._get_client()
            response = client.post(
                f"/{energy_code}/mechanical/fan-systems/maximum-allowable-hp",
                json=fan_data,
            )
            response.raise_for_status()
            return response.json()
        except Exception as error:
            self._handle_api_error(error)

    def close(self) -> None:
        """Close the HTTP client connection."""
        if self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> "COMCheckApiService":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()
