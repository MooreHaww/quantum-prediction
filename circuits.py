"""The 14 circuits of the job, and what theory says each should give."""

from itertools import product
from math import asin, sin, sqrt

from qiskit import QuantumCircuit

SHOTS = 4096
SEED = 42
ITERATIONS = {2: 1, 3: 2}  # qubits -> Grover iterations, one oracle call each
ITEMS = {n: ["".join(bits) for bits in product("01", repeat=n)] for n in ITERATIONS}


def bell(name):
    qc = QuantumCircuit(2, name=name)
    qc.h(0)
    qc.cx(0, 1)
    if name == "bell-xx":
        qc.h([0, 1])
    qc.measure_all()
    return qc


def grover(marked):
    n = len(marked)
    # Qiskit puts qubit 0 on the right of a bitstring
    zeros = [q for q, bit in enumerate(reversed(marked)) if bit == "0"]
    qc = QuantumCircuit(n, name=f"grover-{marked}")

    def flip_phase_of_all_ones():
        qc.cz(0, 1) if n == 2 else qc.ccz(0, 1, 2)

    qc.h(range(n))
    for _ in range(ITERATIONS[n]):
        # oracle: flip the phase of the marked item
        if zeros:
            qc.x(zeros)
        flip_phase_of_all_ones()
        if zeros:
            qc.x(zeros)
        # diffuser: reflect about the average
        qc.h(range(n))
        qc.x(range(n))
        flip_phase_of_all_ones()
        qc.x(range(n))
        qc.h(range(n))
    qc.measure_all()
    return qc


def all_circuits():
    return [bell("bell-zz"), bell("bell-xx")] + [grover(item) for n in ITEMS for item in ITEMS[n]]


def ideal_success(n):
    """Chance that ideal Grover on n qubits returns the marked item."""
    return sin((2 * ITERATIONS[n] + 1) * asin(1 / sqrt(2**n))) ** 2


def classical_limit(n):
    """Best classical success with the same oracle calls plus one final guess."""
    return (ITERATIONS[n] + 1) / 2**n


def ideal_distribution(name):
    if name.startswith("bell"):
        return {"00": 0.5, "01": 0, "10": 0, "11": 0.5}
    marked = name.removeprefix("grover-")
    n = len(marked)
    success = ideal_success(n)
    return {item: success if item == marked else (1 - success) / (2**n - 1) for item in ITEMS[n]}
