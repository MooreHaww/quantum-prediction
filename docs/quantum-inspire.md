# Quantum Inspire: Tuna-5, Tuna-9 and Tuna-17 as a backup

**Checked: 2026-12-24.** Primary sources only: Quantum Inspire's site, public API and dashboards, QuTech pages, source code on GitHub at a named release, PyPI, and the paper by the people who built the chip.

How to read this file:

- "read 2026-12-24" is the day I read a page that shows no date of its own. Times are UTC.
- **[DERIVED]** = my own reasoning, arithmetic or local check, not stated by a source.
- **[USER REPORT]** = an open issue written by a user in an official repository, not confirmed by Quantum Inspire. It is something to test, not a fact.
- **[UNCONFIRMED]** = I could not confirm it. All of these are collected in the last section.
- Nothing was installed, no Quantum Inspire code was run and nobody logged in. The local checks used only the qiskit 2.6.3 and qiskit-aer 0.18.4 already in the project. Sections 5 and 6 use the project's own 14 circuits.
- "The plugin" is the Python package `qiskit-quantuminspire`. Source links point at release tags: plugin 0.18.7, API client 0.66.0, login tool 4.3.0, OpenSquirrel 0.9.1.

## Summary

**Update, 2026-12-31:** the IBM account asks for a payment card, so the run moved to Tuna-9 after all. What was decided, and what the code does about the problems listed below, is in [decisions.md, section 7](decisions.md#7-the-hardware-run-on-tuna-9). The rest of this file is as it was checked on 2026-12-24, except for corrections that show their own date.

**Don't switch now. Keep IBM as the plan and Tuna-9 as the backup.** The reasons are in [section 8](#8-switch-or-dont).

1. **Only Tuna-9 is running.** Tuna-5 and Tuna-17 were offline at 20:23 and 20:35 today. Tuna-17 is being upgraded, for several weeks to months.
2. **The plugin does not fit the project's `.venv`.** It needs qiskit below 2.4.0; the project pins 2.6.3. Three more pins clash. It needs its own environment. Python 3.12 on Windows is fine.
3. **Saved circuits do not carry over as they are.** qiskit 2.6.3 writes `circuits.qpy` in a format that the older qiskit cannot read, unless it is told to write an older one.
4. **14 circuits do not fit in one job.** The limit is 5 circuits per batch job, so it takes at least 3. 4,096 shots per circuit is allowed.
5. **Calibration numbers exist only on a public web page.** The API and the backend object carry none, so `AerSimulator.from_backend` gives a simulation **without noise**.
6. **No CZ gate error is published for Tuna-9.** The page shows a "Bell-state error" per pair instead: 1.2% to 8.0% today. For the same hour, our 3-qubit prediction moves by about 26 points depending on how that number is read.
7. **The numbers move a lot.** On pair 2-4 the Bell-state error went from 1.5% to 3.8% in 24 hours.
8. **Two open user reports could spoil the run.** One says Tuna-9 runs `Rx` with the wrong sign, without any error message. The other says one unreadable bit can make the plugin fail to read the results. See section 5.
9. **Login tokens are saved as plain text** in `C:\Users\<you>\.quantuminspire\config.json`. The project's `private.py` does not recognise them, and `.gitignore` has no entry for that folder.
10. **The server always compiles.** Circuits that already use native gates and connected pairs should pass unchanged, except that angles are rounded to 5°.
11. **No error correction or readout correction by default,** and the bit order is the same as Qiskit's. **Corrected on 2026-12-31:** that holds for the Tuna chips, but not for the QX emulator ([section 5](#5-running-the-job)).
12. **Our circuits fit, just.** The 3-qubit ones have a two-qubit depth of 40 on Tuna-9, exactly the limit. Bell and 2-qubit Grover would very likely pass. 3-qubit Grover probably would, but only on well-chosen qubits.
13. **Free, for non-commercial use.** Uploaded circuits may be reused and shared by TU Delft.

---

## 1. Software

### Current versions and what they need

| Package | Version, released | Python | Declared requirements | Source |
|---|---|---|---|---|
| qiskit-quantuminspire (the plugin) | 0.18.7, 2026-12-21 | >=3.10,<3.14 | **`qiskit>=2.0.0,<2.4.0`**, `opensquirrel==0.9.1`, `qi-compute-api-client>=0.66.0,<0.67.0`, `pydantic>=2.0.0,<3`, `requests>=2.0.0,<3`, `colorama>=0.4.0,<0.5.0` | [PyPI](https://pypi.org/project/qiskit-quantuminspire/0.18.7/), [pyproject.toml L20-27](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/pyproject.toml#L20-L27) |
| qi-compute-api-client | 0.66.0, 2026-12-16 | >=3.10,<3.14 | `aiohttp==3.14.5`, `aiohttp-retry==2.9.1`, **`pydantic~=2.13.4`** (from 2.13.4, below 2.14), `pydantic-settings>=2.7.1`, **`python-dateutil==2.9.0.post0`**, `requests>=2.32.0`, **`urllib3==2.8.0`** | [PyPI](https://pypi.org/project/qi-compute-api-client/0.66.0/), [pyproject.toml L18-26](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/pyproject.toml#L18-L26) |
| opensquirrel (compiler) | 0.9.1, 2026-07-30 | >=3.10 | `libqasm==1.2.1`, `networkx>=3.4.2`, `numpy>=2.2.6`, `scipy>=1.15.3` | [PyPI](https://pypi.org/project/opensquirrel/0.9.1/) |
| libqasm (parser) | 1.2.1, 2025-07-28 | not stated | `numpy` | [PyPI](https://pypi.org/project/libqasm/1.2.1/) |
| quantuminspire (login tool `qi`) | 4.3.0, 2026-12-18 | >=3.10,<3.14 | `oauthlib>=3.2.2`, `pydantic>=2.10.6`, `pydantic-settings>=2.7.1`, `pyjwt>=2.10.1`, `qi-compute-api-client>=0.66.0`, `requests>=2.32.3`, `typer[all]>=0.15.1` | [PyPI](https://pypi.org/project/quantuminspire/4.3.0/) |

- The plugin does not pull in the login tool. The tool's README recommends installing it with `pipx`, which keeps it in its own environment ([README L12-15](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/README.md#L12-L15)).
- OpenSquirrel 1.0.0 is out since 2026-12-03, but the plugin pins 0.9.1 ([PyPI opensquirrel 1.0.0](https://pypi.org/project/opensquirrel/1.0.0/)).

### Clashes with `requirements-lock.txt`

| Pin in the project | What the plugin or its API client needs | Clash |
|---|---|---|
| qiskit 2.6.3 | below 2.4.0 | **yes** |
| pydantic 2.14.4 (and pydantic_core 2.50.5) | 2.13.4 or later, below 2.14 | **yes** |
| python-dateutil 3.0.0 | exactly 2.9.0.post0 | **yes** |
| urllib3 2.8.1 | exactly 2.8.0 | **yes** |

- No clash: colorama 0.4.6, requests 2.34.2, numpy 2.5.5, scipy 1.18.1, PyJWT 2.15.1.
- Installing the plugin into `.venv` would make pip replace those four with older versions [DERIVED].
- A separate environment with qiskit 2.3.1 can also hold qiskit-aer 0.18.4 (`qiskit<3,>=1.1.0`) and qiskit-ibm-runtime 0.53.0 (`qiskit<3,>=2.3.0`, `pydantic>=2.13.0`, `urllib3>=2.4.0`, `python-dateutil>=2.9.0`), judging by their metadata. Two more pins must then go down: ibm-platform-services to 0.77.1 or older and ibm-cloud-sdk-core to 3.28.0 or older, because the pinned ones lead to python-dateutil 3.0 [DERIVED] ([PyPI qiskit-aer 0.18.4](https://pypi.org/project/qiskit-aer/0.18.4/), [PyPI qiskit-ibm-runtime 0.53.0](https://pypi.org/project/qiskit-ibm-runtime/0.53.0/), [PyPI ibm-cloud-sdk-core 3.28.0](https://pypi.org/project/ibm-cloud-sdk-core/3.28.0/), [PyPI ibm-platform-services 0.77.1](https://pypi.org/project/ibm-platform-services/0.77.1/)).
- **Circuit files:** qiskit 2.6.3 writes QPY format 18 by default ([common.py L26](https://github.com/Qiskit/qiskit/blob/2.6.3/qiskit/qpy/common.py#L26)). qiskit 2.3.1 reads up to 17 ([common.py L26](https://github.com/Qiskit/qiskit/blob/2.3.1/qiskit/qpy/common.py#L26)) and refuses anything newer ([interface.py L337-341](https://github.com/Qiskit/qiskit/blob/2.3.1/qiskit/qpy/interface.py#L337-L341)). `qpy.dump(..., version=17)` writes the older format.

### Windows and Python 3.12

Everything has a wheel for 64-bit Windows on Python 3.12. Compiled packages: libqasm 1.2.1, aiohttp 3.14.5, pydantic-core 2.46.5 (needed by pydantic 2.13.5), multidict 7.3.0, yarl 1.25.1, frozenlist 1.8.0 and propcache 0.5.4, each with a `cp312-cp312-win_amd64` file. The plugin, the API client, OpenSquirrel and the login tool are pure Python. ([libqasm files](https://pypi.org/project/libqasm/1.2.1/#files), [aiohttp files](https://pypi.org/project/aiohttp/3.14.5/#files), [pydantic-core files](https://pypi.org/project/pydantic-core/2.46.5/#files), read 2026-12-24)

### What their own tests cover

- **qiskit 2.3.1 only.** That is the version in the plugin's lock file ([poetry.lock L3322-3323](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/poetry.lock#L3322-L3323)).
- The unit tests list Python 3.10 to 3.13 on Ubuntu, macOS and Windows, and all passed on 2026-12-21 ([test run](https://github.com/QuTech-Delft/qiskit-quantuminspire/actions/runs/50739475206)). But the workflow passes a fixed input, default 3.11, to the setup step instead of the listed version, so every job seems to run Python 3.11 [DERIVED] ([poetry-tests.yaml L4-7, L41-64](https://github.com/QuTech-Delft/github-actions/blob/b3f5887739276a8a45dda7cc1eabe868e187a0a5/.github/workflows/poetry-tests.yaml#L41-L64)).
- The end-to-end tests use a stub and the emulator, never a Tuna chip (same file, L65-87).

### What the plugin imports from qiskit

`qiskit`: `QuantumCircuit`, `transpile`, `qpy` · `qiskit.circuit`: `QuantumCircuit`, `Instruction`, `CircuitInstruction` · `qiskit.providers`: `BackendV2`, `JobV1` · `qiskit.providers.backend`: `BackendV2` · `qiskit.providers.options`: `Options` · `qiskit.providers.jobstatus`: `JobStatus` · `qiskit.transpiler`: `CouplingMap`, `Target` · `qiskit.result.models`: `ExperimentResult`, `ExperimentResultData` · `qiskit.result.result`: `Result`

All of them exist in the installed 2.6.3, and the calls the plugin makes with them still work there when I made the same calls with stand-in data [DERIVED]. So I found no reason in the code for the cap. It is still unsupported, and pip will refuse it.

### Which Qiskit interface it offers

- A `BackendV2` with `run()` that returns a job object ([qi_backend.py L136-181](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_backend.py#L136-L181)).
- No Sampler or Estimator of its own. A comment says one option exists so that Qiskit's `BackendEstimatorV2` can wrap it ([qi_backend.py L110-112](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_backend.py#L110-L112)).

### Open issues worth knowing (checked 2026-12-24)

- I found no open plugin issue about Qiskit 2.4 or later. The range was last raised to "below 2.4" on 2026-05-29 ([PR 352](https://github.com/QuTech-Delft/qiskit-quantuminspire/pull/352)).
- The Qiskit ecosystem team warned that the `quantuminspire` package failed their Qiskit 2 check, and asked why its range is capped. No answer from the maintainers is shown ([quantuminspire issue 497](https://github.com/QuTech-Delft/quantuminspire/issues/497)).
- Issues [395](https://github.com/QuTech-Delft/qiskit-quantuminspire/issues/395) and [376](https://github.com/QuTech-Delft/qiskit-quantuminspire/issues/376) affect results. See section 5.

---

## 2. Chips

### Status today

| | Tuna-5 | Tuna-9 | Tuna-17 |
|---|---|---|---|
| Public API, 20:23 | offline | benchmarking | offline |
| Public API, 20:35 | offline | **executing jobs** | offline |
| What the dashboard says | On a test system since 2026-05-28, for selected users; may open as a backup | Online since 2026-12-02 | Offline for an upgrade since 2026-12-04, several weeks to months |
| Open to everyone | not at the moment | yes | yes, when online |
| Qubits | 5 | 9 | 17 |

Sources: [public API, `/backend_types/`](https://api.quantum-inspire.com/backend_types/), dashboards for [Tuna-5](https://dashboard.quantum-inspire.com/tuna-5) (edited 2026-07-24), [Tuna-9](https://dashboard.quantum-inspire.com/tuna-9) (edited 2026-12-22) and [Tuna-17](https://dashboard.quantum-inspire.com/tuna-17) (edited 2026-12-04). Every registered user gets the chips that are open ([Chip overview, read 2026-12-24](https://www.quantum-inspire.com/backends/)).

- **Old pages:** the FAQ still speaks of two chips ([FAQ, read 2026-12-24](https://www.quantum-inspire.com/faq/)), and some knowledge base pages describe Starmon-5, Starmon-7 and Spin-2+, which are discontinued ([Transmons, read 2026-12-24](https://www.quantum-inspire.com/backends/transmons/)). The API and dashboards are newer.
- QuTech says Tuna-17 is free and open to everyone worldwide, without usage caps ([QuTech, 2026-07-07](https://qutech.nl/2026/07/07/quantum-inspire-adds-new-open-architecture-quantum-processor-tuna-17/)).

### Connected qubit pairs

Each pair works in both directions ([public API, `topology`, read 2026-12-24](https://api.quantum-inspire.com/backend_types/)).

| Chip | Pairs |
|---|---|
| Tuna-5 (4) | 0-2, 1-2, 2-3, 2-4 |
| Tuna-9 (12) | 0-1, 0-2, 1-3, 1-4, 2-4, 2-5, 3-6, 4-6, 4-7, 5-7, 6-8, 7-8 |
| Tuna-17 (24) | 0-1, 0-2, 1-4, 2-4, 2-5, 3-5, 3-6, 4-7, 4-8, 5-8, 5-9, 6-9, 7-10, 7-11, 8-11, 8-12, 9-12, 10-13, 11-13, 11-14, 12-14, 12-15, 14-16, 15-16 |

**No chip has a triangle** of three connected qubits [DERIVED].

### Gates and timings

- **Native:** `Rx`, `Ry`, `Rz`, `X90`, `Y90`, `mX90`, `mY90`, `X`, `Y`, `Z`, `I`, `S`, `Sdag`, `T`, `Tdag`, `CZ`, `init`, `measure`, `reset`. CZ is the only native two-qubit gate.
- **Allowed but broken down by the server:** `H`, `Rn`, `CNOT`, `CR`, `CRk`, `SWAP`. **Not allowed:** `Toffoli`.
- **Angles are rounded** to the nearest multiple of π/36 (5°).

Source for these three: [Tuna operational specifics, read 2026-12-24](https://www.quantum-inspire.com/kbase/tuna-operational-specifics/).

- **Durations on Tuna-9:** x and y rotations 20 ns, z rotations 4 ns, CZ 60 ns, readout 800 ns, initialisation or reset 200 µs ([Tuna-9 dashboard, edited 2026-12-22](https://dashboard.quantum-inspire.com/tuna-9)).

### Tuna-9 error rates

Read from the [public Tuna-9 dashboard](https://dashboard.quantum-inspire.com/tuna-9) on 2026-12-24 at 20:25, and for the same time a day earlier (2026-12-23, 20:38). The values are per qubit or per pair. The page does not say when each one was measured; the charts change after each benchmarking block.

| Qubit | One-qubit gate error % | a day earlier | Readout error % | a day earlier | Initialisation error % | T1 µs | T2 Ramsey µs | T2 echo µs |
|---|---|---|---|---|---|---|---|---|
| 0 | 0.076 | 0.104 | 2.23 | 4.45 | 0.18 | 18.8 | 4.1 | 9.9 |
| 1 | 0.097 | 0.279 | 1.44 | 2.18 | 0.20 | 13.5 | 13.3 | 18.1 |
| 2 | 0.069 | 0.064 | 1.04 | 1.13 | 0.13 | 22.8 | 25.7 | 43.7 |
| 3 | 0.085 | 0.097 | 1.30 | 1.29 | 0.05 | 17.0 | 14.5 | 28.2 |
| 4 | 0.320 | 0.169 | 5.97 | 2.38 | 0.35 | 8.2 | 3.7 | 7.5 |
| 5 | 0.035 | 0.049 | 1.71 | 1.70 | 0.02 | 28.0 | 17.6 | 44.5 |
| 6 | 0.104 | 0.083 | 2.26 | 2.11 | 0.24 | 22.0 | 6.6 | 13.9 |
| 7 | 1.257 | 0.806 | 6.24 | 6.57 | 0.07 | 5.0 | 6.7 | 5.2 |
| 8 | 0.060 | 0.066 | 3.85 | 1.65 | 0.04 | 23.6 | 16.6 | 49.7 |

| Pair | Bell-state error % | a day earlier | | Pair | Bell-state error % | a day earlier |
|---|---|---|---|---|---|---|
| 0-1 | 1.53 | 1.76 | | 3-6 | 3.45 | 2.00 |
| 0-2 | 3.20 | 4.35 | | 4-6 | 3.46 | 2.00 |
| 1-3 | 2.28 | 2.66 | | 4-7 | 7.96 | 9.74 |
| 1-4 | 4.84 | 3.01 | | 5-7 | 5.89 | 5.20 |
| 2-4 | 3.82 | 1.51 | | 6-8 | 2.37 | 2.82 |
| 2-5 | 1.23 | 2.39 | | 7-8 | 7.92 | 6.28 |

- **Medians today [DERIVED]:** one-qubit gate 0.085%, readout 2.23%, Bell-state 3.46% (2.74% a day earlier).
- **Qubit 7 is a known bad one.** Since 2026-12-21 the page warns that a defect in the chip (a two-level system) worsens its coherence, readout and gates.
- **The best qubits change from day to day.** Adding up Bell-state errors, the best line of three was 2-4-6 yesterday and is 0-1-3 today [DERIVED].
- **"Bell-state error" is not a CZ error.** The dashboard does not define it. The lab's own benchmarking notebook measures it by preparing a Bell state, reconstructing it with two-qubit tomography, and correcting for readout errors ([notebook 1.0, section 5.2](https://github.com/DiCarloLab-Delft/QuantumInspireUtilities/blob/f7597ab08af59184d20c4952b73a0232a77a6e7f/qi_utilities/notebook_guides/1.0_device_benchmarking.ipynb)). If the dashboard does the same, the number also holds the one-qubit gate and preparation errors.
- **How the two compare:** Tuna-17 has both, the lab's CZ errors (file below) and the dashboard's Bell-state errors from 10 November to 1 December 2026. Over its 24 pairs, the CZ error was typically about 35% of the Bell-state error, but anywhere from 12% to 140% [DERIVED]. So for Tuna-9 it is only a rough guide.

### Tuna-5 and Tuna-17 error rates (not current)

| | Tuna-5 | Tuna-17 |
|---|---|---|
| Source | Paper by the builders, 2025-03-17, about this same chip | The DiCarlo lab's own simulator settings, updated 2026-11-24 |
| CZ error | 0.49 ± 0.33, 0.61 ± 0.10, 0.72 ± 0.05, 0.88 ± 0.07% | per pair 0.64% to 2.85%, median 1.36% [DERIVED] |
| One-qubit gate error | 0.023% to 0.080% | median 0.062% [DERIVED] |
| Readout error | not in the tables I read | median 2.9% [DERIVED] |
| T1 | 31.5 to 81.4 µs | median 22.5 µs [DERIVED] |
| Link | [arXiv 2503.13225v1, tables S1 and S2](https://arxiv.org/abs/2503.13225v1) | [backend_parameters.json at commit f7597ab](https://github.com/DiCarloLab-Delft/QuantumInspireUtilities/blob/f7597ab08af59184d20c4952b73a0232a77a6e7f/qi_utilities/device_simulation/backend_parameters.json) |

The paper calls the centre qubit Q0; the platform calls it Q2. The Tuna-17 file does not say when its values were measured. The dashboards of both chips show no data now.

### Limits

| | Value | Source |
|---|---|---|
| Shots, default and maximum | 8,192 and 131,072. No minimum found | [public API, read 2026-12-24](https://api.quantum-inspire.com/backend_types/) |
| **Circuits per batch job** | **5** | same, `max_jobs_per_batch_job` |
| Batch jobs in the queue, per user and chip | 5 | same, `batchjobs_per_queue_limit` |
| Run time per job | 300 s | same, `job_execution_time_limit` |
| Measurements per qubit per job, Tuna-9 | 500,000 | [Tuna-9 dashboard](https://dashboard.quantum-inspire.com/tuna-9) |
| Circuit length | A limit exists and the job is refused, but no number is given | [Hardware backends, read 2026-12-24](https://www.quantum-inspire.com/kbase/hardware-backends/) |

- 4,096 shots take about 0.8 s on Tuna-9, nearly all of it the 200 µs reset before each shot [DERIVED].
- **Conflict:** the Tuna-5 dashboard says 16,384 shots at most; the API says 131,072 for the same chip.

### Queue, opening hours and holidays

- **Queue:** the number of waiting jobs and the waiting time need a login (`GET /backend_types/{id}/queue`, or `qi backends queue 6` for Tuna-9) ([cli.py L458-467](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/cli.py#L458-L467)). Without a login I got error 403. The public page shows only the status.
- **Typical time:** 30 to 90 s per job plus the queue; tuning can add anything from seconds to 30 minutes ([FAQ, read 2026-12-24](https://www.quantum-inspire.com/faq/)).
- **Tuna-9 today:** over the last 6 hours it ran jobs almost all the time, with a benchmarking block of about 12 minutes roughly every 72 minutes [DERIVED from the dashboard]. There is also one longer calibration a day since 2026-12-04, at a time the page does not give.
- **Hours:** I found no opening hours and no Christmas notice on the home page, FAQ, release notes, dashboards or QuTech news. Jobs sent during maintenance can fail ([Release notes, read 2026-12-24](https://www.quantum-inspire.com/release-notes/)). The terms say interruptions can come unannounced ([Terms, 2025-02-06](https://www.quantum-inspire.com/terms-and-conditions/)).

### Price and account

- **Free.** There is one account type, and it includes the real chips ([Managing your account, read 2026-12-24](https://www.quantum-inspire.com/kbase/managing-your-account/)).
- **Non-commercial use only.** Whatever you upload may be reused and passed on by TU Delft, also after the account is closed ([Terms, 2025-02-06](https://www.quantum-inspire.com/terms-and-conditions/)).
- **To sign up:** full name and email address, or one of the offered login providers. The confirmation email can take up to about ten minutes ([FAQ, read 2026-12-24](https://www.quantum-inspire.com/faq/)).
- **Conflict on how fast it is:** the chip page promises immediate access ([Chip overview, read 2026-12-24](https://www.quantum-inspire.com/backends/)); the terms of 2025-02-06 say a person approves each account. The first is probably newer, but neither says so.

---

## 3. Login and secrets

### How login works

1. `qi login` prints a link to `auth.quantum-inspire.com/activate` with a code, and opens the browser. `--no-browser` only prints it ([README L58-85](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/README.md#L58-L85)).
2. You approve in the browser. The tool waits, then saves the tokens ([auth_manager.py L71-113](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/managers/auth_manager.py#L71-L113)).
3. `qi logout` cancels the refresh token on the server and removes the tokens from the file ([auth_manager.py L50-69](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/managers/auth_manager.py#L50-L69)).

### What is stored, and where

- **File:** `C:\Users\<you>\.quantuminspire\config.json`, **plain text**. The plugin reads the same file ([settings.py L28-33](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/qi2_shared/settings.py#L28-L33), [SDK page, read 2026-12-24](https://www.quantum-inspire.com/kbase/software-development-kit/)).
- **Contents:** server addresses, client ID, access token, refresh token, their lifetimes, and your team member ID ([settings.py L62-94](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/qi2_shared/settings.py#L62-L94)). The login also asks for profile and email, and unknown fields are kept, so an ID token with your name and email may be stored too [DERIVED].
- **Protection:** the code sets owner-only permissions ([settings.py L42-59](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/qi2_shared/settings.py#L42-L59)). On Windows, Python can only set the read-only flag that way ([Python 3.12 docs](https://docs.python.org/3.12/library/os.html#os.chmod)), so there the step protects nothing [DERIVED]. An open issue says the file is readable by other users; the maintainers put it on their list on 2026-11-24 ([issue 238](https://github.com/QuTech-Delft/quantuminspire/issues/238)).
- **Token lifetime:** set by the server and not published. The client renews the access token by itself and rewrites the file ([authentication.py L50-64](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/qi2_shared/authentication.py#L50-L64)). A login that is not used for a long time stops working ([README L119](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/README.md#L119)).

### What the tokens look like

- **Access token:** a JWT, three parts joined by dots, starting with `eyJ`. The tool decodes it as one ([auth_manager.py L248-249](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/managers/auth_manager.py#L248-L249)).
- **Refresh token:** format unknown [UNCONFIRMED].
- **`private.py` misses them.** A made-up JWT was not caught [DERIVED].

### Environment variables and the current folder

- The plugin reads one variable, `QI2_DEV_HOST`, which changes the server ([settings.py L105-113](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/qi2_shared/settings.py#L105-L113)). The `qi` tool also accepts other settings with the prefix `QI2_`. `.env` files are not read ([base_settings.py L57-64, L91-116](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/settings/base_settings.py#L57-L116)).
- `qi projects init` creates a second `.quantuminspire/config.json` **in the current folder**, with project names, file paths and job IDs but no tokens ([models.py L20-33](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/settings/models.py#L20-L33)). The plugin does not need it.
- The project's `.gitignore` does not cover `.quantuminspire/` [DERIVED, checked with `git check-ignore`].

### Can tokens or personal data show up elsewhere?

| Place | What can appear |
|---|---|
| Job and result objects of the plugin | Batch job ID, chip name, circuit names, counts, error text. No email, no token ([qi_jobs.py L144-153](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L144-L153)) |
| Raw API objects | A numeric user ID on a batch job ([batch_job.py L35](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/compute_api_client/models/batch_job.py#L35)) |
| API error messages | The server's reply and its headers, not your token ([exceptions.py L164-176](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/compute_api_client/exceptions.py#L164-L176)) |
| `qi login` output | Your team member ID ([auth_manager.py L113](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/quantuminspire/managers/auth_manager.py#L113)) |
| A crash of the `qi` tool | With Typer 0.15.1, the oldest version allowed, crash reports print local variables, which can include tokens ([main.py L154](https://github.com/fastapi/typer/blob/0.15.1/typer/main.py#L154)). The current 0.29.5 has this off by default ([main.py L469-490](https://github.com/fastapi/typer/blob/0.29.5/typer/main.py#L469-L490)) |
| Printing the settings object | The full tokens [DERIVED] |

---

## 4. Data for a prediction

### Where calibration data can be read

| Source | Errors per qubit or pair? | Login? |
|---|---|---|
| [Public dashboard](https://dashboard.quantum-inspire.com/tuna-9) | **Yes**, for Tuna-9 | no |
| Public API | No. No published address returns calibration data ([API docs, read 2026-12-24](https://api.quantum-inspire.com/docs)) | no |
| The plugin's backend object | **No.** Its Target is built from gate names, number of qubits and connections only ([qi_backend.py L83-92](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_backend.py#L83-L92)) | yes |

- **Fresh:** the numbers change after each benchmarking block, roughly every 72 minutes today [DERIVED].
- **Dated:** only loosely. The charts have a time axis, and the [direct dashboard address](https://monitoring.qutech.support/public-dashboards/9442d29aaa594366a15c97e36da35bab?from=now-24h&to=now) accepts an earlier time range, but no value carries its own measuring time.
- **By hand:** the page draws charts and has no download button that I could see. I read the exact numbers from the data the page itself loads.

### Would `AerSimulator.from_backend` work?

**It runs, but without noise [DERIVED].** I rebuilt the plugin's Target from the public API record and passed it to the installed Aer 0.18.4, for all three chips:

- no error raised, and the noise model came back empty;
- Aer warns that the backend has no qubit properties, so there is no T1 or T2 noise.

The reason is in the source: Aer takes errors only from the Target's gate and measurement properties ([models.py L64-79, L249-257](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/noise/device/models.py#L64-L79)), and here they are all empty.

### Is there an official noise model or noisy emulator?

- **For Tuna-17, yes.** The DiCarlo lab, which built the chip, publishes `qi-utilities` 0.4.1 (2026-12-02) with a `NoisySimulator` ([PyPI](https://pypi.org/project/qi-utilities/0.4.1/)). It knows only Tuna-17 and the retired Starmon-7. It covers gate, idling and readout errors, but not leakage or crosstalk ([noise_modelling.py L39-54](https://github.com/DiCarloLab-Delft/QuantumInspireUtilities/blob/f7597ab08af59184d20c4952b73a0232a77a6e7f/qi_utilities/device_simulation/noise_modelling.py#L39-L54)).
- **For Tuna-9 and Tuna-5, none found.**
- The platform's own QX emulator is a plain state-vector simulator, and its page does not mention noise ([Emulators, read 2026-12-24](https://www.quantum-inspire.com/kbase/emulator-backends/)).

### What a hand-made noise model for Tuna-9 would have and lack [DERIVED]

- **Available:** one-qubit gate error, readout error, T1, T2 and gate durations.
- **Missing:** the CZ error, which would have to be estimated from the Bell-state error, and the split of readout error into 0-read-as-1 and 1-read-as-0. Section 6 shows what the missing CZ error does to our prediction.

---

## 5. Running the job

### Direct answers

| Question | Answer | Source |
|---|---|---|
| Several circuits in one job? | Yes. `run([...])` makes one batch job with one job per circuit | [qi_jobs.py L198-244](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L198-L244) |
| All 14 at once? | **No.** More than 5 raises `ValueError` before anything is sent. 14 circuits need at least 3 batch jobs, which fits the limit of 5 in the queue [DERIVED] | [qi_jobs.py L246-257](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L246-L257) |
| 4,096 shots per circuit? | Yes. All circuits in one `run()` get the same number | [qi_jobs.py L228-234](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L228-L234) |
| Gates the plugin accepts for Tuna | `cz`, `h`, `id`, `rx`, `ry`, `rz`, `s`, `sdg`, `t`, `tdg`, `x`, `y`, `z`, `delay`, `reset`, `measure`, `barrier` [DERIVED]. **`sx` is refused** | [instruction_mapping.py L1-23](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/mapping/instruction_mapping.py#L1-L23) |
| Circuit width | Must equal the number of qubits on the chip | [Executing, read 2026-12-24](https://www.quantum-inspire.com/kbase/executing-your-algorithm/) |
| Correction or mitigation by default? | No. Results are not normalised | [FAQ, read 2026-12-24](https://www.quantum-inspire.com/faq/) |
| Bit order | Same as Qiskit: bit 0 is the rightmost. **Corrected on 2026-12-31:** only on the Tuna chips. The QX emulator puts qubit 0 there and ignores the bits a circuit assigns, see [decisions.md](decisions.md#how-an-answer-is-read) | [Bit register, read 2026-12-24](https://www.quantum-inspire.com/kbase/binary-register/), [Tuna result format, read 2026-12-31](https://www.quantum-inspire.com/kbase/tuna-operational-specifics/), [QX source](https://github.com/QuTech-Delft/qx-simulator/blob/0.11.0/include/qx/quantum_state.hpp#L78-L79) |
| Job ID | Whole numbers: `job.batch_job_id`, plus one ID per circuit. Qiskit's usual `job.job_id()` stays empty [DERIVED] | [qi_jobs.py L91-95, L235, L244](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L91-L95) |
| Fetch later from a new process? | Yes. Save with `job.serialize(path)`, load with `QIJob.deserialize(provider, path)` | [qi_jobs.py L412-463](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L412-L463) |
| Waiting for results | `result()` gives up after 60 s unless you pass a longer `timeout` | [qi_jobs.py L465-473](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L465-L473) |
| Start time recorded? | **No start time.** The API gives created, queued and finished times, a reserved time for the batch, and the run time in seconds. The plugin's Qiskit result drops them all | [job.py L33-39](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/compute_api_client/models/job.py#L33-L39), [batch_job.py L33-40](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/compute_api_client/models/batch_job.py#L33-L40), [result.py L31-33](https://github.com/QuTech-Delft/compute-api-client/blob/0.66.0/compute_api_client/models/result.py#L31-L33) |
| One circuit fails? | The others keep their results. The failed one gets empty counts, a warning, and a message in `result.system_messages` | [qi_jobs.py L109-153](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L109-L153) |
| How long are results kept? | Not stated anywhere I looked [UNCONFIRMED] | |

If the connection drops while a batch is being sent, `batch_job_id` is still empty, because it is set only after the last step ([qi_jobs.py L242-244](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L242-L244)). The batch can then exist on the server without an ID on your side [DERIVED].

### Can the server change our circuits?

**It always compiles, and the plugin has no switch for it.** The plugin always sends "no stage compiled yet" ([qi_jobs.py L288-295](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L288-L295)), and the site says every run is compiled ([Executing, read 2026-12-24](https://www.quantum-inspire.com/kbase/executing-your-algorithm/)). **Conflict:** another page says stages can be skipped through the plugin ([OpenSquirrel page, read 2026-12-24](https://www.quantum-inspire.com/kbase/opensquirrel/)). I found no such option in the 0.18.7 source.

For Tuna chips the API lists only two steps, both of which break down gates: one for SWAP, one for controlled gates. Mapping, routing and optimisation are empty ([public API, `default_compiler_config`](https://api.quantum-inspire.com/backend_types/)).

- **Unchanged:** one-qubit gates and CZ ([cz_decomposer.py L25-33](https://github.com/QuTech-Delft/OpenSquirrel/blob/0.9.1/opensquirrel/passes/decomposer/cz_decomposer.py#L25-L33), and the compiler's own test that CZ stays CZ: [test_cz_decomposer.py L28-32](https://github.com/QuTech-Delft/OpenSquirrel/blob/0.9.1/tests/passes/decomposer/test_cz_decomposer.py#L28-L32)).
- **Changed:** `H` is broken down, angles are rounded to 5°, and gates are placed as late as possible in time ([Tuna operational specifics, read 2026-12-24](https://www.quantum-inspire.com/kbase/tuna-operational-specifics/)).
- **Effect of the rounding on our circuits:** none. All their angles are already multiples of 5° [DERIVED].
- **To see the result without running it:** `qi files compile --file <file> --backend-type-id 6`, after login ([README L423-433](https://github.com/QuTech-Delft/quantuminspire/blob/4.3.0/README.md#L423-L433)).

### Report 1: `Rx` may run with the wrong sign [USER REPORT]

- **What is reported:** on Tuna-17 `Rx(θ)` behaves like `Rx(-θ)`, with no error message; a second user saw the same on all nine qubits of Tuna-9 on 2026-12-09. In the first report, two-qubit Grover circuits with `Rx` returned the opposite of the marked state, while those without it were right 91% to 96% of the time. Quantum Inspire has not answered ([issue 395, opened 2026-09-20](https://github.com/QuTech-Delft/qiskit-quantuminspire/issues/395)).
- **What it would do to our circuits [DERIVED]:** with the plugin's full gate list, 11 of the 14 contain `rx`. On Tuna-9, all eight 3-qubit circuits would then find the marked item only 3% to 14% of the time instead of 94.5%, and nothing would show an error.
- **How to avoid it [DERIVED]:** leave `rx` out of the allowed gates and keep `h`. The depth stays the same. With neither, the transpiler fails. The lab's own [getting-started notebook](https://github.com/DiCarloLab-Delft/QuantumInspireUtilities/blob/f7597ab08af59184d20c4952b73a0232a77a6e7f/qi_utilities/notebook_guides/0.0_getting_started_tuna_devices.ipynb) suggests a gate list that includes `rx`.
- Without `rx`, our 14 circuits give the right counts even if it is the z rotations that run backwards. The reports cannot tell which it is [DERIVED].

### Report 2: results that cannot be read [USER REPORT]

- **What is reported:** a Tuna-9 job finished, but one result came back as `0-1` instead of zeros and ones, and the plugin stopped with a `ValueError` for the whole job. The user suspects a bad qubit. No reply yet ([issue 376, 2026-07-21](https://github.com/QuTech-Delft/qiskit-quantuminspire/issues/376)).
- **Still possible today:** version 0.18.7 converts every result key without a check ([qi_jobs.py L162-163](https://github.com/QuTech-Delft/qiskit-quantuminspire/blob/0.18.7/qiskit_quantuminspire/qi_jobs.py#L162-L163)).
- **Conflict:** the knowledge base says a measured bit is always 0 or 1 ([Bit register, read 2026-12-24](https://www.quantum-inspire.com/kbase/binary-register/)).
- The data would not be lost: it stays on the server and can be read through the API client instead of the plugin [DERIVED].

---

## 6. Our 14 circuits on these chips

Everything in this section is **[DERIVED]**: offline checks with the project's own circuits, its `transpile_for` without `rx`, its pass rules, and the official chip layouts. The simulation was a one-off script that is not in the repo.

### Depth

| 3-qubit Grover on | Two-qubit gates | Two-qubit depth (limit 40) |
|---|---|---|
| Tuna-9 or Tuna-17 | 41 | **40** |
| Tuna-5 | 39 | 39 |
| Three connected qubits in a row, picked by hand | 39 | 39 |
| IBM snapshots, for comparison | 39 | 39 |

- Bell needs 1 two-qubit gate and 2-qubit Grover needs 2, as on IBM.
- All 14 circuits pass the project's own checks, but 40 is exactly the limit. With 20 other transpiler seeds, the depth went over it 4 times on Tuna-9 and 3 times on Tuna-17. qiskit 2.3.1 may also give other circuits than 2.6.3.

### Likely results on Tuna-9

I simulated the circuits with the dashboard's T1, T2 echo, one-qubit, readout and preparation errors and gate times, for 62 moments spread over the last 14 days. The CZ error is unknown, so there are three readings of it. The numbers are for the three best qubits at each moment, chosen by simulation.

| CZ error taken as | 3-qubit average now (20:45) | Over 14 days: lowest, median, highest | 3-qubit test passes |
|---|---|---|---|
| the full Bell-state error | 36% | 23%, 37%, 57% | 21 of 62 |
| 35% of it, as is typical on Tuna-17 | 55% | 40%, 55%, 66% | 60 of 62 |
| nothing beyond T1 and T2 | 65% | 53%, 62%, 68% | 62 of 62 |

- **Bell and 2-qubit Grover passed at all 62 moments**, in all three readings.
- **The qubits matter.** The backend object has no error data, so our code would take qubits 0, 1, 2 and 4 every time. In the middle reading that passes only 38 of 62 times.
- **For comparison:** the IBM snapshots give 86% (`ibm_kingston`) and 83% (`ibm_fez`).
- **Real results may be worse.** The simulation leaves out crosstalk, leakage and systematic gate errors. With the shorter Ramsey T2, today's three numbers drop by another 4 to 10 points.
- **How I checked it:** without noise it equals theory, and with a 2% CZ error it matches Aer within 0.1 points.

### Could we still predict within our tolerances?

| | Gap between the three readings, same hour | Same qubits 1.5 hours later: moved by more than the tolerance |
|---|---|---|
| Bell sum (tolerance 0.10) | median 0.02, never over 0.10 | 12 of 62 times |
| 2-qubit average (5 points) | median 1.7 points, never over 5 | 7 of 62 times |
| **3-qubit average (5 points)** | **median 26 points, at least 10** | **31 of 62 times** |

So the Bell and 2-qubit predictions would usually hold. The 3-qubit one would mostly be a guess about the CZ error.

### Tuna-17, if it comes back

For Tuna-17 the lab gives CZ errors, so nothing has to be guessed. With its November numbers, the best three qubits give 51% (pass), a typical three 37% (miss), and the qubits our code would take 35% (miss).

---

## 7. What a switch would change

### Files

| File | Why |
|---|---|
| `requirements.txt`, `requirements-lock.txt` | A separate environment with the plugin and older versions of at least six packages (section 1) |
| `hardware.py` | The plugin has no Sampler. `simulate` would run **without noise and without an error**, and the result would pass our rules, so it needs a hand-made noise model. Also: leave out `rx`, pick the qubits, read another result format |
| `prediction.py` | `calibration` stops with an error, because the backend object has no error data. `choose_backend` would have to choose qubits instead of a machine. `circuits.qpy` needs an older format if another qiskit reads it |
| `job.py` | Login, plan and free-time checks, sending, recovery steps, job status and fetching are all IBM's. Three jobs also mean a new case: only some of them were sent |
| `run.py`, `report.py` | Machine names, rehearsal snapshots, usage time, and the headline that says IBM |
| `private.py`, `.gitignore` | Recognise tokens that start with `eyJ`, and ignore `.quantuminspire/` |
| `conftest.py` | Block the Quantum Inspire login in tests too |
| 7 of the 10 test files | All except `test_circuits.py`, `test_ideal.py` and `test_rules.py` |
| `README.md`, `docs/decisions.md` | See below |

No change: `circuits.py`, `ideal.py`, `rules.py`, `figures.py`.

### Decisions in `decisions.md`

| Section | Agreed now | On Tuna-9 |
|---|---|---|
| 2 and 6 | All 14 circuits in one job | At least 3 batch jobs |
| 3 | The pass rules | **Can stay.** But whether the simulation passes, and so whether we may send at all, can depend on how the CZ error is read |
| 4 | Noise model from the machine's current calibration | Made by hand from a web page, with a rule for the CZ error agreed beforehand |
| 4 | Tolerances: 5 points and 0.10 | Fine for Bell and 2 qubits, not realistic for 3 qubits. They may only change because no prediction has been committed yet |
| 4 | Those exact saved circuits are sent | The server always compiles them. At least `H` is broken down |
| 4 | A second prediction on the same day only for the other machine | There is no other machine |
| 5 | "On a real IBM quantum computer..." | The fixed headline would have to name Tuna-9 |
| 6 | 60 s cap, free time left, error suppression off | None of these settings exist there. The server allows 300 s per job |
| 6 | `ibm_kingston` or `ibm_fez`, by calibration | One chip is online, so we would choose qubits, not a machine |
| 6 | Rehearse on two saved snapshots | No snapshot of Tuna-9 exists, so one would have to be made |
| 6 | Two-qubit depth of 40 or less | Met, with nothing to spare |
| 6 | Save the job ID, refuse a second job | Three IDs, and a new rule for when only some jobs or circuits return counts |
| 6 | Never save the token or the CRN | Also the Quantum Inspire tokens |

The README also tells readers to compare the prediction's commit with the job's **start** time. Quantum Inspire gives only created, queued and finished times.

---

## 8. Switch or don't

**Don't switch now. Keep IBM as the plan and Tuna-9 as the backup.**

1. **The main prediction would mean little.** This project is about predicting the 3-qubit result to within 5 points. On Tuna-9 the published data leaves a gap of about 26 points, and half the time the chip moves by more than 5 points within an hour and a half.
2. **A run could go wrong without any error message.** The `Rx` report has had no official answer since September. We can avoid `rx`, but not check the chip without a test job.
3. **It breaks agreed rules:** one job, a choice between two machines, and the headline.
4. **It is a lot of work for a weaker result.** Ten code and setup files, seven test files and a separate environment, for a 3-qubit result probably near 55% instead of 86%.

**What speaks for it:** it is free, online today and open to everyone, and the Bell and 2-qubit parts would very likely pass, with predictions that usually fit our tolerances.

**When to switch:** if IBM can't be used at all. Agree on these first, before any prediction is made:

- the 3-qubit result is predicted as a range, not scored to within 5 points;
- how the qubits are picked, and how the CZ error is read;
- three batch jobs, and what happens if one of them fails;
- a headline that names Tuna-9;
- a small test job for the `Rx` report before the real one.

**Worth watching:** Tuna-17. The lab publishes CZ errors and a noise simulator for it, so a prediction would rest on official numbers. It is offline for weeks to months.

---

## Could not confirm

| What is missing | How to confirm it |
|---|---|
| Whether the `Rx` sign problem is real on Tuna-9 today | After login, run the two one-qubit test circuits from issue 395, or ask support@quantum-inspire.com |
| Whether a result can really contain `-1`, and what it means | Ask support, or look at the raw results of a first small job |
| Whether the dashboard's Bell-state error is measured as in the lab's notebook, and the CZ error of each Tuna-9 pair | Ask support. The notebook can measure a pair, but needs a login |
| Our depth with qiskit 2.3.1 | Transpile the circuits in the separate environment |
| Queue length and waiting time now | After login: `qi backends queue 6` |
| When Tuna-17 and Tuna-5 come back, and any Christmas closure | Watch the dashboards, or ask support |
| Whether a new account works at once or waits for approval | Only signing up shows it |
| Token lifetimes and the form of the refresh token | The account holder can look in their own file after login, without sharing it |
| How long results are kept | Ask support. Saving the counts right away avoids the question |
| Whether 3 batch jobs run back to back, or with other jobs or a calibration in between | Ask support, or compare the finished times afterwards |
| How the server breaks down `H`, and which compiler version it runs | Compile a file with `qi files compile` after login |
| The maximum circuit length in numbers | Ask support, or submit a test circuit |
| The daily time of the long calibration on Tuna-9 | Watch the status page for a day |
| That the plugin installs and runs on your PC | Install it in a separate environment; based on PyPI metadata only |
| Which Python version their Windows tests really run | The job logs, which need a GitHub login |
