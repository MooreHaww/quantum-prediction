# Grover's search on a real quantum computer, predicted first

**Hardware result pending.** The job has not been run yet.

This project runs two experiments on an IBM quantum computer: a Bell state, and Grover's search on 2 and 3 qubits for every possible item. The pass rules are fixed in advance, and the hardware result is predicted and published before the job is sent.

## What passing means

| Test | Ideal | Limit to beat | What beating it shows |
|---|---|---|---|
| Bell, sum of the two correlation scores | 2 | 1 | The two qubits are entangled, not only correlated |
| Grover, 2 qubits, worst item | 100% | 50% | Better than any classical strategy with one oracle call plus a final guess |
| Grover, 3 qubits, worst item | 94.5% | 37.5% | Better than any classical strategy with two oracle calls plus a final guess |

A result passes if it is still above the limit after subtracting 3 standard errors. Passing does not mean matching the ideal. Counts are raw, with no error correction or suppression.

**What this does not show:** the Bell result is not a loophole-free test of quantum nonlocality. Grover here is not a practical speedup, because we build the answer into the oracle ourselves.

The full reasoning is in [docs/decisions.md](docs/decisions.md), and the sources are in [docs/research.md](docs/research.md).

## Simulated so far

These numbers come from a saved snapshot of `ibm_kingston` dated 2026-04-15. They are a rehearsal, not the prediction and not a hardware result.

| Test | Ideal | Simulated with noise |
|---|---|---|
| Bell, sum of the two correlation scores | 2.00 | 1.96 |
| Grover, 2 qubits, average (worst item) | 100% | 98.4% (98.4%) |
| Grover, 3 qubits, average (worst item) | 94.5% | 86.2% (86.0%) |

Changing the random seed moves the simulated 3-qubit average by about 0.3 points.

| Searching for `10` | Searching for `110` |
|---|---|
| ![Histogram for 10, ideal beside simulated](images/histogram-10.png) | ![Histogram for 110, ideal beside simulated](images/histogram-110.png) |

![Grover circuit for 10](images/circuit-10.png)

![Grover circuit for 110](images/circuit-110.png)

Qubit 0 is the rightmost digit of an item. On the real machine the 3-qubit circuit becomes about 39 two-qubit gates, because no three of its qubits are all connected to each other.

## Setup

Python 3.12 on Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip==26.3.1
.venv\Scripts\python -m pip install -r requirements-lock.txt
git config core.hooksPath .githooks
.venv\Scripts\python -m pytest
```

`requirements.txt` lists the packages this project uses directly, and `requirements-lock.txt` fixes the version of every package. The `git config` line switches on a check that blocks any commit holding something that looks like an IBM token or CRN. It has to be run once in each clone.

The tests take a few minutes. They need no IBM account, and network access is blocked while they run.

## Running it

Free, with no account:

```powershell
.venv\Scripts\python run.py rehearse
.venv\Scripts\python run.py figures
```

With an IBM Quantum account saved on the PC ([how to](docs/research.md#3-connecting-on-the-free-plan)), all on the same day:

1. `python run.py predict` compares the current calibration of `ibm_kingston` and `ibm_fez`, picks one, simulates, and saves the prediction with the exact circuits. It uses no quantum computer time.
2. Commit and push the prediction.
3. `python run.py submit <prediction folder name>` checks everything, asks for confirmation, and sends the one real job.
4. **Right after sending**, commit and push the job file. It keeps the job ID safe, and it stops another copy of this repo from sending a second job.

   ```powershell
   git add results/job.json
   git commit -m "Record the hardware job"
   git push
   ```
5. `python run.py fetch` saves the raw counts once the job is done, and prints the result for this README. Commit and push `results/`.
6. `python run.py figures` redraws the histograms from the hardware counts.

If the day passes before the job is sent, a new prediction can be made with `python run.py predict --why "the reason"`, but only while no job is pending or has returned counts. Earlier predictions stay in the repo, `predict` prints a list of them for this README, and only the newest one can be sent and scored.

`submit` refuses to run if the repo has unpushed or uncommitted changes, if the prediction is from another day or has been replaced, if this README does not list the earlier predictions and any job that ended without counts, if IBM says the usage limit is reached, if a job was already sent, or if it cannot confirm that the job would run on the free Open Plan.

### If sending is interrupted

`submit` and `fetch` print these steps too:

Sending was interrupted, so IBM may or may not have the job. Do not send again yet.

1. Open the Workloads page on quantum.cloud.ibm.com. Wait a few minutes, reload, and look for the job.
2. If it is there, put its ID in results/job.json in place of null, in double quotes. Then commit and push that file, and fetch.
3. Only if it is definitely not there, delete results/job.json. Then you can submit again.

If you are not sure, keep the file. Deleting it while IBM has the job allows a second one.
