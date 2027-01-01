# Grover's search on a real quantum computer, predicted first

> On Tuna-9, a real 9-qubit quantum computer built by QuTech in Delft, 3-qubit Grover found the marked item **53.3%** of the time, averaged over all 8 items (ideal 94.5%, best classical 37.5%, [predicted before the run](../../commit/61ce4e86bd45af4da9daf2c8cd95431339d42b2b): 45.3% to 69.4%).
>
> **Beats the classical limit:** yes. What decides it: every one of the 8 items needs at least 1,000 shots and, minus 3 of its own standard errors, must be above 37.5%. By that measure, the worst item is `111`: found 49.5% of the time, which leaves 47.1%.
>
> **Inside the predicted range:** yes, 10.7 points below the best guess of 64.0%.

<sub>Run on 2026-12-31 on qubits 4, 2 and 5, through Quantum Inspire. "Best classical" means two oracle calls plus a final guess. This is not a practical speedup: we build the answer into the oracle ourselves.</sub>

All three tests passed, and all three scored predictions were hits. The details are under [Result on Tuna-9](#result-on-tuna-9).

This project runs two experiments on Tuna-9, a real 9-qubit quantum computer built by QuTech in Delft: a Bell state, and Grover's search on 2 and 3 qubits for every possible item. The pass rules were fixed in advance, and the hardware result was predicted and published before anything was sent.

## Why this project exists

It is easy to run a quantum circuit, look at the result, and then decide that it worked. This project decides first. It asks two questions that can be answered with yes or no:

- Are the two qubits of a Bell state entangled, or only correlated?
- Does Grover's search find the marked item more often than any classical strategy could with the same number of oracle calls?

What counts as a yes was written down in [docs/decisions.md](docs/decisions.md) before the run. There was one hardware run, and its counts are final. If it had missed a pass rule or the prediction, this README would say so.

## What I wanted to learn

Everything in this project. I started with no idea what quantum computing is.

## What it does

There are 14 circuits, and each one runs once, with 4,096 shots. Tuna-9 is reached through Quantum Inspire, which takes at most 5 circuits per job, so the run is three jobs, sent together.

**Bell state, 2 circuits.** An H gate and a CNOT put two qubits in a state where they always agree. Agreement alone could be ordinary correlation, so a second circuit adds an H to each qubit before measuring. Entangled qubits still agree there, while qubits that only share a random bit agree half the time. Each circuit gives a score, the share of matching results minus the share of non-matching ones, and the two scores are added.

**Grover's search, 12 circuits.** One circuit for each possible item: 4 items on 2 qubits and 8 items on 3 qubits. Every item is tested because the classical limit is an average over all items, not a limit for one chosen item.

Each circuit starts with an H on every qubit, so all items are equally likely. Then it repeats two steps, once for 2 qubits and twice for 3:

1. **Oracle:** flips the sign of the marked item. The X gates pick which item that is.
2. **Diffuser:** turns that sign into a higher chance of measuring the marked item.

Searching for `10`, with one round:

![Circuit for 10: an H on both qubits, one oracle, one diffuser, then measurement](images/circuit-10.png)

Searching for `110`, with two rounds:

![Circuit for 110: an H on all three qubits, then oracle and diffuser twice, then measurement](images/circuit-110.png)

Qubit 0 is the rightmost digit of an item.

These diagrams show the circuits before they are fitted to the machine. On Tuna-9, each 3-qubit circuit becomes 39 two-qubit gates and about 140 one-qubit gates: the three-qubit gates have to be split up, and no three of its qubits are all connected to each other. The [exact text of all 14 circuits](predictions/2026-12-31-Tuna-9), as it is sent to Tuna-9, is committed with the prediction. For the two examples: [`10`](predictions/2026-12-31-Tuna-9/grover-10.cq) and [`110`](predictions/2026-12-31-Tuna-9/grover-110.cq).

## What passing means

| Test | Ideal | Limit to beat | What beating it shows |
|---|---|---|---|
| Bell, sum of the two correlation scores | 2 | 1 | The two qubits are entangled, not only correlated |
| Grover, 2 qubits, every item | 100% | 50% | Better than any classical strategy with one oracle call plus a final guess |
| Grover, 3 qubits, every item | 94.5% | 37.5% | Better than any classical strategy with two oracle calls plus a final guess |

A test passes if the result, minus 3 standard errors, is above the limit. Grover has one result for each item, and every item, minus 3 of its own standard errors, must be above the limit. So a good average cannot rescue a bad item. In this README, the worst item is the one with the least left after subtracting its 3 standard errors.

A standard error says how much a result typically shifts by luck alone. It is larger with fewer shots, so an item that gets fewer shots has to be found more often to pass. With only a few shots it says little, so every circuit also needs at least 1,000 shots. With fewer, its test can't pass.

Passing does not mean matching the ideal. Counts are raw, with no error correction or suppression.

**What this does not show:** the Bell result is not a loophole-free test of quantum nonlocality. Grover here is not a practical speedup, because we build the answer into the oracle ourselves.

## Result on Tuna-9

| Test | Ideal | Measured | Limit to beat | Result | Predicted | Prediction |
|---|---|---|---|---|---|---|
| Bell, sum of the two correlation scores | 2.00 | 1.88 | 1.00 | **passed** | 1.89 | hit (-0.01) |
| Grover, 2 qubits, average | 100.0% | 95.4% | - | - | 96.3% | hit (-0.8 points) |
| Grover, 2 qubits, worst item (`11`) | 100.0% | 94.8% | 50.0% | **passed** | 96.2% | not scored |
| Grover, 3 qubits, average | 94.5% | 53.3% | - | - | 45.3% to 69.4%, best guess 64.0% | hit (-10.7 points) |
| Grover, 3 qubits, worst item (`111`) | 94.5% | 49.5% | 37.5% | **passed** | 63.3% | not scored |

**Both [questions](#why-this-project-exists) get a yes.** The two qubits of the Bell state were entangled, and Grover's search beat the classical limit for every item, on 2 and on 3 qubits.

**On 3 qubits, the result is far from ideal.** A perfect machine would find the item 94.5% of the time, and Tuna-9 found it 53.3% of the time. On 2 qubits it came much closer. Every gate can go wrong, and the 3-qubit circuits have far more of them: 39 two-qubit gates each, against 2.

**All three predictions were hits.** The results came out lower than predicted, which was the expected direction: barely for Bell and for 2 qubits, and by 10.7 points from the best guess for 3 qubits. That last hit says less than the other two, because [the range is wide](#why-the-3-qubit-prediction-is-a-range).

| Searching for `10` | Searching for `110` |
|---|---|
| ![Histogram for 10, ideal beside measured on Tuna-9](images/histogram-10.png) | ![Histogram for 110, ideal beside measured on Tuna-9](images/histogram-110.png) |

Right before sending, the newest numbers were checked 3 times, and we waited 2 times. Every check is in [results/looks.json](results/looks.json). Both times, Tuna-9 was being benchmarked.

| Job | Sent (UTC) | Circuits | Returned counts |
|---|---|---|---|
| 1049970 | 2026-12-31 19:13 | `bell-zz`, `bell-xx`, `grover-00`, `grover-01`, `grover-10` | 5 of 5 |
| 1049971 | 2026-12-31 19:13 | `grover-11`, `grover-000`, `grover-001`, `grover-010`, `grover-011` | 5 of 5 |
| 1049972 | 2026-12-31 19:13 | `grover-100`, `grover-101`, `grover-110`, `grover-111` | 4 of 4 |

The first two jobs ran back to back. The third started 11 minutes later, most likely because the lab was benchmarking Tuna-9 in between. The three count as [one run](docs/decisions.md#three-jobs-count-as-one-run), as agreed in advance.

| Prediction | 3-qubit average, ideal | 3-qubit average, predicted | Why it was made | Scored |
|---|---|---|---|---|
| `2026-12-31-Tuna-9` | 94.5% | 45.3% to 69.4%, best guess 64.0% | First prediction | Yes, in force |

Every answer is saved as it came in [results/jobs.json](results/jobs.json), and with only the digits of the item in [results/counts.json](results/counts.json) ([how an answer is read](docs/decisions.md#how-an-answer-is-read)).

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

This is one simulation, and its random seed matters a little: over 16 seeds, the 3-qubit average ranged from 85.7% to 87.1% (from a one-off run, with no command to reproduce it). That is why the prediction is the average over those 16 seeds, not a single run.

Tuna-9 is noisier than this IBM snapshot, so lower numbers were expected there. The next section says how much lower.

## Predicted before the run

The prediction has to be public before anything is sent, on the same day (UTC):

1. **Read the machine's numbers.** `predict` reads the last 6 hours of Tuna-9's public dashboard: how long each qubit keeps its state, and how often its gates, its start and its readout go wrong.
2. **Pick three qubits in a row.** Every row with fresh numbers is simulated, and the one with the best expected 3-qubit result wins.
3. **Predict.** The 14 circuits are checked against theory again. Then they are simulated with that noise, once for each of 16 fixed seeds, and the counts are averaged. If the best guess misses a pass rule, nothing is saved.
4. **Save.** A dated folder in `predictions/` gets `prediction.json`, with the numbers used, the predicted counts and scores, and the tolerances. It also gets the exact text of all 14 circuits.
5. **Commit and push.** `submit` refuses until all of this is pushed in one commit and unchanged, and then sends those same texts.

| Predicted value | The prediction is | Hit if the hardware lands |
|---|---|---|
| Bell, sum of the two correlation scores | one number | within 0.10 |
| Grover, 2 qubits, average | one number | within 5 percentage points |
| Grover, 3 qubits, average | a range | inside the range |

The two tolerances are judgement calls, not derived from data. The worst item is predicted too, but not scored. The expected direction is stated in advance: hardware comes out worse than predicted. A missed prediction does not fail the project, because passing depends only on the rules above.

To check the order yourself, compare [the prediction's commit](../../commit/61ce4e86bd45af4da9daf2c8cd95431339d42b2b) (16:54 UTC) with the `started` times in [results/jobs.json](results/jobs.json) (from 19:13 UTC). Those come from Quantum Inspire. Commit dates come from the author's PC, so they are not proof on their own.

### Why the 3-qubit prediction is a range

The 3-qubit circuits depend most on the two-qubit gate, and Tuna-9 does not publish how often that gate goes wrong. It does publish the error of a whole Bell state, which is partly caused by that gate. So the prediction runs from a pessimistic reading of that number to an optimistic one:

- **Low end:** the gate causes all of that Bell-state error, and the qubits keep their phase for the shorter of the two times that are published.
- **High end:** the gate adds nothing beyond what the qubits lose by themselves over time.
- **Best guess:** the gate causes 35% of it. That is the typical share on Tuna-17, another machine of the same lab, which publishes both numbers. It is only a rough guide: for single pairs of qubits there, the share ran from 12% to 140%. The best guess is written down but not scored.

**The range is wide.** With the numbers of 18 to 31 December 2026, it would typically have run from about 36% to 63%, with a best guess of 57%. A hit on such a range says less than a hit on one number, so the result also says how far it is from the best guess. A hit is also not the same as beating the classical 37.5%, because the low end is usually too low for that.

**How often would the range hold?** At 52 moments in those two weeks, the range was compared with a simulated result 1.5 hours later. This was simulation against simulation, not real hardware:

| If the unpublished gate error is | Inside the range | Beats the classical limit |
|---|---|---|
| typical (35% of the Bell-state error) | 50 to 52 of 52 | 47 to 50 of 52 |
| twice as high | 33 to 39 of 52 | 20 to 28 of 52 |
| as high as the whole Bell-state error | 16 to 23 of 52 | 5 to 8 of 52 |

Each cell has two numbers because the lab publishes two values for how long a qubit keeps its phase. The simulation also leaves out effects that are not published, such as qubits disturbing each other. You can [repeat this check yourself](#check-the-range-yourself).

## Try the simulator

You need Python 3.12 on Windows. No account is needed, and nothing is sent anywhere. In the project folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python run.py rehearse
.venv\Scripts\python run.py figures
```

`rehearse` checks all 14 circuits against theory, then goes through the prediction, noisy run and scoring on saved snapshots of two IBM machines. It takes about a minute or two, because it uses one seed instead of 16. In its tables, "Measured" means a second simulation, not hardware. `figures` redraws the diagrams and histograms in `images/`. The histograms now show the saved counts from Tuna-9.

### Check the range yourself

This repeats the check behind [the 3-qubit range](#why-the-3-qubit-prediction-is-a-range), and prints its numbers and its table:

```powershell
.venv\Scripts\python range_check.py
```

It takes about 4 minutes on 8 cores, and needs no login and no internet. The published numbers it starts from are saved in [data/](data/README.md).

## Tests and commits

```powershell
.venv\Scripts\python -m pip install --upgrade pip==26.3.1
git config core.hooksPath .githooks
.venv\Scripts\python -m pytest
```

The tests take a few minutes. They need no account, and network access is blocked while they run. The ones for Quantum Inspire's own tools talk to a made-up server on this PC with a made-up login, and are skipped until `.venv-qi` exists (next section).

The `git config` line switches on a check that blocks any commit holding something that looks like a login token, an IBM CRN, an email address or a Quantum Inspire user number. It has to be run once in each clone. `requirements.txt` lists the packages this project uses directly, and `requirements-lock.txt` fixes the version of every package. The two files with `qi` in their name do the same for Quantum Inspire's tools.

## Running it on Tuna-9

This is how the run of 2026-12-31 was done. It can't be repeated in this repo: its counts are final, so `predict` and `submit` now refuse.

### Once: Quantum Inspire's tools

You need a [Quantum Inspire](https://www.quantum-inspire.com/) account. Its tools get an environment of their own, so `.venv` stays as it is:

```powershell
py -3.12 -m venv --without-pip .venv-qi
.venv\Scripts\python -m pip --python .venv-qi install --only-binary :all: -r requirements-qi-lock.txt
```

### Logging in and out

`rehearse`, `submit` and `fetch` need a login, and only one of them can run at a time:

```powershell
.venv-qi\Scripts\qi login
```

Log out at the end of any day you logged in, also if you stopped, waited, or the run is not complete:

```powershell
.venv-qi\Scripts\qi logout
```

The login is saved in the `.quantuminspire` folder in your own home folder, never in the project. Keep that file, the output of these two commands and any token out of chats and screenshots.

### A day before: the rehearsal

1. Log in.
2. `.venv\Scripts\python tuna.py rehearse` asks the server what it makes of all 14 circuits for Tuna-9, without running them. Then it runs them on Quantum Inspire's own simulator, with the same code that sends the real jobs. It passes only if the counts match theory ([the marks](docs/decisions.md#the-rehearsal)).
3. Commit and push `results/rehearsal.json`, and log out.

### The run, all on one UTC day

1. `.venv\Scripts\python tuna.py predict` saves the prediction and the exact circuit texts. It takes a few minutes and needs no login.
2. Commit the new folder in `predictions/`, everything in one commit, and push it.
3. Log in. `.venv\Scripts\python tuna.py submit <prediction folder name>` checks everything, asks the server about the circuits again, and takes a **last look** at the newest numbers. Then it shows how much time is left, asks once, and sends the three jobs.
4. **Right after sending**, commit and push `results/`. That keeps the job IDs safe, and stops another copy of this repo from sending the run again.
5. `.venv\Scripts\python tuna.py fetch` saves the raw counts of every circuit that is done: in `results/jobs.json` exactly as they came, and in `results/counts.json` with only the digits of the item ([how an answer is read](docs/decisions.md#how-an-answer-is-read)). Commit and push `results/`.
6. `.venv\Scripts\python tuna.py report` prints the result for this README, and `.venv\Scripts\python run.py figures` redraws the histograms from the hardware counts.
7. Log out.

`submit` refuses if:

- anything it would send differs from the pushed commit that holds the prediction, or anything else but the log of last looks is uncommitted or unpushed;
- no rehearsal has passed with exactly the current sending code;
- the prediction is from another UTC day or was replaced, or this README does not list the predictions before it;
- the server would change what a circuit does or use a gate like `Rx` for it, or can't be asked;
- the last look fails: with the newest numbers the best guess no longer passes, a number is missing, or Tuna-9 is not ready or no longer fits the plan.

**If the last look fails,** wait and run `submit` again later that day. Every last look is saved in `results/looks.json`, and the result will say how many times we waited.

**If the day passes before anything is sent,** a new prediction can be made with `.venv\Scripts\python tuna.py predict --why "the reason"`, but only while no job is waiting or has returned counts. Earlier predictions stay in the repo, `predict` prints a list of them for this README, and only the newest one can be sent and scored.

**If some circuits return no counts,** `fetch` says which ones may be sent again: only those whose job is confirmed failed or cancelled, on the same day, after a new last look. Commit and push `results/`, then run the same `submit` command. If the day ends first, a test with a missing circuit is incomplete and gets no verdict.

**If a job is "completed" but gives no counts,** its circuit is not sent again. Run `fetch` again later, because it still saves counts that come late. If none come, the test stays incomplete, and the result in this README says why.

**If a circuit returns fewer than 4,096 shots,** its counts are final, and it is not sent again. The result in this README names it with its number of shots. With fewer than 1,000, its test can't pass.

### If sending to Tuna-9 is interrupted

`submit` prints these steps too:

Sending was interrupted. Every job that can run is saved in results/jobs.json, and no circuit is sent twice.

1. Run `.venv\Scripts\python tuna.py fetch`. It asks what became of every job.
2. Commit and push results/.
3. Run the same submit command again. It goes on with the jobs that never went out.

## The IBM code

The run was first planned as one job on an IBM machine. It moved to Tuna-9 because the IBM account asks for a payment card. The IBM code still works, and stays in the repo. In this repo its `predict` refuses now too, because there is only one hardware run.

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

### If sending to IBM is interrupted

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
| `tuna.py` | The Tuna-9 run: rehearsal, prediction, checks, sending and fetching |
| `chip.py`, `noise.py` | The circuits as Tuna-9 gets them, how an answer is read, and its published noise |
| `range_check.py`, [data/](data/README.md) | The check behind the numbers on the 3-qubit range, and the published numbers it starts from |
| `qi.py` | Everything that needs Quantum Inspire's own tools or a login, run in `.venv-qi` |
| `job.py`, `run.py` | The IBM job and its checks, and the commands around it |
| `report.py`, `figures.py` | The text, tables and images for this README |
| `private.py`, `.githooks/` | Keeping tokens, CRNs, email addresses and user numbers out of files and commits |
| [predictions/](predictions/), [results/](results/) | The prediction with the 14 circuit texts, and what Tuna-9 returned |
| [docs/decisions.md](docs/decisions.md) | Every rule, and why it was chosen |
| [docs/quantum-inspire.md](docs/quantum-inspire.md) | The facts about Tuna-9 and Quantum Inspire, with sources |
| [docs/research.md](docs/research.md) | The facts about IBM and Grover's search, with sources |

Released under the [MIT license](LICENSE).
