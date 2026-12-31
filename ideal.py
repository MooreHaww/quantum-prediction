"""Ideal-simulator checks: the circuits must equal theory (docs/decisions.md, section 3)."""

from qiskit import QuantumCircuit
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Statevector

from circuits import SEED, SHOTS, ideal_distribution

EXACT_TOLERANCE = 1e-9
BELL_SPLIT_TOLERANCE = 0.04
GROVER_3_TOLERANCE = 0.02


def compact(circuit):
    """The same circuit on only the qubits it uses, so a 156-qubit one can be simulated exactly."""
    steps = [s for s in circuit.data if s.operation.name != "barrier"]
    used = sorted({circuit.find_bit(q).index for s in steps for q in s.qubits})
    small = QuantumCircuit(len(used), name=circuit.name, global_phase=circuit.global_phase)
    for register in circuit.cregs:
        small.add_register(register)
    for s in steps:
        qubits = [used.index(circuit.find_bit(q).index) for q in s.qubits]
        small.append(s.operation, qubits, [circuit.find_bit(c).index for c in s.clbits])
    return small


def exact_probabilities(circuit):
    small = compact(circuit)
    gates = small.copy_empty_like()
    qubit_of_clbit = {}
    for s in small.data:
        if s.operation.name == "measure":
            qubit_of_clbit[small.find_bit(s.clbits[0]).index] = small.find_bit(s.qubits[0]).index
        else:
            gates.append(s)
    measured = [qubit_of_clbit[c] for c in sorted(qubit_of_clbit)]
    return Statevector(gates).probabilities_dict(qargs=measured)


def ideal_problems(circuits):
    """Everything that differs from theory. An empty list means all checks pass."""
    problems = []
    for circuit in circuits:
        name = circuit.name
        theory = ideal_distribution(name)

        exact = exact_probabilities(circuit)
        for item, expected in theory.items():
            if abs(exact.get(item, 0) - expected) > EXACT_TOLERANCE:
                problems.append(f"{name}: exact chance of {item} is {exact.get(item, 0):.6f}, theory {expected:.6f}")

        job = StatevectorSampler(seed=SEED).run([compact(circuit)], shots=SHOTS)
        counts = job.result()[0].data.meas.get_counts()
        if not sampled_ok(name, counts, theory):
            problems.append(f"{name}: sampled counts {counts} do not match theory")
    return problems


def sampled_ok(name, counts, theory, shots=SHOTS):
    if name.startswith("bell"):
        only_matching = set(counts) <= {"00", "11"}
        return only_matching and abs(counts.get("00", 0) / shots - 0.5) <= BELL_SPLIT_TOLERANCE
    marked = name.removeprefix("grover-")
    if len(marked) == 2:
        return counts == {marked: shots}
    return abs(counts.get(marked, 0) / shots - theory[marked]) <= GROVER_3_TOLERANCE
