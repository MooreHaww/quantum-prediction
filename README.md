# Grover's search on a real quantum computer, predicted first

**Hardware result pending.** The job has not been run yet, so every result below comes from a simulator.

This project runs two experiments on an IBM quantum computer: a Bell state, and Grover's search on 2 and 3 qubits for every possible item. The pass rules are fixed in advance, and the hardware result is predicted and published before the job is sent.

## Why this project exists

It is easy to run a quantum circuit, look at the result, and then decide that it worked. This project decides first. It asks two questions that can be answered with yes or no:

- Are the two qubits of a Bell state entangled, or only correlated?
- Does Grover's search find the marked item more often than any classical strategy could with the same number of oracle calls?

What counts as a yes is written down in [docs/decisions.md](docs/decisions.md) before the run. There is one hardware job, and once it returns counts, that result is final. If it misses a pass rule or the prediction, this README will say so.

## What I wanted to learn

Everything in this project. I started with no idea what quantum computing is.

## What it does

All 14 circuits go into one job, with 4,096 shots each.

**Bell state, 2 circuits.** An H gate and a CNOT put two qubits in a state where they always agree. Agreement alone could be ordinary correlation, so a second circuit adds an H to each qubit before measuring. Entangled qubits still agree there, while qubits that only share a random bit agree half the time. Each circuit gives a score, the share of matching results minus the share of non-matching ones, and the two scores are added.

**Grover's search, 12 circuits.** One circuit for each possible item: 4 items on 2 qubits and 8 items on 3 qubits. Every item is tested because the classical limit is an average over all items, not a limit for one chosen item.

Each circuit starts with an H on every qubit, so all items are equally likely. Then it repeats two steps, once for 2 qubits and twice for 3:

1. **Oracle:** flips the sign of the marked item. The X gates pick which item that is.
2. **Diffuser:** turns that sign into a higher chance of measuring the marked item.

Searching for `10`, with one round:

![Circuit for 10: an H on both qubits, one oracle, one diffuser, then measurement](images/circuit-10.png)

Searching for `110`, with two rounds:

![Circuit for 110: an H on all three qubits, then oracle and diffuser twice, then measurement](images/circuit-110.png)

Qubit 0 is the rightmost digit of an item. Fitted to a saved snapshot of either machine, each 3-qubit circuit becomes 39 two-qubit gates: the three-qubit gates have to be split up, and no three of the machine's qubits are all connected to each other.

## What passing means

| Test | Ideal | Limit to beat | What beating it shows |
|---|---|---|---|
| Bell, sum of the two correlation scores | 2 | 1 | The two qubits are entangled, not only correlated |
| Grover, 2 qubits, worst item | 100% | 50% | Better than any classical strategy with one oracle call plus a final guess |
| Grover, 3 qubits, worst item | 94.5% | 37.5% | Better than any classical strategy with two oracle calls plus a final guess |

A result passes if it is still above the limit after subtracting 3 standard errors. Passing does not mean matching the ideal. Counts are raw, with no error correction or suppression.

**What this does not show:** the Bell result is not a loophole-free test of quantum nonlocality. Grover here is not a practical speedup, because we build the answer into the oracle ourselves.

## Simulator results

### Ideal simulator against theory

With no noise, the circuits must match theory. The exact probabilities of all 14 agree with it to within 0.000000001. Sampling them with 4,096 shots each and a fixed seed gives:

| Test | Theory | Ideal simulator |
|---|---|---|
| Bell, matching results, in each circuit | 100% | 100% |
| Bell, `00` and `11`, in each circuit | 50% and 50% | 50.6% and 49.4% |
| Bell, sum of the two correlation scores | 2 | 2.00 |
| Grover, 2 qubits, average (worst item) | 100% | 100% (100%) |
| Grover, 3 qubits, average (worst item) | 94.53% (121/128) | 94.64% (94.46%) |

Even a perfect quantum computer finds the item only 94.53% of the time on 3 qubits: two rounds bring it close to certain, but not all the way.

### Simulator with a machine's noise

These numbers come from a saved snapshot of `ibm_kingston` dated 2026-04-15. They are a rehearsal, not the prediction and not a hardware result.

| Test | Ideal | Simulated with noise |
|---|---|---|
| Bell, sum of the two correlation scores | 2.00 | 1.96 |
| Grover, 2 qubits, average (worst item) | 100% | 98.4% (98.4%) |
| Grover, 3 qubits, average (worst item) | 94.5% | 86.2% (86.0%) |

This is one simulation, and its random seed matters a little: over 16 seeds, the 3-qubit average ranged from 85.7% to 87.1%. That is why the prediction is the average over those 16 seeds, not a single run.

| Searching for `10` | Searching for `110` |
|---|---|
| ![Histogram for 10, ideal beside simulated](images/histogram-10.png) | ![Histogram for 110, ideal beside simulated](images/histogram-110.png) |

## Predicted before the run

The prediction has to be public before the job is sent, on the same day:

1. **Pick the machine.** `predict` compares the current calibration of `ibm_kingston` and `ibm_fez`. The lower median two-qubit error wins.
2. **Freeze the circuits.** The 14 circuits are fitted to that machine and checked against theory again.
3. **Predict.** Those circuits are simulated with a noise model built from that calibration, once for each of 16 fixed seeds, and the counts are averaged. If the average misses a pass rule, nothing is saved.
4. **Save.** A dated folder in `predictions/` gets `prediction.json`, with the calibration numbers, predicted counts, scores and tolerances, and `circuits.qpy`, with the exact circuits.
5. **Commit and push.** `submit` refuses until both files are pushed and unchanged, and then sends those same circuits.

The prediction is a hit if the hardware lands this close to it:

| Predicted value | Hit if within |
|---|---|
| Grover, average for each size | 5 percentage points |
| Bell, sum of the two correlation scores | 0.10 |

The tolerances are judgement calls, not derived from data. The worst item is predicted too, but not scored. The expected direction is stated in advance: hardware comes out worse than predicted. A missed prediction does not fail the project, because passing depends only on the rules above.

To check the order yourself after the run, compare the prediction's commit with the job's start time in `results/counts.json`. The start time comes from IBM. Commit dates come from the author's PC, so they are not proof on their own.

## Try the simulator

You need Python 3.12 on Windows. No IBM account is needed, and nothing is sent to IBM. In the project folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python run.py rehearse
.venv\Scripts\python run.py figures
```

`rehearse` checks all 14 circuits against theory, then goes through the prediction, noisy run and scoring on saved snapshots of both machines. It takes about a minute or two, because it uses one seed instead of 16. In its tables, "Measured" means a second simulation, not hardware. `figures` redraws the diagrams and histograms in `images/`.

## Tests and commits

```powershell
.venv\Scripts\python -m pip install --upgrade pip==26.3.1
git config core.hooksPath .githooks
.venv\Scripts\python -m pytest
```

The tests take a few minutes. They need no IBM account, and network access is blocked while they run.

The `git config` line switches on a check that blocks any commit holding something that looks like an IBM token or CRN. It has to be run once in each clone. `requirements.txt` lists the packages this project uses directly, and `requirements-lock.txt` fixes the version of every package.

## Running it on the hardware

With an IBM Quantum account saved on the PC ([how to](docs/research.md#3-connecting-on-the-free-plan)), all on the same day:

1. `python run.py predict` compares the current calibration of `ibm_kingston` and `ibm_fez`, picks one, simulates, and saves the prediction with the exact circuits. It takes several minutes and uses no quantum computer time.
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

## Where things are

| File | What it holds |
|---|---|
| `circuits.py`, `ideal.py` | The 14 circuits, and the checks against theory |
| `hardware.py` | Fitting circuits to a machine, and the job settings |
| `prediction.py`, `rules.py` | Saving the prediction, the pass rules and the scoring |
| `job.py` | The checks before sending, the one job, and fetching its counts |
| `report.py`, `figures.py` | The text, tables and images for this README |
| `private.py`, `.githooks/` | Keeping tokens and CRNs out of files and commits |
| [docs/decisions.md](docs/decisions.md) | Every rule, and why it was chosen |
| [docs/research.md](docs/research.md) | The facts behind them, with sources |

Released under the [MIT license](LICENSE).
