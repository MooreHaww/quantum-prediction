"""Tuna-9: our 14 circuits with only Ry, Rz and CZ gates, and the text that is sent (docs/decisions.md, section 7)."""

import json
import urllib.request
from math import degrees, pi

from qiskit.transpiler import CouplingMap, generate_preset_pass_manager

from circuits import SEED, SHOTS, all_circuits
from qi import CHECKED_STAGE, CIRCUITS_PER_JOB, OFFICIAL

NAME = "Tuna-9"
QUBITS = 9
TEXT = {"ry": "Ry", "rz": "Rz", "cz": "CZ"}  # the only gates that are ever sent
# what the transpiler may use: every gate of Tuna-9 except Rx, which is reported to turn the wrong way there.
# With a shorter list it picks angles that are not multiples of 45 degrees, and the server would round those
FITTING = ["cz", "ry", "rz", "h", "x", "y", "z", "s", "sdg", "t", "tdg", "id"]
REWRITE = {"h": [("rz", pi), ("ry", pi / 2)], "t": [("rz", pi / 4)], "tdg": [("rz", -pi / 4)]}

NEIGHBOURS = CouplingMap([(0, 1), (1, 0), (1, 2), (2, 1)])
READY = ["idle", "executing"]  # not while it is calibrated or measured, because its numbers are about to change


def row_circuits():
    """The 14 circuits on qubits 0-1-2 in a row. Which real qubits those are is chosen later."""
    fit = generate_preset_pass_manager(3, coupling_map=NEIGHBOURS, basis_gates=FITTING, seed_transpiler=SEED)
    circuits = []
    for circuit in fit.run(all_circuits()):
        rewritten = circuit.copy_empty_like()
        for s in circuit.data:
            for gate, angle in REWRITE.get(s.operation.name, []):
                getattr(rewritten, gate)(angle, s.qubits[0])
            if s.operation.name not in REWRITE:
                rewritten.append(s)
        circuits.append(rewritten)
    return circuits


def to_text(circuit, row):
    """The circuit in cQASM 3, Quantum Inspire's own language, on the real qubits in row."""
    lines = ["version 3.0", "", f"qubit[{QUBITS}] q", f"bit[{circuit.num_clbits}] b", ""]
    for s in circuit.data:
        name = s.operation.name
        qubits = [f"q[{row[circuit.find_bit(q).index]}]" for q in s.qubits]
        if name == "measure":
            lines.append(f"b[{circuit.find_bit(s.clbits[0]).index}] = measure {qubits[0]}")
        elif name == "barrier":
            lines += [f"barrier {q}" for q in qubits]
        elif name in TEXT:
            angle = f"({s.operation.params[0]:.10f})" if s.operation.params else ""
            lines.append(f"{TEXT[name]}{angle} {', '.join(qubits)}")
        else:
            raise ValueError(f"{circuit.name} holds a {name} gate, and only {', '.join(TEXT.values())} may be sent")
    return "\n".join(lines) + "\n"


def steps(circuit, row):
    """The circuit as [gate, qubits, angle in degrees or measured bit]. qi.py reads a text back in the same form."""
    found = []
    for s in circuit.data:
        name, value = s.operation.name, None
        qubits = [row[circuit.find_bit(q).index] for q in s.qubits]
        if name == "barrier":
            found += [[name, [q], None] for q in qubits]
            continue
        if name == "measure":
            value = circuit.find_bit(s.clbits[0]).index
        elif s.operation.params:
            value = round(degrees(s.operation.params[0]) % 360, 4) % 360
        found.append([TEXT.get(name, name), qubits, value])
    return found


def read_record(name):
    """What Quantum Inspire publishes about a machine: its state right now, limits, gates and connections. No login."""
    with urllib.request.urlopen(f"{OFFICIAL}/backend_types/", timeout=30) as answer:
        [record] = [r for r in json.load(answer)["items"] if r["name"] == name]
    return record


def chip_problems(record, row):
    """Why the chip can't take our circuits, going by its public record of this moment. An empty list means it can."""
    pairs = {frozenset(pair) for pair in record["topology"]}
    problems = []
    if record["status"] not in READY:
        problems.append(f"{NAME} is {record['status']}, not {' or '.join(READY)}")
    if record["max_number_of_shots"] < SHOTS:
        problems.append(f"{NAME} takes at most {record['max_number_of_shots']} shots, {SHOTS} needed")
    if record["max_jobs_per_batch_job"] < CIRCUITS_PER_JOB:
        problems.append(f"a job takes at most {record['max_jobs_per_batch_job']} circuits, {CIRCUITS_PER_JOB} needed")
    if record["nqubits"] != QUBITS:
        problems.append(f"{NAME} now has {record['nqubits']} qubits, not {QUBITS}")
    # the server check asks for the first of the server's steps, so that has to be the only one that does anything
    steps_taken = [stage for stage, passes in record["default_compiler_config"].items() if passes]
    problems += [f"the server check does not cover the server's {s} step" for s in steps_taken if s != CHECKED_STAGE]
    problems += [f"qubits {a}-{b} are not connected" for a, b in zip(row, row[1:]) if frozenset((a, b)) not in pairs]
    problems += [f"{NAME} does not list the gate {gate}" for gate in TEXT.values() if gate not in record["gateset"]]
    return problems
