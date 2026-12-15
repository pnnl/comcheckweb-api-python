# Simulation Flow Reference

The simulation is the ASHRAE 90.1 Appendix C envelope simulation, for codes
based on 90.1 (2013 to 2022) and on IECC 2024. The baseline and proposed
buildings differ only in the envelope (same HVAC, infiltration and loads), so
lighting, mechanical and renewable inputs don't change the result. For
IECC 2024-based codes only `energyCreditPerformanceRating` is calculated; the
other values are 0. Other IECC codes end as `FAILED`
(`'CEZ_IECC2021' is not a valid Energy Code`, with the project's code).
When to run it (`generate_report` only reads the ratings stored on the
project; it never runs the simulation):

- **Envelope compliance** — `performanceRating`: codes based on 90.1-2013
  (90.1-2013 to 2022 and state codes based on them), `projectType`
  `NEW_CONSTRUCTION` or `ADDITION`, compliance mode not `PRESCRIPTIVE`.
  The report passes the envelope at a rating of 0 or more; while it's
  `None` the envelope is "TBD: Compliance results are out of date".
- **Envelope performance energy credit** —
  `energyCreditPerformanceRating`, worth `max(0, rating * 10)` credits:
  `EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE` (90.1-2022),
  `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC`
  (IECC 2024), `ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE` (Vermont 2024).

Copy both ratings onto the project afterwards. It is asynchronous on the
server side: `start_run_simulation(project)` returns a session ID, and
`wait_for_simulation_result(session_id, timeout=900, interval=5)` waits and
returns the server's result unchanged.

## Outcomes

`FAILED` means two things, so don't read the status alone:

| Outcome | Status and message | `wait_for_simulation_result` |
|---|---|---|
| Finished | `SUCCESS` | Returns the result. Check `performanceRating`: 0 or more passes; -5% to 0 still finishes as `SUCCESS` |
| Doesn't comply | `FAILED`, message exactly `SIMULATION_NOT_COMPLIANT_MESSAGE` ("Compliance check failed") | Returns the result: `performanceRating` below -5%, `energyCreditPerformanceRating` 0 |
| Error | `FAILED`, any other message | Raises `COMCheckSimulationError` |

Compare the whole message: "Compliance check failed. energy code ... is
not supported by this Appx C service." is an error.

## Status values

`get_simulation_status(...)["status"]` is a string. Known values are
enumerated in `comcheck_api.types.SimulationStatus` (a `StrEnum`),
but **the catalog is not exhaustive** — the server may emit values
the SDK doesn't yet enumerate. The status field is typed as `str`
specifically so unknown values pass through without crashing the
polling loop. Only the terminal pair (`SUCCESS` / `FAILED`) is
guaranteed stable; treat anything else as "still in progress."

| Value | Terminal? | Meaning |
|---|---|---|
| `EVALUATING` | no | Queued; set when the session is created, before the simulation starts |
| `INITIALIZING` | no | Validating the project |
| `GENERATING_BASELINE` | no | Building the baseline (code-minimum) model |
| `GENERATING_PROPOSED` | no | Building the proposed (user) model |
| `RUNNING_SIMULATIONS` | no | Energy simulations are executing |
| `CALCULATING_RESULTS` | no | Post-processing performance metrics |
| `SUCCESS` | **yes** | Result is ready; call `get_simulation_result` |
| `FAILED` | **yes** | With `message` "Compliance check failed": the envelope doesn't comply and the result has its rating. Any other message ("Simulation failed - check your input", `'CEZ_IECC2021' is not a valid Energy Code`, ...): an error |
| (any other value) | no | Future / unknown server state — keep polling |

Because `SimulationStatus` is a `StrEnum`, `==` works against both
the enum member and the raw string:
``status == SimulationStatus.SUCCESS`` and
``status == "SUCCESS"`` are equivalent.

## Methods

```python
from comcheck_api import COMcheckClient
client = COMcheckClient(api_key="...")
```

| Method | Returns | Purpose |
|---|---|---|
| `client.start_run_simulation(project, project_id=None)` | `str` (session ID) | Kick off the simulation. Always refreshes the envelope u-values first (via `update_uvalues`). If `project_id` is provided, the project is also saved/updated. |
| `client.wait_for_simulation_result(session_id, timeout=900, interval=5)` | `dict` | Wait for the result; see Outcomes. Raises `COMCheckSimulationError` on an error and `TimeoutError` after `timeout` seconds. Use this instead of polling. |
| `client.update_uvalues(project)` | `ComBuilding` | Send the envelope and `project.location` (required), calculate assembly u-values, and write them back onto the project's `agWall`, `bgWall`, `roof`, and `floor` assemblies (matched by `assemblyType`). Mutates and returns the same project. Called automatically by `start_run_simulation`. |
| `client.get_simulation_status(session_id)` | `dict` | Current status. Fields: `sessionId`, `status` (see the Status values table above), optional `message`. |
| `client.get_simulation_result(session_id)` | `dict` | Final result. Fields: `sessionId`, `performanceRating`, `energyCreditPerformanceRating`, `proposedBpf`, `baselineBpf`. |

### Loading an existing project to simulate

| Method | Returns | Notes |
|---|---|---|
| `client.list_projects()` | `list[dict]` | Each project dict uses **`_id`** (with the underscore), not `id`. |
| `client.get_project(project_id, mode="python")` | `ComBuilding` | Default. Returns a Pydantic model you can pass straight into `start_run_simulation`. |
| `client.get_project(project_id, mode="json")` | `dict` | Returns the raw project JSON instead of a parsed model. |

## Waiting for the result

```python
from comcheck_api import COMCheckSimulationError

session_id = client.start_run_simulation(project)
try:
    result = client.wait_for_simulation_result(session_id)  # checks every 5 s
except COMCheckSimulationError as error:
    raise SystemExit(f"Simulation error: {error}")

# For a 90.1 report, copy the ratings onto the project first
project.performanceRating = result["performanceRating"]
project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
```

If you poll `get_simulation_status` yourself: wait at least 5 seconds between
requests, and after `FAILED` with "Compliance check failed" fetch the result
again while `performanceRating` is `None` (the ratings are saved a moment
after the status).

## Result interpretation

- `performanceRating` is the envelope rating in %:
  `100 * (baselineBpf - proposedBpf) / baselineBpf`. Positive = the
  proposed envelope costs less to run than the baseline. `SUCCESS` doesn't
  mean it complies: a rating between -5% and 0 still ends as `SUCCESS`.
  Shortfalls under 0.5% are given as 0, a real result.
- `proposedBpf` / `baselineBpf` are the annual energy costs ($) of the
  proposed and baseline buildings. The baseline is averaged over four
  orientations when more than a quarter of the vertical glazing faces east
  or west.
- `energyCreditPerformanceRating` is the same comparison against the
  baseline used for energy credits. It isn't calculated (0) when the
  rating is below -5%.

## Don't

- Don't poll faster than every 5 seconds — the backend rate-limits.
- Don't run multiple concurrent simulations from the same API key
  unless you've confirmed your quota allows it.
- Don't drop the `session_id` — there's no recovery without it.
