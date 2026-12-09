"""Example of using COMcheck API client simulation functions."""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.constants.common_constants import PROJECT_TEMPLATE
from comcheck_api.types.core_types import EnergyCodeOptions

# The project in your COMcheck account to work with. Replace this with one of
# your project ids (client.list_projects() lists them; use the "_id" field).
# Only Example 4 uses it, and it saves the project before simulating.
PROJECT_ID = "your-project-id"

# Initialize client
load_dotenv(override=True)
client = COMcheckClient()
api_key = os.getenv("COM_API_KEY") or "your-api-key-here"
client.set_api_key(api_key)

# Example 1: Run a simulation without saving to a project
project = PROJECT_TEMPLATE.model_copy(deep=True)
project.control.code = EnergyCodeOptions.CEZ_90_1_2022
session_id = client.start_run_simulation(project)
print(f"Started simulation: {session_id}")

# Example 2: Check simulation status
status = client.get_simulation_status(session_id)
print(f"Simulation status: {status}")

# Example 3: Get simulation results
results = client.get_simulation_result(session_id)
print(f"Simulation results: {results}")

# Example 4: Run simulation for an existing project
session_id = client.start_run_simulation(project, PROJECT_ID)
print(f"Started simulation for project {PROJECT_ID}: {session_id}")
