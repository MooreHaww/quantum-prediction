# Decisions

Agreed on 2026-12-23. The facts behind these decisions, with sources, are in [research.md](research.md).

**Changed on 2026-12-31:** the hardware run moves from IBM to Tuna-9. Section 7 says what that changes in sections 2 and 4 to 6, and why. On the same day, the pass rule in section 3 became stricter: every item must beat the limit, not only the one found least often, and every circuit needs at least 1,000 shots. Section 1 stays as it is.

**What cannot change**
- The pass criteria are fixed and committed before the hardware run. If the hardware misses one, the README says so and the criterion stays.
- The prediction and its tolerances do not change after the prediction is committed.

## 1. What each test must prove

| Test | Must prove | Does not prove |
|---|---|---|
| Bell state | The two qubits are entangled, not only correlated | It is not a loophole-free test of quantum nonlocality |
| Grover | The marked item is found more often than any classical strategy could manage with the same number of oracle calls | It is not a practical speedup: we build the answer into the oracle |

**Bell** uses two circuits: one measured normally, one with an extra H on each qubit before measuring. Each gives a correlation score: the share of matching results (`00`, `11`) minus the share of non-matching results (`01`, `10`). If the two scores add up to more than 1, the qubits are entangled. A perfect Bell state scores 2.

**Grover's classical limit** is (k+1)/N, for k oracle calls plus one final guess among N items. It holds across all items, not for one chosen item, which is why every item is tested.

## 2. Grover sizes and marked items

**Changed on 2026-12-31 for Tuna-9:** three jobs instead of one. See section 7.

- Both sizes: 2 qubits with 1 iteration, and 3 qubits with 2 iterations.
- All 12 possible items (4 + 8) run on the ideal simulator and on hardware, in the same single job.
- Report the average and the worst item for each size.
- `10` and `110` are the examples for circuit diagrams and histograms. Neither is a palindrome, so a reversed-qubit mistake would show.

## 3. What "matches theory" means

### Ideal simulator: must equal theory

| Check | Bell | Grover, 2 qubits | Grover, 3 qubits |
|---|---|---|---|
| Exact probabilities, within 0.000000001 | `00` and `11` at 50% each, in both circuits | marked item 100% | marked item 94.53% (121/128) |
| Sampled, 4,096 shots, fixed seed | no `01` or `10`; `00` within 4 points of 50% | every shot is the marked item | within 2 points of 94.53% |

### Noisy simulation and hardware: must beat the limit

A test passes if **the result, minus 3 standard errors, is above the limit**. Grover has one result for each item, and **every item, minus 3 of its own standard errors, must be above the limit**. In every test, **each circuit needs at least 1,000 shots**. With fewer, it can't count as passing, so its test can't pass.

| Test | Limit | Needed at 4,096 shots, at most |
|---|---|---|
| Bell: sum of the two correlation scores | 1 | about 1.07 |
| Grover, 2 qubits, every item | 50% | about 52.4% |
| Grover, 3 qubits, every item | 37.5% | about 39.8% |

- The average is reported but cannot rescue a bad item.
- The worst item is the one with the least left after subtracting its 3 standard errors. If that one passes, they all do.
- **Changed on 2026-12-31**, before any prediction or hardware result existed. Until then, only the item found least often had to be above the limit. **Reason:** Tuna-9 could return fewer shots for some circuits. An item found more often, but in far fewer shots, could then miss the limit while the test still passed. If all items have the same number of shots, both rules give the same verdict.
- **Added on 2026-12-31**, also before any prediction or hardware result existed: the minimum of 1,000 shots. **Reason:** with only a few shots, the standard error says little. For one hit in one shot it is 0, so that would have counted as beating the limit. The number 1,000 is a judgement call, not derived from data.
- If every circuit of a test returned counts, but one has too few shots, the test is missed, not incomplete, because those counts are final. They are still saved and shown, the circuit is not sent again (section 7), and the prediction is still scored.
- Raw counts only. Nothing is corrected afterwards.
- The same rule applies to noisy simulation and hardware. If the noisy simulation fails, the hardware job is not sent.
- The README always shows the ideal value next to each measured value, so a pass is never read as matching the ideal.

## 4. Predicting the hardware result

**Changed on 2026-12-31 for Tuna-9:** the 3-qubit prediction is a range, and the noise model is built from Tuna-9's public numbers. See section 7.

The hardware result is predicted by simulating with a noise model built from the chosen backend's current calibration. The real job runs the same day.

| Prediction | Hit if hardware is within |
|---|---|
| Grover, average for each size | 5 percentage points |
| Bell, sum of the two correlation scores | 0.10 |

The tolerances are judgement calls, not derived from data.

- The worst item is predicted and reported, but not scored.
- Expected direction, stated in advance: hardware comes out worse than predicted.
- The committed prediction is never replaced. If the calibration changed before the job started, a second simulation may be added, labelled as made afterwards. The original still decides hit or miss.
- The transpiled circuits are saved with the prediction, and those exact circuits are sent to the hardware.
- A missed prediction is reported in the README. It is not a project failure: section 3 decides pass or fail.

### Each prediction is an average over 16 seeds

The noisy simulation is run once for each of 16 fixed seeds: 0 to 11, 13, 14, 15 and 42. The prediction is the average of the 16 sets of counts.

- **Changed on 2026-12-23**, before any prediction or hardware result existed. Until then, a prediction was one simulation with seed 42.
- **Reason:** one seed adds luck. On the `ibm_kingston` snapshot, the 3-qubit average ranged from 85.7% to 87.1% over these 16 seeds, and seed 42 happened to give the highest, about 0.9 points above their mean. Hardware is expected to come out worse than predicted, so a high prediction leans towards a miss.
- **Unchanged:** the tolerances and the pass rules. The counts are averaged, not added up, so the 3 standard errors are still those of 4,096 shots.
- Rehearsals use one seed, because they test the steps and their result is not kept.

### If the day passes before the job is sent

- A new dated prediction may be made, but only while no job has returned counts and no job is pending. A job that ended without counts does not block it.
- Every earlier prediction stays committed, and is never edited or deleted.
- The README lists the earlier predictions and says why each new one was needed.
- Only the prediction in force for the job is scored. The one in force is the newest, and only that one can be sent.
- On the same day, a second prediction is allowed only for changing to the other machine (section 6).

### Before the first commit and push

1. **Commit email.** Must be the GitHub no-reply address. Checked on 2026-12-23: this repo uses it, nothing overrides it, and there were no commits yet.
2. **Security check.** The security-and-hardening check, covering the whole git history, must pass before the first push.
3. **Push.** The user pushes, to a public repo, before the job is submitted.

## 5. README headline

**Changed on 2026-12-31 for Tuna-9:** the wording, not the choice of number. See section 7.

> On a real IBM quantum computer, 3-qubit Grover found the marked item **X%** of the time, averaged over all 8 items (ideal 94.5%, best classical 37.5%, predicted Y%).

- The choice is fixed. A disappointing result does not move the headline to another number.
- The verdict sits beside it: passed or missed, by the rule in section 3.
- It is always the hardware number. Until the job has run, the README says "hardware result pending".
- The line under it names the backend and run date, since this is one run on one machine. It also explains that "best classical" means two oracle calls plus a final guess, and that we build the answer into the oracle.

## 6. The single hardware job

**Changed on 2026-12-31:** the run on Tuna-9 is three jobs, see section 7. This section now only describes the IBM code, which stays in the repo.

| Part | Decision |
|---|---|
| Circuits | 14 in one job: 2 Bell, 4 two-qubit Grover, 8 three-qubit Grover |
| Shots | 4,096 per circuit |
| Estimated use | About 22 s by IBM's quick formula: 2 + 0.00035 × 14 × 4,096. That is under 4% of the free 600 s |
| `max_execution_time` | 60 s. A job over the cap is cancelled, so a tight cap could itself waste the run |
| Error suppression | Dynamical decoupling and twirling explicitly off |
| Backend | `ibm_kingston` or `ibm_fez`, chosen as below |

### Choosing the backend

Before committing the prediction, compare the **current** calibration of `ibm_kingston` and `ibm_fez`: median two-qubit error and median readout error. Pick the better one, and record the numbers and the reason with the prediction.

If the two numbers disagree, the lower median two-qubit error wins, because the 3-qubit circuits use about 32 to 40 two-qubit gates but only 3 readouts.

After the prediction is committed, changing backend means a new prediction for the other machine, committed and pushed first.

### Free rehearsals

The saved snapshots, `FakeKingston` and `FakeFez`, are used only here, never to choose the backend or make the prediction. Both must pass:

1. All 14 circuits pass the ideal checks in section 3.
2. A full rehearsal goes through the same steps as the real job, including reading the counts and applying the pass rules.
3. The circuits use only the machine's own gates, and the 3-qubit ones have a two-qubit depth of 40 or less.
4. The 2-qubit circuits still contain two-qubit gates, so the optimizer has not simplified the test away.

### Checks on the saved circuits for the live machine

The rehearsals use circuits transpiled for the snapshots, not the ones that are sent. So before the prediction is committed, the saved circuits for the chosen backend must also pass:

1. The ideal-simulator checks in section 3.
2. The 3-qubit circuits have a two-qubit depth of 40 or less, and all circuits use only the machine's own gates.
3. The 2-qubit circuits still contain two-qubit gates.

### Right before submitting

- The prediction is committed and pushed.
- The noisy simulation passes section 3.
- The backend is running, and at least 60 s of free time is left.
- The user gives the final go-ahead.

### Saving the job

- Write the job ID to a file as soon as it is returned, with the circuit order, backend and submission time.
- Never save the token or the instance CRN in the repo, because it is public.
- If a job ID is already saved, refuse to submit again.
- Save the raw counts to the repo when the job finishes.

### Rerun rule

Once counts come back, that result is final, however bad it is. Resubmitting is allowed only if the job returned no counts, and the README must mention it.

## 7. The hardware run on Tuna-9

Agreed on 2026-12-31, before any prediction or hardware result existed. The facts, with sources, are in [quantum-inspire.md](quantum-inspire.md).

- **Changed:** the run moves from IBM to Tuna-9, a 9-qubit machine built by QuTech in Delft and offered through Quantum Inspire. **Reason:** the IBM account asks for a payment card.
- **Changed:** every item must beat the limit, not only the one found least often, and every circuit needs at least 1,000 shots. Section 3 has both rules, with the reasons.
- **Unchanged:** what each test must prove, the limits, the 3 standard errors, 4,096 shots per circuit, raw counts, the 16 seeds, one prediction per day, and the tolerances for Bell (0.10) and 2 qubits (5 points).
- The IBM code and its commands stay in the repo. The Tuna-9 run has its own command, `tuna.py`.

### The 3-qubit prediction is a range

**Changed:** for 3 qubits, the prediction is a range instead of one number with a tolerance of 5 points. **Reason:** Tuna-9 does not publish the error of its two-qubit gate (CZ), and each 3-qubit circuit has 39 of them. It only publishes how far a two-qubit Bell state is from perfect, which holds other errors too. It also publishes T2, how long a qubit keeps its phase, in two ways.

| | CZ error | T2 |
|---|---|---|
| Low end | the whole Bell-state error | Ramsey, the shorter one |
| Best guess | 35% of the Bell-state error, the typical share on Tuna-17, which publishes both | echo |
| High end | nothing beyond T1 and T2 | echo |

- It is a hit only if the measured average lands inside the range. There is no extra margin.
- The best guess is written down too, but not scored. The README says how far the measured average is from it.
- The 35% is only a rough guide. Over Tuna-17's 24 pairs, the share ran from 12% to 140%. So the low end is pessimistic, but not the worst that is possible.
- Each published number goes in as its median over the last 6 hours. The dashboard repeats a value until the next measurement, so a number that did not change in those 6 hours was not measured, and is not used.
- Bell and the 2-qubit average keep one number each, the best guess, with their own tolerances.
- A hit and beating the classical limit are separate verdicts.
- The range is wide, typically 28 points. The README says so, and says how often it would hold if the CZ error is typical, or higher. Those numbers come from [range_check.py](../range_check.py), which makes the range at 52 moments between 18 and 31 December 2026. The dashboard values it needs are saved in [data/](../data/README.md), so anyone can repeat it without a login.

### Which qubits, and when to send

- The three qubits in a row with the highest best guess for the 3-qubit average, out of all rows with numbers from the last 6 hours. Both directions of a row are tried.
- The best guess must pass every pass rule. The low end may miss one, and then the prediction says so before the run.
- **Last look:** right before sending, the best guess from the newest numbers must pass every rule too. If not, we wait. The committed prediction does not change.
- We also wait if the dashboard can't be read, if one of the three qubits has no number from the last 6 hours, or if Tuna-9 is neither idle nor running someone's job. While it is being calibrated or measured, its numbers are about to change.
- Every last look is logged in `results/looks.json` with its time, numbers and result, including the ones that stop us. The README reports how many times we waited. That log is the only file that may be uncommitted when we send.
- A last look counts for 10 minutes.
- A day is a UTC day. It limits sending, not waiting in the queue. Nothing is sent in the last 5 minutes of a day, because sending everything takes a moment. `submit` shows the time left and the local deadline.

### Three jobs count as one run

**Changed:** three jobs instead of one. **Reason:** Quantum Inspire takes at most 5 circuits per job.

| Job | Circuits |
|---|---|
| 1 | `bell-zz`, `bell-xx`, `grover-00`, `grover-01`, `grover-10` |
| 2 | `grover-11`, `grover-000`, `grover-001`, `grover-010`, `grover-011` |
| 3 | `grover-100`, `grover-101`, `grover-110`, `grover-111` |

- One confirmation sends all three, back to back. Every ID is saved before anything is queued.
- If sending is cut off, the next `submit` goes on with the jobs that never went out, after a new last look. No command of this project cancels a job.
- Only one command with the login can run at a time. Two could overwrite each other's job IDs, and then send a circuit twice.
- A circuit that returns counts is final, even with fewer than 4,096 shots. The result names each such circuit with its number of shots. With fewer than 1,000, its test can't pass (section 3).
- Shots that can't be read stay in the raw counts and count as wrong.
- Only a circuit without counts may be sent again, and only after its earlier job is confirmed failed or cancelled, never while that job is waiting or running. It is the same saved circuit, on the same day, after a new last look.
- If a job is "completed" but holds no counts, its circuit is not sent again. `fetch` still saves its counts if they come late. If none come, the test stays incomplete, and the README says why. As in section 4, such a job does not block a prediction on a later day. **Reason:** running a completed job again could look like a second try.
- If an earlier job still returns counts, those are the ones that count.
- The README lists every extra job.
- If the day ends first, a test with a missing circuit is **incomplete** and gets no verdict. The other tests still count.

### Headline for Tuna-9

> On Tuna-9, a real 9-qubit quantum computer built by QuTech in Delft, 3-qubit Grover found the marked item **X%** of the time, averaged over all 8 items (ideal 94.5%, best classical 37.5%, predicted before the run: A% to B%).
>
> **Beats the classical limit:** yes or no. What decides it: every one of the 8 items needs at least 1,000 shots and, minus 3 of its own standard errors, must be above 37.5%. By that measure, the worst item is `abc`: found W% of the time, which leaves V%.
>
> **Inside the predicted range:** yes or no, D points above or below the best guess of G%.

- "Predicted before the run" links to the commit that holds the prediction.
- If any of the 8 items has fewer than 1,000 shots, the second line also names its circuit, with its number of shots.
- A smaller line under it gives the date, the three qubits, that it ran through Quantum Inspire, and what "best classical" means.
- As in section 5, the headline never moves to another number. If the 3-qubit test is incomplete, it says so instead of giving a number.

### What exactly is sent

- **Only `Ry`, `Rz` and `CZ` gates.** `Rx` is reported to turn the wrong way on Tuna-9. Any other gate is refused.
- **The exact text of all 14 circuits is committed and pushed together with the prediction.** `submit` refuses if anything it would send differs from that commit. The README links to the texts next to the diagrams, which show the circuits before they are fitted to the machine.
- **Every qubit is measured into the bit with its own number.** The reason is under [How an answer is read](#how-an-answer-is-read).
- **The lab's own reader must see what we simulated:** the same gates, qubits, order and measurements. This check runs on this PC.
- **The server check is required before every sending.** Quantum Inspire's server prepares all 14 circuits for Tuna-9 without running them. Nothing is sent if this check is not available, or if any of these is not true:
  - What comes back does the same as what we sent, on the same qubits, with each result bit from the same qubit. How it is written may differ.
  - It has the same CZ gates between the same qubits.
  - No gate in it turns a qubit around x, as `Rx` and `H` do.
  - The public record of Tuna-9 lists only one server step that changes circuits: replacing gates ("decomposition"). That is the step this check covers.
- `.venv-qi`, a separate environment, holds Quantum Inspire's own tools. It only checks, sends and fetches. Simulation, prediction and scoring stay in `.venv`, which does not change. **Reason:** what is tested stays as it is, and only one small file, `qi.py`, uses the login.

### How an answer is read

**Added on 2026-12-31,** after the first rehearsal did not pass. No prediction or hardware result existed yet.

An answer is a string of zeros and ones. Its places are counted from the right, starting at 0. What a place stands for depends on the machine:

| Machine | Place 4 is | Source |
|---|---|---|
| Tuna-9 | bit 4, as the circuit assigns it | Quantum Inspire's page on the Tuna chips, under [Result format](https://www.quantum-inspire.com/kbase/tuna-operational-specifics/), read on 2026-12-31 |
| QX emulator | qubit 4, whatever the circuit assigns | Its source code: [a result goes to the place of its qubit](https://github.com/QuTech-Delft/qx-simulator/blob/0.11.0/include/qx/quantum_state.hpp#L78-L79), and [only that record is handed over](https://github.com/QuTech-Delft/qx-simulator/blob/0.11.0/python/qxelarator.i#L33-L36) |

[An independent test](https://github.com/hirokisnd/tuna-benchmark/blob/452b3748ae227a3d052c088ac54143d4cadb398f/README.md#bit-order-on-the-qx-emulator) on 2026-12-25 ran the same circuit on both machines and found the same difference. We have not tried it on Tuna-9 ourselves.

- **Changed:** every qubit is measured into the bit with its own number, so qubit 4 always goes to bit 4. Before, it could go to bit 0. **Reason:** now both machines give the same string, so the rehearsal tests how the real answers are read.
- The item's digits, from right to left, are the qubits in the order in which the circuit's text measures them.
- An answer with a 1 at a qubit that is not measured, or with anything but zeros and ones, can't be read. It counts as wrong.
- `results/jobs.json` keeps every answer as it came. `results/counts.json` holds the same counts with only the item's digits.

### The rehearsal

Before the real day, every step that needs the login is done once without the real machine. The server check for Tuna-9 runs first. Then all 14 circuits go to Quantum Inspire's own simulator, the QX emulator, with 2,048 shots each, the most it takes. The code that sends and fetches is the code of the real run. **Reason:** that code is our own, and the real run happens only once.

The rehearsal passes only if all of this is true. The marks are those of the ideal simulator in section 3, fixed here before the first rehearsal.

| Part | Mark |
|---|---|
| Server check for Tuna-9 | all 14 circuits come back doing the same |
| Every circuit | exactly 2,048 shots come back, and all can be read |
| Bell, both circuits | no `01` or `10`; `00` within 4 points of 50% |
| Grover, 2 qubits | every shot is the marked item |
| Grover, 3 qubits | the marked item within 2 points of 94.53% |

- **The first rehearsal, on 2026-12-31, did not pass.** The server check was fine, but no answer could be read, because we expected the simulator to order them by bit. The marks did not change. [Its record](../tests/rehearsal-2026-12-31.json) is kept, and a test compares our made-up simulator with it.
- `submit` refuses until a rehearsal has passed with exactly the code that would send now.
- A correct rehearsal misses these marks by bad luck about once in 700 times. It may be repeated, because no real result is involved, but the marks stay.

### What was considered instead

| Decision | The other option | Why not |
|---|---|---|
| Tuna-9 | Wait for another chip of the same lab | Tuna-5 and Tuna-17 are offline, Tuna-17 for several weeks to months |
| A range for 3 qubits | One number with a tolerance of 10 points | With a CZ error twice the typical one, it held at only 10 of 49 moments |
| A range for 3 qubits | Measure the CZ error first, with a small extra job | More circuits and more rules, and still only good to about 10 points, because the chip drifts |
| Send when the best guess passes | Wait until the low end passes too | It passed at only 4 of 49 moments |
| Send again on the same day only | Send missing circuits the next day | One result would mix two days |
| A "completed" circuit without counts is not sent again | Send it again on the same day | It could look like a second try, and its counts may only be late |
| Only `Ry`, `Rz` and `CZ` | Leave out only `Rx`, and keep `H` | The result would depend on how the server breaks down `H` |
| Measure every qubit into the bit with its own number | Read each machine's answers in its own order | The rehearsal would not test how the real answers are read |
| Send the committed texts with Quantum Inspire's login tool | Its Qiskit plugin | It needs Qiskit below 2.4, and this project uses 2.6.3. It would also write the texts again while sending |

The 49 moments are from a first check while planning, on the same two weeks of dashboard values, all simulated. It was done before the final code existed, and its script is not in the repo. The numbers in the README are from [range_check.py](../range_check.py), which uses the final code, at 52 moments. There, the low end passed only once.

### Keeping the login out of the repo

- Every command that uses the login is run by the user: `rehearse`, `submit` and `fetch`.
- The login stays in Quantum Inspire's own file in the user's home folder. No code of this project opens that file itself, or prints or saves a token.
- Only a fixed list of fields is saved from an answer: job IDs, circuit names, times, states, shots and counts. A whole answer also holds account details, so it is never saved.
- The commit check also blocks Quantum Inspire tokens, user numbers and email addresses.
- Log out at the end of any day with a login, also after stopping, waiting or an incomplete run. Every command that uses the login ends with that reminder.
