# COMcheck API — Python Package

Type-safe Python client for PNNL's [COMcheck Web](https://comcheck.energycode.pnl.gov/) for building energy code compliance verification.

## Current Status

This package is under active development. Here is the current support status for each section:

| Section | Status |
|---|---|
| Building Area | Supported |
| Envelope (roofs, walls, floors, windows, doors, skylights, thermal bridges) | Supported |
| Interior Lighting | Supported |
| Exterior Lighting | Supported |
| Mechanical | Supported (requirements must be filled out on COMcheck Web) |
| Renewable Energy | Supported |
| Credits | Supported |
| Simulation | Supported |
| Compliance and Reports | Supported |

Mechanical requirements (`requirementAnswer` on HVAC systems, plants, and water heaters) are not supported by this package. Save the project, then open it on [COMcheck Web](https://comcheck.energycode.pnl.gov/) to fill them out.

## Features

- **Type-safe** --- Pydantic models for all API inputs and outputs
- **Envelope management** --- Roofs, walls, floors, windows, doors, skylights, and thermal bridges
- **Lighting management** --- Interior lighting (interior spaces + fixtures) and exterior lighting (exterior areas, zone type + fixtures)
- **Mechanical management** --- HVAC systems, fan systems (fans + pressure drop credits), HVAC plants, and water heaters
- **Renewable energy** --- On-site renewable systems and off-site renewable procurement
- **Credits** --- Energy credits for the project
- **Simulation** --- Start simulations and retrieve results programmatically
- **Compliance and reports** --- Check UA path compliance, and generate PDF compliance reports with selectable sections and optional backstop compliance
- **Validation** --- JSON schema validation and Pydantic type checking at every boundary
- **Introspection** --- Runtime discovery of the available operations and models

## Quick Start

```python
import time

from comcheck_api import COMcheckClient
from comcheck_api.types import SimulationStatus

# Initialize the client
client = COMcheckClient(api_key="your-api-key")

# Fetch a project
project = client.get_project("project-id")

# Run a compliance simulation and wait for it to finish
session_id = client.start_run_simulation(project)
while True:
    status = client.get_simulation_status(session_id)
    if status["status"] in (SimulationStatus.SUCCESS, SimulationStatus.FAILED):
        break
    time.sleep(5)  # don't poll faster than every 5 seconds

result = client.get_simulation_result(session_id)
```

See [Getting Started](getting-started.md) for the full walkthrough.

## Installation

```bash
pip install comcheck_api
```

Or with [uv](https://docs.astral.sh/uv/):

```bash
uv add comcheck_api
```

## Requirements

- Python >= 3.12
- A valid COMcheck API key

## Package Overview

| Module | Description |
|--------|-------------|
| [`comcheck_api.client`](api/client.md) | High-level client interface (`COMcheckClient`), including [simulation](api/simulation.md) and [compliance & reports](api/compliance.md) |
| [`comcheck_api.project_operations`](api/operations/building-area.md) | [Building area](api/operations/building-area.md), [envelope](api/operations/envelope.md), [interior lighting](api/operations/interior-lighting.md), [exterior lighting](api/operations/exterior-lighting.md), [mechanical](api/operations/mechanical.md), [renewable energy](api/operations/renewable-energy.md), and [credits](api/operations/credits.md) operations |
| [`comcheck_api.defaults`](api/defaults.md) | Default templates for projects and building components |
| [`comcheck_api.introspection`](api/introspection.md) / [`comcheck_api.validation`](api/introspection.md) | Runtime discovery of SDK capabilities and project data validation |
| [`comcheck_api.types`](types-guide.md) | Pydantic models for projects and building components |
