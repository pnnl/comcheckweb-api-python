# Simulation

The simulation is the ASHRAE 90.1 Appendix C envelope simulation. It
simulates a baseline and a proposed building that differ only in the
envelope and compares their annual energy cost. Lighting, mechanical and
renewable inputs don't change the result.

`generate_report` doesn't run the simulation: it reads the ratings stored on
the project. Run the simulation first, and again after changing the envelope.

## When to run the simulation

Run it when either rating below is needed.

**`performanceRating`: the envelope compliance result**, for projects that
meet all of these:

- the code is based on 90.1-2013 (90.1-2013 to 2022 and state codes based on
  them, such as `CEZ_MN` and `CEZ_NYC2025_9012022`)
- `projectType` is `NEW_CONSTRUCTION` or `ADDITION`
- `control.complianceMode` isn't `PRESCRIPTIVE`

While it's `None`, `generate_report` emits a `UserWarning`, and the report
shows "Envelope TBD: Compliance results are out of date".

**`energyCreditPerformanceRating`: the envelope performance energy credit**,
worth `max(0, rating × 10)` credits, when the project claims one of these:

| Credit | Codes |
|---|---|
| `EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE` | Based on 90.1-2022 |
| `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC` | Based on IECC 2024 (E01, C406.2.1.1) |
| `ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE` | `CEZ_VT2024_IECC2021` |

Without the rating the credit is 0, and `generate_report` emits a
`UserWarning`.

!!! note "Not every envelope credit uses the simulation"
    `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENHANCED_ENVELOPE_PERFORMANCE` is IECC
    2024 E02 (C406.2.1.2). It's calculated from the U-factors and doesn't use
    the simulation.

Alterations, prescriptive projects and IECC codes before IECC 2024 don't use
the simulation.

## Run the simulation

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
    project.performanceRating = result["performanceRating"]
    project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
    report = client.generate_report(project)
```

- `start_run_simulation(project)` runs a local project as it is; it doesn't
  need to be saved. With `project_id=`, it saves the project with
  `update_project` first.
- `start_run_simulation` updates the envelope U-factors on `project` first
  (see [Envelope U-factors](#envelope-u-factors)).
- `wait_for_simulation_result` checks the status every 5 seconds
  (`interval=`) for up to 15 minutes (`timeout=`, then `TimeoutError`), and
  returns the server's result unchanged.

## Outcomes

A simulation ends one of three ways. `FAILED` alone doesn't mean an error: a
project that doesn't comply also ends as `FAILED`.

| Outcome | Status | `wait_for_simulation_result` |
|---|---|---|
| Finished | `SUCCESS` | Returns the result |
| Doesn't comply | `FAILED`, message exactly "Compliance check failed" | Returns the result |
| Error | `FAILED`, any other message | Raises `COMCheckSimulationError` |

- The not-compliant message is `comcheck_api.types.SIMULATION_NOT_COMPLIANT_MESSAGE`.
  Compare the whole message: one error message starts with the same words
  ("Compliance check failed. energy code ... is not supported by this Appx C
  service.").
- Other error messages include `Simulation failed - check your input` and
  `'CEZ_IECC2021' is not a valid Energy Code` (with the project's code).
- In both of the first two outcomes, copy the ratings onto the project.

## Reading the ratings

- The report passes the envelope when `performanceRating` is 0 or more. With
  `use_backstop_compliance=True` (90.1-2022), the backstop limit is added to
  the rating first. Unmet mandatory requirements fail the envelope anyway.
- A rating from -5% to 0 doesn't comply but still ends as `SUCCESS`. Below
  -5%, the status is `FAILED` and `energyCreditPerformanceRating` is 0.
- 0 is a real result: shortfalls under 0.5% are rounded to 0.
- For codes based on IECC 2024 and `CEZ_VT2024_IECC2021`, only
  `energyCreditPerformanceRating` is calculated. `performanceRating`,
  `proposedBpf` and `baselineBpf` are 0.

## Envelope U-factors

`start_run_simulation` calls `update_uvalues(project)` before it submits the
project. That calculates the U-factors of the `agWall`, `bgWall`, `roof` and
`floor` assemblies for the project's `location` and writes them onto the
project. You can also call it on its own:

```python
project = client.update_uvalues(project)
```

!!! warning "Missing inputs raise `ValueError`"
    `update_uvalues` and `start_run_simulation` raise `ValueError`, before
    sending anything, for:

    - a wall, roof or floor with no type (`wallType`, `roofType`, `floorType`)
    - a below-grade wall with a `wallHeight` of 0 (the template's value)
    - a slab-on-grade floor with no `insulationPosition` (use `NO_INSULATION`
      for an uninsulated slab)

    Without them the U-factor would be missing or 0, and a 0 would pass
    compliance.

## Polling yourself

`wait_for_simulation_result` is the simple way. To poll yourself, call
`get_simulation_status(session_id)` at most every 5 seconds. It returns
`sessionId`, `status` and `message`. `status` is a `SimulationStatus`:

| Status | Meaning |
|---|---|
| `EVALUATING` | Queued |
| `INITIALIZING`, `GENERATING_BASELINE`, `GENERATING_PROPOSED`, `RUNNING_SIMULATIONS`, `CALCULATING_RESULTS` | Running |
| `SUCCESS` | Finished |
| `FAILED` | Doesn't comply or an error (see [Outcomes](#outcomes)) |

Only `SUCCESS` and `FAILED` are final; treat any other value as running.

Then call `get_simulation_result(session_id)`:

| Key | Meaning |
|---|---|
| `sessionId` | The session ID |
| `performanceRating` | `100 × (baselineBpf − proposedBpf) / baselineBpf`, in %. Positive means the proposed envelope costs less to run |
| `energyCreditPerformanceRating` | The same comparison, against the baseline used for energy credits |
| `proposedBpf` | Annual energy cost of the proposed building ($) |
| `baselineBpf` | Annual energy cost of the baseline building ($) |

The values are `None` until they're saved. After "Compliance check failed",
they're saved a moment after the status, so fetch the result again while
`performanceRating` is `None`.
