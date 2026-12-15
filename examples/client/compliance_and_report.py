"""Example of using COMcheck API client compliance, requirements, and report functions.

UA path vs. ASHRAE 90.1 Compliance Check
----------------------------------------
ASHRAE 90.1-based codes (and state codes derived from them) have two envelope
checks. Both cover the envelope only:

  1. UA path (check_UA_compliance) — envelope trade-off check.  The
     aggregate UA of proposed assemblies must not exceed the prescriptive
     baseline.  This is fast and synchronous.

  2. Envelope simulation (start_run_simulation / get_simulation_result) —
     compares the proposed envelope against the baseline and returns a
     performanceRating.  It takes a few minutes.  For codes based on
     IECC 2024 it only calculates energyCreditPerformanceRating.

If your project only needs to verify the envelope trade-off path, Example 1 is
sufficient.  For a 90.1 report on a new construction or addition (unless the
compliance mode is prescriptive), the report's envelope result comes from the
simulation: run Example 7 and copy the ratings onto the project before
generating the report.
"""

import os
from dotenv import load_dotenv
from comcheck_api.client import COMcheckClient
from comcheck_api.constants.common_constants import PROJECT_TEMPLATE
from comcheck_api.types.core_types import EnergyCodeOptions

# Initialize client
load_dotenv(override=True)
client = COMcheckClient()
api_key = os.getenv("COM_API_KEY") or "your-api-key-here"
client.set_api_key(api_key)

# Build a project to evaluate
project = PROJECT_TEMPLATE.model_copy(deep=True)
project.control.code = EnergyCodeOptions.CEZ_90_1_2022

# Example 1: UA path compliance check (envelope trade-off path only)
compliance = client.check_UA_compliance(project)
print(f"UA compliance: {compliance}")

# Example 2: Check the applicable requirements for the project
requirements = client.check_requirements(project)
print(f"Requirements: {requirements}")

# Example 3: Generate a PDF report (returns metadata: url, expires, fileName)
report = client.generate_report(project)
if report:
    print(f"Report metadata: {report}")

# Example 4: Generate a report and download the PDF to ~/Downloads
report = client.generate_report(
    project,
    envelope=True,
    intlighting=True,
    extlighting=True,
    mechanical=True,
    download=True,
)
if report:
    print(f"Downloaded report: {report['fileName']}")

# Example 5: Download into a specific directory
report = client.generate_report(project, download=True, download_dir="./reports")
if report:
    print(f"Saved report to ./reports/{report['fileName']}")

# Example 6: Generate a report using backstop compliance (defaults to False)
report = client.generate_report(project, use_backstop_compliance=True)
if report:
    print(f"Backstop compliance report: {report['fileName']}")

# Example 7: ASHRAE 90.1 Compliance Check (envelope simulation)
# wait_for_simulation_result returns the result when the simulation finishes
# and when the envelope doesn't comply (rating below -5%), and raises
# COMCheckSimulationError on an error.
session_id = client.start_run_simulation(project)
result = client.wait_for_simulation_result(session_id)
print(f"ASHRAE 90.1 Compliance Check result: {result}")

# Copy the ratings onto the project so the report shows the envelope result
project.performanceRating = result["performanceRating"]
project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
report = client.generate_report(project)
if report:
    print(f"Report with the envelope simulation result: {report['fileName']}")
