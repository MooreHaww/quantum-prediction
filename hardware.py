"""Fitting the circuits to a machine, checking them, and running them."""

import sys

from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import IBMBackend, SamplerV2
from qiskit_ibm_runtime.fake_provider.fake_backend import FakeBackendV2

from circuits import SEED, SHOTS, all_circuits

MAX_TWO_QUBIT_DEPTH = 40
MAX_EXECUTION_SECONDS = 60


def transpile_for(backend):
    pass_manager = generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=SEED)
    return pass_manager.run(all_circuits())


def two_qubit_depth(circuit):
    return circuit.depth(lambda s: s.operation.name != "barrier" and len(s.qubits) == 2)


def circuit_problems(circuits, backend):
    """Checks 3 and 4 of the rehearsals. An empty list means the circuits can be sent."""
    problems = []
    for circuit in circuits:
        for s in circuit.data:
            name, qubits = s.operation.name, tuple(circuit.find_bit(q).index for q in s.qubits)
            if name != "barrier" and not backend.target.instruction_supported(name, qubits):
                problems.append(f"{circuit.name}: {backend.name} has no {name} on {qubits}")
        depth = two_qubit_depth(circuit)
        three_qubits = circuit.name.startswith("grover-") and len(circuit.name.removeprefix("grover-")) == 3
        if three_qubits and depth > MAX_TWO_QUBIT_DEPTH:
            problems.append(f"{circuit.name}: two-qubit depth {depth} is over {MAX_TWO_QUBIT_DEPTH}")
        if not three_qubits and depth == 0:
            problems.append(f"{circuit.name}: no two-qubit gates left, so it tests nothing")
    return problems


def make_sampler(mode, seed=None, real=False):
    """The one place the job settings live, for simulated and real runs alike.

    Handing the sampler a live machine submits a real job, so that has to be asked for.
    """
    if not isinstance(mode, IBMBackend if real else (AerSimulator, FakeBackendV2)):
        raise ValueError("a real job needs a live machine and real=True, anything else needs a known simulator")
    if real and "pytest" in sys.modules:
        raise RuntimeError("a real job can never be started from a test")
    sampler = SamplerV2(mode=mode)
    sampler.options.max_execution_time = MAX_EXECUTION_SECONDS
    sampler.options.dynamical_decoupling.enable = False
    sampler.options.twirling.enable_gates = False
    sampler.options.twirling.enable_measure = False
    if seed is not None:
        sampler.options.simulator.seed_simulator = seed
    return sampler


def simulate(backend, circuits, seed):
    """Run the circuits here, with a noise model built from the machine's calibration."""
    sampler = make_sampler(AerSimulator.from_backend(backend), seed=seed)
    return read_counts(sampler.run(circuits, shots=SHOTS).result(), circuits)


def read_counts(result, circuits):
    """Results come back in the order the circuits were sent."""
    return {c.name: r.data.meas.get_counts() for c, r in zip(circuits, result, strict=True)}
