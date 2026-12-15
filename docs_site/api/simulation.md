# Simulation

The simulation is the ASHRAE 90.1 Appendix C envelope simulation. It runs
for codes based on 90.1 (90.1-2013 to 2022 and state codes based on them) and
on IECC 2024. It builds a baseline and a proposed building that differ only
in the envelope, simulates both with EnergyPlus, and compares their annual
energy cost. Both buildings get the same HVAC system, infiltration and
internal loads, so the project's lighting, mechanical and renewable inputs
don't change the result.

## Workflow

Start the simulation, then wait for its result:

```python
from comcheck_api import COMcheckClient, COMCheckSimulationError

client = COMcheckClient(api_key="your-key")
project = client.get_project("project-id")

session_id = client.start_run_simulation(project)
try:
    result = client.wait_for_simulation_result(session_id)  # a few minutes
except COMCheckSimulationError as error:
    print(f"The simulation hit an error: {error}")  # fix the input and rerun
else:
    print(f"Performance rating: {result['performanceRating']}%")
    project.performanceRating = result["performanceRating"]
    project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
```

`wait_for_simulation_result` checks the status every 5 seconds (change it with
`interval=`) for up to 15 minutes (`timeout=`, then `TimeoutError`), and
returns the server's result unchanged.

## Outcomes

A simulation ends one of three ways. The status alone doesn't say whether the
envelope complies: `FAILED` is used both for a project that doesn't comply
and for an error.

| Outcome | Status and message | `wait_for_simulation_result` | Result |
|---|---|---|---|
| **Finished** | `SUCCESS` | Returns the result | All the ratings (for IECC 2024, only `energyCreditPerformanceRating`). Check `performanceRating`: the report passes the envelope at 0 or more, and a rating between -5% and 0 still finishes as `SUCCESS` |
| **Doesn't comply** | `FAILED`, message exactly "Compliance check failed" (`SIMULATION_NOT_COMPLIANT_MESSAGE`) | Returns the result | `performanceRating` below -5%. The run stopped early, so `energyCreditPerformanceRating` is 0 |
| **Error** | `FAILED`, any other message | Raises `COMCheckSimulationError` with the message | No ratings |

Compare the whole message, not its start. One error message also begins
with the same words: "Compliance check failed. energy code ... is not
supported by this Appx C service.". Error messages include "Simulation
failed - check your input" and "'<code>' is not a valid Energy Code".

Whatever the outcome, the rating is the result to use: copy it onto the
project (see below). The status, message and result fields are described
under [Simulation status](#simulation-status) and
[Simulation results](#simulation-results) for when you poll yourself.

## When to run the simulation

COMcheck uses the simulation's ratings in two places. `generate_report`
doesn't run the simulation; it reads the ratings stored on the project. Run it whenever one of these applies, and again after changing
the envelope.

| Rating | Used for | When |
|---|---|---|
| `performanceRating` | The envelope compliance result | Codes based on 90.1-2013 (90.1-2013 to 2022 and state codes based on them, such as `CEZ_MN` and `CEZ_NYC2025_9012022`), `projectType` `NEW_CONSTRUCTION` or `ADDITION`, and `control.complianceMode` not `PRESCRIPTIVE` |
| `energyCreditPerformanceRating` | The envelope performance energy credit: `max(0, rating × 10)` credits | The project claims `EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE` (codes based on 90.1-2022), `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC` (codes based on IECC 2024: C406.2.1.1, E01 "Improved envelope performance, ASHRAE 90.1 Appendix C") or `ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE` (`CEZ_VT2024_IECC2021`) |

Don't confuse the IECC 2024 E01 credit with
`EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_ENVELOPE_PERFORMANCE`: despite its
name, that's E02 (C406.2.1.2, component performance envelope reduction),
calculated from the U-factors without the simulation.

Alterations and prescriptive projects use
the U-factors for the envelope result instead (UA trade-off, prescriptive or
alteration rules). IECC codes before IECC 2024 don't use the simulation, and
the simulation ends as `FAILED` with "'<code>' is not a valid Energy Code".

For the envelope result, the report passes the envelope when the rating is 0
or more. With `use_backstop_compliance=True` (90.1-2022), it adds the backstop
limit to the rating first. The envelope fails before the rating is checked
when the mandatory requirements aren't met. While `performanceRating` is
`None` (as in the project template), `generate_report` emits a `UserWarning`
and the report shows "Envelope TBD: Compliance results are out of date".

Copy both ratings onto the project before generating the report or saving:

```python
project.performanceRating = result["performanceRating"]
project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
report = client.generate_report(project)
```

A rating of 0 is a real result: the simulation gives 0 for shortfalls under
0.5%. For codes based on 90.1-2022, one run gives both ratings, but
`energyCreditPerformanceRating` is only calculated when `performanceRating` is
-5% or more. For codes based on IECC 2024 (and `CEZ_VT2024_IECC2021`), the
simulation only calculates `energyCreditPerformanceRating`: `performanceRating`,
`proposedBpf` and `baselineBpf` are 0, and the status is `SUCCESS` unless the
simulation hits an error.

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
on the project you pass in before submitting, by calling
`update_uvalues(project)`. This sends the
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
| `message` | What the server is doing, or why it failed |

`status` is one of the `SimulationStatus` values
(`from comcheck_api.types import SimulationStatus`):

| Value | Meaning |
| --- | --- |
| `EVALUATING` | Queued; the simulation hasn't started yet |
| `INITIALIZING` | Still running: validating the project |
| `GENERATING_BASELINE` | Still running |
| `GENERATING_PROPOSED` | Still running |
| `RUNNING_SIMULATIONS` | Still running |
| `CALCULATING_RESULTS` | Still running |
| `SUCCESS` | Finished; get the results |
| `FAILED` | Finished: doesn't comply or an error, depending on the message. See [Outcomes](#outcomes) |

Only `SUCCESS` and `FAILED` are final. The server may add other states, so
treat any other value as still running.

If you poll yourself instead of calling `wait_for_simulation_result`, wait at
least 5 seconds between requests. After `FAILED` with "Compliance check
failed", the ratings are saved a moment after the status, so fetch the result
again while `performanceRating` is `None`.

## Simulation results

`get_simulation_result` returns a dict with:

| Key | Description |
| --- | --- |
| `sessionId` | The session identifier |
| `performanceRating` | Envelope performance rating, in %: `100 × (baselineBpf − proposedBpf) / baselineBpf`. Positive means the proposed envelope costs less to run than the baseline |
| `energyCreditPerformanceRating` | The same comparison against the baseline used for energy credits |
| `proposedBpf` | Annual energy cost of the proposed building ($) |
| `baselineBpf` | Annual energy cost of the baseline building ($). When more than a quarter of the vertical glazing faces east or west, it's the average of four orientations |

The values are `None` until the simulation saves them. After an error they
are `None` or 0.
