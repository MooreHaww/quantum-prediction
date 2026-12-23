# Decisions

Agreed on 2026-12-23. The facts behind these decisions, with sources, are in [research.md](research.md).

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

A test passes if **the result minus 3 standard errors is above the limit**.

| Test | Limit | Needed at 4,096 shots, at most |
|---|---|---|
| Bell: sum of the two correlation scores | 1 | about 1.07 |
| Grover, 2 qubits, worst item | 50% | about 52.4% |
| Grover, 3 qubits, worst item | 37.5% | about 39.8% |

- The worst item decides the pass. The average is reported but cannot rescue a bad item.
- Raw counts only. Nothing is corrected afterwards.
- The same rule applies to noisy simulation and hardware. If the noisy simulation fails, the hardware job is not sent.
- The README always shows the ideal value next to each measured value, so a pass is never read as matching the ideal.

## 4. Predicting the hardware result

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

> On a real IBM quantum computer, 3-qubit Grover found the marked item **X%** of the time, averaged over all 8 items (ideal 94.5%, best classical 37.5%, predicted Y%).

- The choice is fixed. A disappointing result does not move the headline to another number.
- The verdict sits beside it: passed or missed, decided by the worst item.
- It is always the hardware number. Until the job has run, the README says "hardware result pending".
- The line under it names the backend and run date, since this is one run on one machine. It also explains that "best classical" means two oracle calls plus a final guess, and that we build the answer into the oracle.

## 6. The single hardware job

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
