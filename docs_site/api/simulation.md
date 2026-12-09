# Simulation

COMcheck evaluates whether a building design meets energy code requirements
by running a compliance simulation. The simulation compares the proposed
building envelope against baseline performance factors and returns a
**performance rating** that indicates pass/fail status.

## Workflow

A simulation run follows three steps:

1. **Start** the simulation with a project.
2. **Poll** for completion.
3. **Retrieve** the results.

```python
import time
from comcheck_api import COMcheckClient
from comcheck_api.types import SimulationStatus

client = COMcheckClient(api_key="your-key")
project = client.get_project("project-id")

# 1. Start
session_id = client.start_run_simulation(project)

# 2. Poll until SUCCESS or FAILED; don't poll faster than every 5 seconds
while True:
    status = client.get_simulation_status(session_id)
    if status["status"] == SimulationStatus.SUCCESS:
        break
    if status["status"] == SimulationStatus.FAILED:
        raise RuntimeError(f"Simulation failed: {status.get('message')}")
    time.sleep(5)

# 3. Results
result = client.get_simulation_result(session_id)
print(f"Performance Rating: {result['performanceRating']}")
```

## Running without a saved project

You can simulate a project that only exists locally without saving it to the
server first. Build a project from the default template, configure it, and
pass it directly:

```python
from comcheck_api import COMcheckClient
from comcheck_api.defaults import get_default_project_template
from comcheck_api.types.core_types import EnergyCodeOptions

client = COMcheckClient(api_key="your-key")

project = get_default_project_template()
project.control.code = EnergyCodeOptions.CEZ_90_1_2022

session_id = client.start_run_simulation(project)
```

## Running for an existing project

When you pass a `project_id`, the client saves the project via
`update_project` before launching the simulation:

```python
session_id = client.start_run_simulation(project, project_id="your-project-id")
```

## Envelope u-values

`start_run_simulation` always refreshes the calculated envelope u-values
before submitting, by calling `update_uvalues(project)`. This sends the
envelope assemblies and the project `location` (required — the climate zone
drives the required u-values), fetches the proposed/effective u-values, and
writes them
back onto the matching `agWall`, `bgWall`, `roof`, and `floor` components
(matched by `assemblyType`). Only these assembly types receive calculated
u-values, and `effectiveUFactor` applies to `agWall` only.

You normally don't need to call it yourself, but it's available when you
want refreshed u-values on a project outside the simulation flow:

```python
project = client.update_uvalues(project)
```

!!! warning "Missing inputs raise `ValueError`"
    `update_uvalues` checks the assemblies before sending anything, and
    raises `ValueError` naming the first assembly that has:

    - no construction type (`wallType`, `roofType` or `floorType`);
    - a below-grade wall with a `wallHeight` of 0;
    - a slab-on-grade floor (`HEATED_SLAB_ON_GRADE` or
      `UNHEATED_SLAB_ON_GRADE`) with no `insulationPosition`. Use
      `NO_INSULATION` for an uninsulated slab.

    Without these inputs the u-value would be missing or 0, and a 0 would
    pass compliance. `start_run_simulation` runs the same check.

    The below-grade wall template has a `wallHeight` of 0, so set it before
    calculating u-values or running a simulation.

## Simulation status

`get_simulation_status` returns a dict with:

| Key | Description |
| --- | --- |
| `sessionId` | The session identifier |
| `status` | The simulation's current state (see below) |
| `message` | Optional details (present on failure) |

`status` is one of the `SimulationStatus` values
(`from comcheck_api.types import SimulationStatus`):

| Value | Meaning |
| --- | --- |
| `INITIALIZING` | Still running |
| `GENERATING_BASELINE` | Still running |
| `GENERATING_PROPOSED` | Still running |
| `RUNNING_SIMULATIONS` | Still running |
| `CALCULATING_RESULTS` | Still running |
| `EVALUATING` | Still running |
| `SUCCESS` | Finished; get the results |
| `FAILED` | Finished with an error; see `message` |

Only `SUCCESS` and `FAILED` are final. The server may add other states, so
treat any other value as still running.

## Simulation results

`get_simulation_result` returns a dict with:

| Key | Description |
| --- | --- |
| `sessionId` | The session identifier |
| `performanceRating` | Overall compliance rating |
| `energyCreditPerformanceRating` | Rating including energy credits |
| `proposedBpf` | Proposed building performance factor |
| `baselineBpf` | Baseline building performance factor |
