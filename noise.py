"""Tuna-9's published numbers, and what our circuits should give with that much noise (docs/decisions.md, section 7)."""

import json
import re
import time
import urllib.request

from qiskit.circuit import Delay, Measure, Parameter
from qiskit.circuit.library import CZGate, RYGate, RZGate
from qiskit.providers import BackendV2, Options, QubitProperties
from qiskit.transpiler import InstructionProperties, PassManager, Target
from qiskit.transpiler.passes import ALAPScheduleAnalysis, PadDelay
from qiskit_aer.noise import pauli_error

from chip import NAME, NEIGHBOURS
from hardware import simulate
from prediction import average_counts
from rules import score

DASHBOARD = "https://monitoring.qutech.support/api/public/dashboards/9442d29aaa594366a15c97e36da35bab/panels/{}/query"
PANELS = {"t1": 2, "t2_ramsey": 4, "t2_echo": 6, "start": 8, "readout": 10, "one_qubit": 18, "bell": 20}
HOURS = 6
NS, US = 1e-9, 1e-6
RY_TIME, RZ_TIME, CZ_TIME = 20 * NS, 4 * NS, 60 * NS  # from the dashboard

# the CZ error is not published, so it is read as a share of the pair's Bell-state error. T2 is published in two ways
CASES = {"low": (1.0, "t2_ramsey"), "best_guess": (0.35, "t2_echo"), "high": (0.0, "t2_echo")}


def read_dashboard():
    """The last 6 hours of every number on Tuna-9's public dashboard, minute by minute. No login."""
    now = round(time.time() * 1000)
    ask = {"intervalMs": 60_000, "maxDataPoints": 1000,
           "timeRange": {"from": str(now - HOURS * 3_600_000), "to": str(now)}}
    history = {}
    for name, panel in PANELS.items():
        request = urllib.request.Request(
            DASHBOARD.format(panel), json.dumps(ask).encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=30) as answer:
            history[name] = read_panel(json.load(answer))
    return history


def read_panel(answer):
    """One chart as {qubit or pair: its values, oldest first}."""
    series = {}
    for frame in answer["results"]["A"]["frames"]:
        label = frame["schema"]["fields"][1]["config"]["displayNameFromDS"]  # "q3", or "q3q1" for a pair
        series["-".join(sorted(re.findall(r"\d+", label)))] = [v for v in frame["data"]["values"][1] if v is not None]
    return series


def newest(values):
    return values[-1]


def numbers(history, pick):
    """One value for each qubit and pair: times in µs, errors as fractions.

    The dashboard repeats a value until the next measurement, so a line that never changes was not measured.
    That, and an impossible value, is left out.
    """
    found = {}
    for name, series in history.items():
        is_time = name.startswith("t")
        found[name] = {}
        for label, values in series.items():
            value = pick(values) if len(set(values)) > 1 else -1
            if 0 < value if is_time else 0 <= value < 100:
                found[name][label] = value if is_time else value / 100
    return found


def rows(found):
    """Every three qubits in a row that have all their numbers, in both directions."""
    known = set.intersection(*(set(found[name]) for name in PANELS if name != "bell"))
    pairs = [pair.split("-") for pair in found["bell"] if set(pair.split("-")) <= known]
    steps = sorted((int(a), int(b)) for pair in pairs for a, b in (pair, pair[::-1]))
    return [(a, b, c) for a, b in steps for b2, c in steps if b == b2 and a != c]


class Machine(BackendV2):
    """Three Tuna-9 qubits in a row with their published errors, for the simulator only."""

    max_circuits = None

    def __init__(self, found, row, case):
        super().__init__(name=f"{NAME} ({case})")
        cz_share, t2 = CASES.get(case, case)  # a name, or a share and a T2 of its own
        names = [str(q) for q in row]
        self.start_errors = [found["start"][q] for q in names]
        self._target = Target(num_qubits=3, dt=NS, qubit_properties=[
            QubitProperties(t1=found["t1"][q] * US, t2=min(found[t2][q], 2 * found["t1"][q]) * US) for q in names
        ])

        def each_qubit(duration, errors):
            return {(i,): InstructionProperties(duration, error) for i, error in enumerate(errors)}

        def cz_error(a, b):
            return cz_share * found["bell"]["-".join(sorted([names[a], names[b]]))]

        angle = Parameter("angle")
        self._target.add_instruction(RYGate(angle), each_qubit(RY_TIME, [found["one_qubit"][q] for q in names]))
        self._target.add_instruction(RZGate(angle), each_qubit(RZ_TIME, [0, 0, 0]))
        self._target.add_instruction(
            CZGate(), {pair: InstructionProperties(CZ_TIME, cz_error(*pair)) for pair in NEIGHBOURS.get_edges()}
        )
        self._target.add_instruction(Measure(), each_qubit(0, [found["readout"][q] for q in names]))
        self._target.add_instruction(Delay(Parameter("t")), dict.fromkeys([(0,), (1,), (2,)]))

    @property
    def target(self):
        return self._target

    @classmethod
    def _default_options(cls):
        return Options()

    def run(self, *args, **kwargs):
        raise RuntimeError("this only describes Tuna-9 for the simulator")


def with_waiting_and_start_errors(circuit, machine):
    """Write in the waiting times, with every gate as late as possible, and the chance that a qubit starts wrong."""
    timed = PassManager([ALAPScheduleAnalysis(target=machine.target), PadDelay(target=machine.target)]).run(circuit)
    full = timed.copy_empty_like()
    for qubit, error in enumerate(machine.start_errors):
        full.append(pauli_error([("X", error), ("I", 1 - error)]).to_instruction(), [qubit])
    for s in timed.data:
        full.append(s)
    return full


def simulated(found, row, case, circuits, seeds):
    """The average counts over the seeds, for one reading of what the dashboard does not say."""
    machine = Machine(found, row, case)
    prepared = [with_waiting_and_start_errors(c, machine) for c in circuits]
    return average_counts([simulate(machine, prepared, seed) for seed in seeds])


def best_row(found, circuits, seeds):
    """The three qubits in a row with the highest best guess for the 3-qubit average."""
    three = [c for c in circuits if c.num_clbits == 3]

    def best_guess(row):
        return score(simulated(found, row, "best_guess", three, seeds))["grover-3"]["average"]

    return max(rows(found), key=best_guess)
