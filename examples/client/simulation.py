"""Example of using COMcheck API client simulation functions.

For codes based on 90.1-2013 (90.1-2013 to 2022 and state codes based on
them), the envelope result of a new construction or addition comes from the
envelope simulation. ``client.generate_report`` doesn't run it:
it reads the project's ``performanceRating``, and without it the report shows
"Envelope TBD: Compliance results are out of date". Run the simulation, wait
for it to finish, and copy its ratings onto the project before generating the
report. IECC codes don't need it.
"""

import os
import time

from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.constants.common_constants import PROJECT_TEMPLATE
from comcheck_api.types.core_types import EnergyCodeOptions

# The project in your COMcheck account to work with. Replace this with one of
# your project ids (client.list_projects() lists them; use the "_id" field).
# Only Example 4 uses it, and it saves the project before simulating.
PROJECT_ID = "your-project-id"

POLL_SECONDS = 15
TIMEOUT_SECONDS = 15 * 60  # a simulation usually takes a few minutes

# Initialize client
load_dotenv(override=True)
client = COMcheckClient()
api_key = os.getenv("COM_API_KEY") or "your-api-key-here"
client.set_api_key(api_key)

# Example 1: Start a simulation without saving to a project
project = PROJECT_TEMPLATE.model_copy(deep=True)
project.control.code = EnergyCodeOptions.CEZ_90_1_2022
session_id = client.start_run_simulation(project)
print(f"Started simulation: {session_id}")

# Example 2: Wait for it to finish. "SUCCESS" and "FAILED" are final.
# "FAILED" is also the status of a project that doesn't comply: its message is
# "Compliance check failed" and the result still has its rating.
started = time.monotonic()
while True:
    status = client.get_simulation_status(session_id)
    print(f"Simulation status: {status['status']}")
    if status["status"] in ("SUCCESS", "FAILED"):
        break
    if time.monotonic() - started > TIMEOUT_SECONDS:
        raise TimeoutError(f"Simulation {session_id} didn't finish")
    time.sleep(POLL_SECONDS)
print(f"Simulation message: {status.get('message')}")

# Example 3: Get the results and copy the ratings onto the project, so the
# report uses them (generate_report warns while performanceRating is unset).
# A result without a baselineBpf is a simulation error, not a rating. A
# rating of 0 is real: shortfalls under 0.5% are given as 0.
results = client.get_simulation_result(session_id)
print(f"Simulation results: {results}")
if not results.get("baselineBpf"):
    raise RuntimeError(f"Simulation failed: {status.get('message')}")
project.performanceRating = results["performanceRating"]
project.energyCreditPerformanceRating = results["energyCreditPerformanceRating"]
# Save it with client.update_project, or generate the report:
# client.generate_report(project, download=True)

# Example 4: Run simulation for an existing project (saves it first)
session_id = client.start_run_simulation(project, PROJECT_ID)
print(f"Started simulation for project {PROJECT_ID}: {session_id}")
