# Compliance & Reports

## UA path vs. ASHRAE 90.1 Compliance Check

For ASHRAE 90.1-based codes (and state codes derived from them), there are two
distinct compliance checks:

| Check | Method | What it covers |
|---|---|---|
| UA path | `check_UA_compliance` | Envelope trade-off path only — fast, synchronous |
| ASHRAE 90.1 Compliance Check | Envelope simulation (`start_run_simulation`) | Envelope only — asynchronous, takes a few minutes |

Both cover the envelope only. Use `check_UA_compliance` when you only need
to verify the envelope trade-off path. For a 90.1 report on a new
construction or addition (unless the compliance mode is prescriptive), the
envelope result comes from the simulation: run it and copy its ratings onto
the project before calling `generate_report` (see
[When to run the simulation](simulation.md#when-to-run-the-simulation)).

## Check UA path compliance

`check_UA_compliance(project)` evaluates the project's envelope assemblies
against the UA trade-off path and returns the per-category compliance status.

```python
from comcheck_api import COMcheckClient
from comcheck_api.defaults import get_default_project_template

client = COMcheckClient(api_key="your-key")
project = get_default_project_template()

compliance = client.check_UA_compliance(project)
print(compliance)
# {
#   "mandatoryRequirementsMet": ...,
#   "envelopeStatus": {...}, "interiorLightingStatus": {...},
#   "exteriorLightingStatus": {...}, "renewableStatus": {...},
#   "energyCreditStatus": {...},
# }
```

## ASHRAE 90.1 Compliance Check workflow

```python
from comcheck_api import COMcheckClient
from comcheck_api.defaults import get_default_project_template
from comcheck_api.types import EnergyCodeOptions

client = COMcheckClient(api_key="your-key")
project = get_default_project_template()
project.control.code = EnergyCodeOptions.CEZ_90_1_2022
# ... add the envelope assemblies ...

# Step 1: run the envelope simulation
session_id = client.start_run_simulation(project)

# Step 2: wait for the result. It's returned for a project that doesn't
# comply too; COMCheckSimulationError is raised on an error.
result = client.wait_for_simulation_result(session_id)

# Step 3: copy the ratings onto the project for the report
project.performanceRating = result["performanceRating"]
project.energyCreditPerformanceRating = result["energyCreditPerformanceRating"]
report = client.generate_report(project)
```

See [Simulation](simulation.md#outcomes) for the outcomes and result fields.

## Check requirements

`check_requirements(project)` returns the applicable requirements for a
project.

```python
requirements = client.check_requirements(project)
```

## Generate a PDF report

`generate_report(project, ...)` builds a PDF report. The PDF is stored in S3
and the API returns a short-lived **presigned URL** (it expires within a few
minutes), along with the file name.

```python
report = client.generate_report(project)
# {"url": "...", "expires": "in 5 minutes", "fileName": "report...pdf"}
```

This method does **not** open a browser — as a library it returns the
metadata and lets you decide what to do (e.g. `webbrowser.open(report["url"])`).

`generate_report` emits a `UserWarning` when:

- the project has envelope assemblies, its code is IECC-based (except North
  Carolina and Denver IECC 2021), and `envelope.airBarrierComplianceType` is
  unset (`AIR_BARRIER_OPTION_UNKNOWN`). `check_UA_compliance` warns about
  this too. Under IECC 2024 the envelope isn't evaluated without it.
- the code is based on 90.1-2013, the project is a new construction or
  addition (not prescriptive) with envelope assemblies, and
  `performanceRating` is `None`. The report reads the envelope simulation's
  rating and doesn't run the simulation, so the envelope shows "TBD:
  Compliance results are out of date". Run the simulation and copy its
  ratings onto the project first; see
  [When to run the simulation](simulation.md#when-to-run-the-simulation).
- the project claims an envelope performance energy credit
  (`EFF_PACKAGE_ENERGY_CREDIT_ENHANCED_ENVELOPE_PERFORMANCE`,
  `EFF_PACKAGE_ENERGY_CREDIT_IECC2024_ENVELOPE_PERFORMANCE_APPXC` or
  `ENERGY_CREDIT_VT_2024_ENVELOPE_PERFORMANCE`) and
  `energyCreditPerformanceRating` is `None`. The credit is calculated from
  that simulation rating, so it's 0 without it. If the previous warning
  applies too, only that one is emitted.

### Selecting report sections

Toggle which sections appear in the report (all default to `True`):

```python
report = client.generate_report(
    project,
    envelope=True,
    intlighting=True,
    extlighting=False,
    mechanical=True,
)
```

### Backstop compliance

Pass `use_backstop_compliance=True` to evaluate the report using envelope
backstop compliance. The report then includes an additional **Envelope Backstop
Compliance Certificate** page. Defaults to `False`; the flag is sent to the API
as `useBackstopCompliance`.

```python
report = client.generate_report(project, use_backstop_compliance=True)
```

### Downloading the PDF

Pass `download=True` to fetch the PDF from the presigned URL and save it using
the server-provided file name. `download_dir` defaults to your `~/Downloads`
folder:

```python
report = client.generate_report(project, download=True)                     # ~/Downloads
report = client.generate_report(project, download=True, download_dir="./out")
```
