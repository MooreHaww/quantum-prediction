# Qiskit and IBM Quantum: what is current

**Checked: 2026-12-23.** Primary sources only: IBM Quantum docs, IBM Cloud account docs, Qiskit GitHub source and release notes, PyPI.

How to read this file:

- "read 2026-12-23" is the day I read the page. Most IBM Quantum docs pages show no reliable last-reviewed date, so none is given. Where a page or package has its own date or version, that is shown instead.
- **[DERIVED]** = my own reasoning or arithmetic, not stated by a source.
- **[UNCONFIRMED]** = I could not confirm it. All of these are collected in the last section.
- Nothing was installed or run. Code snippets are **untested** unless marked "from docs".
- IBM Quantum docs pages were read as source text in IBM's public docs repository; the links go to the published pages, which all loaded.

## Summary

1. **Versions:** qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-ibm-runtime 0.53.0. Their declared requirements are compatible.
2. **Python:** 3.12 and 3.14 both have Windows x64 wheels for everything needed. **Use 3.12** as the cautious default; 3.14 should work too.
3. **Local simulation needs no account.** That includes noisy simulation with a custom noise model or a bundled snapshot of a real IBM machine (`FakeKingston`, `FakeFez`).
4. **Only live backend data and real jobs need an account.**
5. **Free plan = "Open Plan":** up to 10 minutes of QPU time per rolling 28 days, us-east region only.
6. **Credit card: IBM's pages conflict.** The sign-up page offers a 30-day trial without a card. To keep the account after that, expect to give a card for identity checks. The Open Plan itself is not charged.
7. **The API key is saved as plain text** in `C:\Users\<you>\.qiskit\qiskit-ibm.json`.
8. **Modes on the free plan:** job and batch. Sessions are rejected. For one circuit, use job mode.
9. **Cost of one job:** about 2.4 s for 1,024 shots or 3.4 s for 4,096 shots (estimates), out of 600 s.
10. **Free-plan machines I could document:** `ibm_kingston` and `ibm_fez` (Heron r2, 156 qubits, native two-qubit gate CZ). `ibm_marrakesh` was retired on 2026-12-15, so older tutorials that name it will fail.
11. **Grover:** 2 qubits needs about 2 CZ gates. 3 qubits with 2 iterations needs roughly 32 to 40, so expect visibly more noise.

Suggested pins:

```text
qiskit==2.6.3
qiskit-aer==0.18.4
qiskit-ibm-runtime==0.53.0
```

---

## 1. Versions, compatibility and Windows wheels

### Current stable versions

| Package | Version | Released | Python needed | Windows wheel(s) | Source |
|---|---|---|---|---|---|
| qiskit | 2.6.3 | 2026-12-03 | >=3.10 | `qiskit-2.6.3-cp310-abi3-win_amd64.whl` | [PyPI qiskit 2.6.3, 2026-12-03](https://pypi.org/project/qiskit/2.6.3/) |
| qiskit-aer | 0.18.4 | 2026-11-17 | >=3.11 | `qiskit_aer-0.18.4-cp3XX-cp3XX-win_amd64.whl` for 3.11, 3.12, 3.13, 3.14, 3.15 | [PyPI qiskit-aer 0.18.4, 2026-11-17](https://pypi.org/project/qiskit-aer/0.18.4/) |
| qiskit-ibm-runtime | 0.53.0 | 2026-12-18 | >=3.11 | `qiskit_ibm_runtime-0.53.0-py3-none-any.whl` (pure Python) | [PyPI qiskit-ibm-runtime 0.53.0, 2026-12-18](https://pypi.org/project/qiskit-ibm-runtime/0.53.0/) |

`cp310-abi3` means one compiled wheel that works on CPython 3.10 and every later 3.x, including 3.12 and 3.14.

### Do they work together?

**Yes, by their declared requirements [DERIVED].** I compared the metadata; I did not run an install.

| Package | What it requires |
|---|---|
| qiskit-aer 0.18.4 | `qiskit<3,>=1.1.0` ([PyPI qiskit-aer 0.18.4, 2026-11-17](https://pypi.org/project/qiskit-aer/0.18.4/)) |
| qiskit-ibm-runtime 0.53.0 | `qiskit<3,>=2.3.0`, `samplomatic>=0.22.0`, `qiskit-mitigation==0.1.1` ([PyPI qiskit-ibm-runtime 0.53.0, 2026-12-18](https://pypi.org/project/qiskit-ibm-runtime/0.53.0/)) |
| qiskit 2.6.3 | `numpy<3,>=2.0`, `scipy>=1.14`, `rustworkx>=0.15.0` ([PyPI qiskit 2.6.3, 2026-12-03](https://pypi.org/project/qiskit/2.6.3/)) |

- qiskit 2.6.3 is inside both ranges.
- **Do not upgrade `qiskit-mitigation` by hand.** Runtime needs exactly 0.1.1, but PyPI's latest is 0.3.0 ([PyPI qiskit-mitigation, read 2026-12-23](https://pypi.org/project/qiskit-mitigation/)).
- IBM's docs examples were built with qiskit 2.6.3 and runtime 0.52.0, one release behind 0.53.0 ([Sampler input/output, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/sampler-input-output)). I found no documented incompatibility between the three current versions.

### Open issues worth knowing (checked 2026-12-23)

| Issue | Effect | What to do |
|---|---|---|
| [Aer #2541, opened 2026-11-21](https://github.com/Qiskit/qiskit-aer/issues/2541) | `AerSimulator(precision="single")` crashes Python on Windows | Leave precision at its default, `"double"` |
| [Aer #2323, opened 2025-03-03](https://github.com/Qiskit/qiskit-aer/issues/2323) | Aer's sampler can ignore controlled rotations whose parameters are not yet set | Assign parameter values first. Plain Grover has none |
| [Aer #2475, opened 2026-10-13](https://github.com/Qiskit/qiskit-aer/issues/2475) | Wrong statevector for one kind of diagonal gate; by default needs 15+ qubits | Should not affect 2 or 3 qubits [DERIVED] |
| [Runtime #3421, opened 2026-10-02](https://github.com/Qiskit/qiskit-ibm-runtime/issues/3421) | **Estimator** in local mode runs out of memory on 156-qubit fake backends | You use Sampler, which should avoid it [DERIVED, untested] |

### Compiled dependencies on Windows x64

| Package | Version | 3.12 wheel | 3.14 wheel | Python needed | Source |
|---|---|---|---|---|---|
| numpy | 2.5.5 | cp312 | cp314 | >=3.12 | [PyPI numpy 2.5.5, 2026-11-15](https://pypi.org/project/numpy/2.5.5/) |
| scipy | 1.18.1 | cp312 | cp314 | >=3.12 | [PyPI scipy 1.18.1, 2026-08-21](https://pypi.org/project/scipy/1.18.1/) |
| rustworkx | 0.18.1 | cp310-abi3 | cp310-abi3 | >=3.10 | [PyPI rustworkx 0.18.1, 2026-07-30](https://pypi.org/project/rustworkx/0.18.1/) |
| pydantic-core | 2.50.5 | cp312 | cp314 | >=3.10 | [PyPI pydantic-core 2.50.5](https://pypi.org/project/pydantic-core/2.50.5/) |
| pybase64 | 1.5.4 | cp312 | cp314 | >=3.9 | [PyPI pybase64 1.5.4](https://pypi.org/project/pybase64/1.5.4/) |
| meteorjson | 3.13.0 | cp312 | cp314 | >=3.10 | [PyPI meteorjson 3.13.0](https://pypi.org/project/meteorjson/3.13.0/) |

I walked the full dependency tree on PyPI for both Python versions. Every package had a matching Windows x64 wheel or a pure-Python wheel, so no compiler should be needed [DERIVED].

**Windows on Arm:** qiskit, qiskit-aer and rustworkx have no `win_arm64` wheel. This does not affect this PC: checked locally on 2026-12-23, it has an AMD x64 processor, and both installed Pythons (3.12.10 and 3.14.5) are 64-bit x64 builds.

### "A wheel exists" versus "officially supported"

| | Python 3.12 | Python 3.14 |
|---|---|---|
| Wheels for all three packages | Yes | Yes |
| qiskit: stated support | Yes. Qiskit 2.3 notes say all CPython versions from 3.10 up ([Qiskit 2.3 release notes](https://quantum.cloud.ibm.com/docs/en/api/qiskit/release-notes/2.3)) | Yes, same statement |
| qiskit: tested on Windows by the project | Not directly. Windows tests use only the oldest and newest versions | Yes, 3.14 is the "newest" ([Qiskit 2.6.3 CI](https://github.com/Qiskit/qiskit/blob/2.6.3/.github/workflows/branch-protection.yml), [CI versions](https://github.com/Qiskit/qiskit/blob/2.6.3/.github/workflows/config.yml)) |
| qiskit-aer: listed on PyPI | Yes | Yes ([PyPI qiskit-aer 0.18.4, 2026-11-17](https://pypi.org/project/qiskit-aer/0.18.4/)) |
| qiskit-aer: tested on Windows | Not directly; Windows tests cover 3.11 and 3.15 | Not directly, same reason ([Aer 0.18.4 CI](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/.github/workflows/tests.yml)) |
| qiskit-ibm-runtime: listed and tested on Windows | Yes | Yes ([Runtime 0.53.0 CI](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/.github/workflows/ci.yml)) |

64-bit Windows 10 and later is a Tier 1 (best supported) platform for Qiskit, and IBM recommends a virtual environment ([Install Qiskit, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/qiskit/install-qiskit)).

**Answer:** 3.12 works and 3.14 works, as far as wheels and support statements can show. **I recommend 3.12 [DERIVED]**: it has been out longer, so other tools you add later are more likely to support it. This is a judgement, not an IBM recommendation. 3.12 is also the oldest version that can use the latest numpy and scipy.

---

## 2. Local simulation and noise

### Which options need an account?

| Option | Noise? | Account? | Network? | Needs qiskit-aer? |
|---|---|---|---|---|
| `StatevectorSampler` (in qiskit) | No | **No** | No | No |
| `AerSimulator` or Aer `SamplerV2` | Optional | **No** | No | Yes |
| Aer with a custom `NoiseModel` | Yes | **No** | No | Yes |
| Aer with a bundled fake backend | Yes, old snapshot | **No** | No | Yes |
| Runtime `Sampler` in local mode with a fake or Aer backend | Depends on backend | **No** | No | Yes, see conflict below |
| Aer with a **live** IBM backend | Yes, current data | **Yes** | Yes, to fetch the data | Yes |

In the last row only the download of backend data needs the account. The simulation then runs on your PC and uses no QPU time [DERIVED].

### Ideal simulation

**Simplest: `StatevectorSampler`.** Exact, no noise, no transpiling needed. It cannot do mid-circuit measurement, and the circuit must contain measurements. Default is 1,024 shots. ([Simulate with SDK primitives, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/qiskit/simulate-with-qiskit-sdk-primitives), [Qiskit 2.6.3 source](https://github.com/Qiskit/qiskit/blob/2.6.3/qiskit/primitives/statevector_sampler.py))

```python
# untested
from qiskit import QuantumCircuit
from qiskit.primitives import StatevectorSampler

qc = QuantumCircuit(2)
qc.h(0)
qc.cx(0, 1)
qc.measure_all()

result = StatevectorSampler(seed=42).run([qc], shots=1024).result()
counts = result[0].data.meas.get_counts()
```

**Aer.** Faster and supports noise. Transpile for the simulator first ([Simulate with Aer, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/qiskit/simulate-with-qiskit-aer)).

```python
# untested; same calls as the docs
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_aer.primitives import SamplerV2

isa = generate_preset_pass_manager(3, AerSimulator()).run(qc)
counts = SamplerV2(seed=42).run([isa], shots=1024).result()[0].data.meas.get_counts()
```

Aer's `SamplerV2` also defaults to 1,024 shots ([Aer 0.18.4 source](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/primitives/sampler_v2.py)). The real-hardware Sampler defaults to 4,096, so **always pass `shots`** when comparing results.

### Noise (a): a simple custom model

```python
# untested; error rates are made-up examples
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

nm = NoiseModel(basis_gates=["id", "rz", "sx", "x", "cz"])
nm.add_all_qubit_quantum_error(depolarizing_error(0.0003, 1), ["sx", "x"])
nm.add_all_qubit_quantum_error(depolarizing_error(0.003, 2), ["cz"])
nm.add_all_qubit_readout_error(ReadoutError([[0.99, 0.01], [0.01, 0.99]]))

sim = AerSimulator(noise_model=nm)
isa = generate_preset_pass_manager(optimization_level=3, backend=sim).run(qc)
counts = sim.run(isa, shots=4096).result().get_counts()
```

The classes and the `AerSimulator(noise_model=...)` pattern are in [Build noise models, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/qiskit/build-noise-models); the method names are in [Aer 0.18.4 noise source](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/noise/noise_model.py).

**Two traps:**

1. Errors are attached to gate *names*. An error on `"cz"` does nothing if the transpiled circuit uses `cx`. Check `isa.count_ops()`.
2. `NoiseModel()` with no arguments starts with the basis `id, rz, sx, cx` ([Aer 0.18.4 noise source](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/noise/noise_model.py)). If you then add noise only to `cz`, the transpiler could choose the noise-free `cx` [DERIVED]. That is why the snippet sets `basis_gates` explicitly.

### Noise (b): based on a real IBM backend

**Without an account: a bundled snapshot.**

```python
# untested
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeKingston  # or FakeFez

sim = AerSimulator.from_backend(FakeKingston())
isa = generate_preset_pass_manager(optimization_level=3, backend=sim).run(qc)
counts = sim.run(isa, shots=4096).result().get_counts()
```

- Both classes are in runtime 0.53.0 ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/fake_provider.py)).
- Snapshots are old. Kingston's is dated 2026-04-15 ([Kingston snapshot, 2026-04-15](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/kingston/props_kingston.json)) and Fez's 2025-02-26 ([Fez snapshot, 2025-02-26](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/fez/props_fez.json)).

**With an account: current data from the live machine.**

```python
# untested; same pattern as the docs
from qiskit_ibm_runtime import QiskitRuntimeService

service = QiskitRuntimeService()                 # needs saved credentials and network
real = service.backend("ibm_kingston")           # network
sim = AerSimulator.from_backend(real)            # reads the backend's calibration data
```

([Local testing mode, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/local-testing-mode))

`from_backend` copies the machine's gates and connectivity and builds the noise automatically ([Aer 0.18.4 source](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/backends/aer_simulator.py)). If you want only the noise, use `NoiseModel.from_backend(backend)`. It is an approximation: depolarizing plus thermal-relaxation errors on gates, plus readout error ([Aer 0.18.4 noise source](https://github.com/Qiskit/qiskit-aer/blob/0.18.4/qiskit_aer/noise/noise_model.py)). IBM warns that real hardware is likely to be noisier ([Local testing mode, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/local-testing-mode)).

### Runtime `Sampler` in local mode

Uses the same code shape as a real job, so it is a good rehearsal ([Local testing mode, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/local-testing-mode)).

```python
# untested
from qiskit_ibm_runtime import Sampler
from qiskit_ibm_runtime.fake_provider import FakeKingston

backend = FakeKingston()
isa = generate_preset_pass_manager(optimization_level=3, backend=backend).run(qc)
sampler = Sampler(mode=backend, options={"simulator": {"seed_simulator": 42}})
counts = sampler.run([isa], shots=1024).result()[0].data.meas.get_counts()
```

**Conflict:** [Local testing mode, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/local-testing-mode) treats qiskit-aer as recommended for fake backends. The 0.53.0 source requires it for this Sampler ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/executor/run_quantum_program.py)). The source is newer, so install qiskit-aer.

---

## 3. Connecting on the free plan

### The plan

| Item | Fact | Source |
|---|---|---|
| Name | **Open Plan** | [Plans overview, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/plans-overview) |
| Free limit | Equivalent of up to 10 minutes per **28-day rolling window** | [Plans overview, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/plans-overview) |
| Region | Instances only in **us-east** | [Plans overview, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/plans-overview) |
| Modes | Job and batch. **No sessions** | [Execution modes, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/execution-modes) |
| Extra time | Active users may opt in to 180 more minutes over 12 months. Requires 20 minutes used in a 12-month period; trial accounts excluded | [IBM announcement, 2026-03-16](https://www.ibm.com/quantum/blog/open-plan-updates) |

IBM's pricing page says 10 minutes "per month" ([IBM Quantum pricing, read 2026-12-23](https://www.ibm.com/quantum/pricing)). The docs' 28-day rolling window is more precise. IBM now counts usage in resource units (RUs); for normal jobs 1 RU = 1 minute ([Plans overview, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/plans-overview)).

### Is a credit card required?

**Sources conflict:**

| Source | What it says |
|---|---|
| [IBM Cloud sign-up page, read 2026-12-23](https://cloud.ibm.com/registration?utm_content=quantum-trial), reached from IBM Quantum's sign-up link | 30-day trial, no card needed. After 30 days you must upgrade |
| [IBM Quantum support page, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/support) | Trial owners can create an Open Plan instance for 30 days without billing details, then must add them. Not charged while on the Open Plan |
| [IBM Quantum FAQ, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/faq) | Confirms that Open Plan users may have to enter a card, and that they are not charged unless they create and use a paid instance |
| [IBM Cloud account FAQ](https://cloud.ibm.com/docs/account?topic=account-accountfaqs), updated 2026-12-14 | A card is required for new accounts, to verify identity. Visa/Mastercard debit is accepted; one-time card numbers are not. A temporary hold may appear for 24 to 72 hours |
| [IBM Cloud account types](https://cloud.ibm.com/docs/account?topic=account-accounts-types), updated 2026-12-04 | Trials are for staff and students at accredited institutions, and do not include Free plans |

The IBM Cloud pages carry the newer visible dates, but they describe IBM Cloud in general. The first three are specific to IBM Quantum.

**Practical reading [DERIVED]:** you can probably start without a card for 30 days. Plan on adding one to continue. What the form asks today is **[UNCONFIRMED]**, because I did not sign up.

Students in a professor's Classroom Account do not need a card ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)).

**Country limits:** IBM Cloud does not offer personal-use accounts in some countries ([IBM Cloud getting started](https://cloud.ibm.com/docs/account?topic=account-account-getting-started), updated 2026-11-11). Check that list before signing up.

### Steps

1. Create the account at [the IBM Quantum sign-up link](https://quantum.cloud.ibm.com/registration), then log in to [IBM Quantum Platform](https://quantum.cloud.ibm.com) with an IBMid or Google account ([Set up your account, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/cloud-setup)).
2. Choose region **us-east** in the header. On the Instances page, create an instance and pick the **Open** plan ([Instances, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/instances)).
3. On the dashboard, create an **API key**. This is the "token". It is 44 characters. Copy it straight away and keep it private ([Save credentials, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/save-credentials)).
4. On the Instances page, copy the instance's **CRN**, its unique ID ([Save credentials, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/save-credentials)).
5. Save both once, from a Python prompt rather than a file in the repo:

```python
# untested; parameters from the docs and 0.53.0 source
from qiskit_ibm_runtime import QiskitRuntimeService

QiskitRuntimeService.save_account(
    channel="ibm_quantum_platform",
    token="<your-api-key>",
    instance="<your-CRN>",
    set_as_default=True,
    overwrite=True,
)
```

After that, `service = QiskitRuntimeService()` is enough.

- **`channel`** accepts `"ibm_quantum_platform"` (the default) or `"ibm_cloud"` ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/accounts/management.py)). Older tutorials use `"ibm_quantum"`, which is not accepted.
- **All `save_account` parameters in 0.53.0:** `token`, `url`, `instance`, `channel`, `filename`, `name`, `proxies`, `verify`, `overwrite`, `set_as_default`, `private_endpoint`, `region`, `plans_preference`, `tags` ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/qiskit_runtime_service.py)).
- **To avoid paid instances:** give the Open instance's CRN, or set `plans_preference=["open"]`, which leaves out all other plans ([Save credentials, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/save-credentials)).

### Where the token is stored

- **Path:** `~/.qiskit/qiskit-ibm.json`, which on Windows is `C:\Users\<you>\.qiskit\qiskit-ibm.json` ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/accounts/management.py)).
- **Not encrypted.** The token is written into ordinary JSON as is ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/accounts/account.py), [Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/accounts/storage.py)).
- 0.53.0 restricts new files to the owner, but only on Linux and macOS, not Windows ([Runtime release notes, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/release-notes)).
- The file is outside the project folder, so git will not pick it up. `service.saved_accounts()` prints the token, so do not run it while sharing your screen.

### Choosing a backend

```python
# untested
backend = service.backend("ibm_kingston")                               # by name
backend = service.least_busy(operational=True, simulator=False)         # shortest queue
options = service.backends(operational=True, simulator=False,
                           min_num_qubits=100)                          # list with filters
```

([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/qiskit_runtime_service.py), [QPU information, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/qpu-information))

`service.backends()` is also the reliable way to see what **your** account can use.

### What happens at the limit

- The client lets you submit but warns that the job will not run until time is available again ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/qiskit_runtime_service.py)).
- The Instances page shows the date access resumes ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)).
- `service.usage()` shows how much is left ([Monitor a job, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/monitor-job)).
- Whether the server queues or rejects such a job on the Open Plan is not stated in the docs: **[UNCONFIRMED]**.

---

## 4. One Sampler job, start to finish

### Submit

```python
# untested
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, Sampler

service = QiskitRuntimeService()
backend = service.least_busy(operational=True, simulator=False)

isa = generate_preset_pass_manager(optimization_level=3, backend=backend).run(qc)

sampler = Sampler(mode=backend)                  # passing a backend = job mode
sampler.options.max_execution_time = 30          # safety cap, in seconds
job = sampler.run([isa], shots=1024)
print(job.job_id())                              # save this
```

- **Class:** `Sampler` is another name for `SamplerV2`. Since 0.52.0 it is a new version that prepares and post-processes jobs on your PC ([Runtime release notes, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/release-notes)). The website may therefore list the job type as `executor` ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/decoders/defaults.py)) [DERIVED].
- **ISA circuit:** the circuit must first be rewritten for that machine's gates and connections. The pass manager does this.
- **Input format:** a list of PUBs. A PUB is a circuit, or a tuple `(circuit, parameter_values, shots)` ([Sampler input/output, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/sampler-input-output)).
- **Shots:** default **4,096** in the source ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/options_models/sampler.py)). The options page lists the default as "None" ([Sampler options, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/sampler-options)). Pass `shots` and it does not matter.

### Estimate usage before sending

IBM's formula ([Estimate job run time, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/estimate-job-run-time)):

```text
seconds ≈ 2 + (rep_delay + circuit length) × executions
quick version: seconds ≈ 2 + 0.00035 × executions

executions = circuits × shots
rep_delay  = 250 µs on most backends
```

**Worked estimate [DERIVED], one circuit:**

| Shots | Calculation | Estimate | Share of 600 s |
|---|---|---|---|
| 1,024 | 2 + 0.00035 × 1,024 = 2 + 0.358 | **about 2.4 s** | 0.4% |
| 4,096 | 2 + 0.00035 × 4,096 = 2 + 1.434 | **about 3.4 s** | 0.6% |

The quick version assumes a circuit of about 100 µs. Small Grover circuits are much shorter, so these should be slightly high. The fixed 2 s dominates, so more shots cost little.

**Can an API estimate it before sending?** Not on the free plan.

- `sampler.run(..., dry_run=True)` estimates usage, but dry runs are only for Flex, Premium and On-Prem plans ([Dry-run jobs, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/dry-run-jobs)).
- `job.usage_estimation` exists only **after** submission ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/runtime_job_v2.py)).

**Capping it:** `max_execution_time` is in seconds of QPU time, and IBM enforces a ceiling of 3 hours (10,800 s) in any case. A job that exceeds it is cancelled, though the cut-off is not exact ([Maximum execution time, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/max-execution-time)). A job you cancel, or that fails through user error, still counts for the time used. A system failure counts as zero ([Estimate job run time, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/estimate-job-run-time)).

### Retrieve later, from a new process

```python
# untested
from qiskit_ibm_runtime import QiskitRuntimeService

service = QiskitRuntimeService()
job = service.job("<job_id>")

print(job.status())                         # e.g. QUEUED, RUNNING, DONE, ERROR
result = job.result()                       # waits until the job is finished
print(result[0].data.meas.get_counts())
print(job.usage())                          # QPU seconds
print(job.usage(resource_units=True))       # the same in RUs
```

([Monitor a job, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/monitor-job), [Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/runtime_job_v2.py))

Lost the ID? `service.jobs(limit=10)` lists recent jobs, and so does the Workloads page.

A job can show `RUNNING` for a long time while it waits for the machine. That waiting is not charged ([Monitor a job, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/monitor-job)).

### Reading the counts

- **The name after `.data.` is the classical register's name.** `measure_all()` creates `meas`. `QuantumCircuit(2, 2)` creates `c` ([Qiskit 2.6.3 source](https://github.com/Qiskit/qiskit/blob/2.6.3/qiskit/circuit/quantumcircuit.py)).
- **Bit order:** qubit 0 is the **rightmost** character. On two qubits, flipping only qubit 1 gives `'10'` ([Bit ordering, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/qiskit/bit-ordering)). This matters when you choose the marked state for Grover.

### Usage units

`job.usage()` returns seconds, and 0 until the job has finished ([Runtime 0.53.0 source](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/runtime_job_v2.py)).

**Conflict:** [Maximum execution time, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/max-execution-time) still shows `job.metrics()['usage']['quantum_seconds']`. The newer resource-units guide uses different field names ([Migrate to resource units, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/migrate-to-resource-units)). Use `job.usage()` and avoid the raw dictionary.

### Do results expire?

IBM keeps jobs and usage data for **three years** while you remain a user, unless you delete them ([IBM Quantum FAQ, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/faq), [Secure your data, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/secure-data)). Data in a trial account may be deleted after the trial ends ([IBM Quantum support page, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/support)).

Keep a local copy ([Save jobs, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/save-jobs)):

```python
# untested
import json
from qiskit_ibm_runtime import RuntimeDecoder, RuntimeEncoder

with open("result.json", "w") as f:
    json.dump(result, f, cls=RuntimeEncoder)

with open("result.json") as f:
    result = json.load(f, cls=RuntimeDecoder)
```

---

## 5. Free-plan machines and Grover depth

### Machines

| Backend | On the Open Plan? | Processor | Qubits | Native gates | Layout |
|---|---|---|---|---|---|
| `ibm_kingston` | Yes, all Open users since March 2026 ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)) | Heron r2 ([IBM compute resources, read 2026-12-23](https://quantum.cloud.ibm.com/computers)) | 156 | `cz, id, rz, sx, x` ([Kingston config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/kingston/conf_kingston.json)) | Heavy-hex |
| `ibm_fez` | Yes, since 27 Oct 2025 ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)) | Heron r2 ([IBM compute resources, read 2026-12-23](https://quantum.cloud.ibm.com/computers)) | 156 | `cz, id, rz, sx, x` ([Fez config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/fez/conf_fez.json)) | Heavy-hex |
| `ibm_marrakesh` | **Retired 2026-12-15** ([Retired QPUs, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/retired-qpus)) | Heron r2 | 156 | - | - |

- Kingston and Fez were both listed on 2026-12-23, with maintenance shown for both ([IBM compute resources, read 2026-12-23](https://quantum.cloud.ibm.com/computers)).
- IBM publishes no full per-plan machine list without signing in, so **whether these are the only two is [UNCONFIRMED]**. Run `service.backends()` once you have an account.

**Other processor families**

| Family | Two-qubit gate | Layout |
|---|---|---|
| Heron r2 (free plan) | CZ | Heavy-hex ([Processor types, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/processor-types)) |
| Nighthawk, e.g. `ibm_phoenix`. Announced for paid plans only ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)) | CZ ([Phoenix config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/phoenix/conf_phoenix.json)) | Square grid ([IBM Quantum changelog, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/guides/changelog-quantum-compute-service)) |
| Eagle (older), e.g. `ibm_sherbrooke` | ECR ([Sherbrooke config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/sherbrooke/conf_sherbrooke.json)) | At most 3 neighbours per qubit [DERIVED] ([Sherbrooke config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/sherbrooke/conf_sherbrooke.json)) |

**Fractional gates** (`rx` and `rzz` at any allowed angle) exist on Heron but are off by default. You turn them on with `use_fractional_gates=True` when getting the backend, and they are marked experimental ([Fractional gates, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/fractional-gates)). You do not need them here.

### Connectivity

Computed from the snapshot files for Kingston and Fez ([Kingston config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/kingston/conf_kingston.json), [Fez config, runtime 0.53.0](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/fez/conf_fez.json)) **[DERIVED]**:

- 156 qubits, 176 connections, and no qubit has more than 3 neighbours.
- **No three qubits are all connected to each other.** The shortest loop has 12 qubits. Nighthawk's square grid has no triangles either.
- So three qubits always sit in a line, a–b–c, where a and c are not connected. Any a–c interaction must go through b.

### Gate costs

**Documented:** Qiskit's Toffoli gate (CCX) is defined with 6 CX gates and uses all three qubit pairs ([Qiskit 2.6.3 source](https://github.com/Qiskit/qiskit/blob/2.6.3/qiskit/circuit/library/standard_gates/x.py)). CCZ is a CCX with an H on each side of the target ([Qiskit 2.6.3 source](https://github.com/Qiskit/qiskit/blob/2.6.3/qiskit/circuit/library/standard_gates/z.py)).

**[DERIVED]:**

| Operation | CZ gates needed |
|---|---|
| CX | 1 (one CZ plus single-qubit gates) |
| CCZ, all three pairs connected | 6. Not possible on these machines |
| CCZ on a line, best construction I found | 8 |
| CCZ on a line, using one SWAP (3 CZ) | about 9 |

I checked the 6 and the 8 with a small search over circuits made of CX and phase gates. Other kinds of circuit could do better.

### How many Grover iterations?

With one marked state among N, the success probability after k iterations is sin²((2k+1)θ), where sin θ = 1/√N ([IBM course: number of iterations, read 2026-12-23](https://quantum.cloud.ibm.com/learning/en/courses/fundamentals-of-quantum-algorithms/grover-algorithm/number-of-iterations)).

| Qubits | N | k=1 | k=2 | k=3 | Use |
|---|---|---|---|---|---|
| 2 | 4 | **100%** | 25% | 25% | 1 iteration |
| 3 | 8 | 78.1% | **94.5%** | 33.0% | 2 iterations |

IBM's course gives the same best values: certainty for N=4 and 0.945 for N=8 ([IBM course: number of iterations, read 2026-12-23](https://quantum.cloud.ibm.com/learning/en/courses/fundamentals-of-quantum-algorithms/grover-algorithm/number-of-iterations)). The other cells are my arithmetic.

### Expected circuit size

Each iteration has two parts, the oracle and the diffuser. Each needs one controlled-phase gate: CZ for 2 qubits, CCZ for 3.

| Circuit | Calculation | Two-qubit gates [DERIVED] | Two-qubit depth |
|---|---|---|---|
| 2 qubits, 1 iteration | 2 CZ | **2** | 2 |
| 3 qubits, 1 iteration | 2 CCZ × 8 | **about 16** | about 16 |
| 3 qubits, 2 iterations | 4 CCZ × 8 | **about 32** | about 32 |

With only three qubits, any two pairs share a qubit, so two-qubit gates cannot run at the same time. That is why depth equals count.

**Check against IBM:** IBM's Grover tutorial reports a two-qubit depth of **39** for 3 qubits and 2 iterations at optimization level 3 ([IBM Grover tutorial, read 2026-12-23](https://quantum.cloud.ibm.com/docs/en/tutorials/grovers-algorithm)). The page does not name the machine used. That is close to 4 × 9 = 36 and above my best case of 32, so **plan for 32 to 40**.

Measure your own circuit before spending QPU time. This is free with `FakeKingston`:

```python
# untested; the depth call is the one used in IBM's tutorial
print(isa.count_ops())
print(isa.depth(lambda x: x.operation.num_qubits == 2))
```

### Why two-qubit depth matters more than total depth

- In Kingston's snapshot the median CZ error is about 0.18%, against about 0.023% for `sx`: roughly 8 times worse. On Fez it is about 0.38% against 0.023%, roughly 17 times ([Kingston snapshot, 2026-04-15](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/kingston/props_kingston.json), [Fez snapshot, 2025-02-26](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/fez/props_fez.json)).
- `rz` is recorded with zero error and zero duration ([Kingston snapshot, 2026-04-15](https://github.com/Qiskit/qiskit-ibm-runtime/blob/0.53.0/qiskit_ibm_runtime/fake_provider/backends/kingston/props_kingston.json)), but still adds to total depth. Total depth therefore overstates the real cost.

**Rough effect of CZ errors only [DERIVED]**, using (1 − error)^gates and the snapshot medians:

| Circuit | Kingston | Fez |
|---|---|---|
| 2 qubits, 2 CZ | 99.6% | 99.2% |
| 3 qubits, 32 CZ | 94% | 88% |
| 3 qubits, 39 CZ | 93% | 86% |

These leave out readout error (about 1% per qubit), single-qubit errors and decoherence, so real results will be lower. The calibration data is also months old.

**What to expect:** the 2-qubit circuit should show the marked state very clearly. The 3-qubit one should still show it as the clear winner, but with visible counts on the other seven states.

---

## Could not confirm

| Item | Why |
|---|---|
| Whether the sign-up form asks for a card today, and who can use the 30-day trial | IBM's pages disagree, and I did not create an account |
| The complete current list of Open Plan backends | Only visible after signing in. Kingston and Fez come from dated announcements |
| Whether an over-limit Open Plan job is queued or rejected by the server | Only the client's warning text describes it |
| That the three packages install and run together on your PC | Based on PyPI metadata; nothing was installed |
| That the code snippets run as written | Checked against docs and source, not executed |
| Exact transpiled gate counts and depth | Depends on the machine, transpiler version and seed |
| Which backend produced IBM's depth of 39 | The tutorial does not say |
