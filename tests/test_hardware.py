import pytest
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import IBMBackend
from qiskit_ibm_runtime.fake_provider import FakeFez, FakeKingston

from circuits import SHOTS, all_circuits
from hardware import circuit_problems, make_sampler, read_counts, transpile_for, two_qubit_depth
from ideal import ideal_problems
from rules import score


@pytest.fixture(scope="module", params=[FakeKingston, FakeFez], ids=["kingston", "fez"])
def machine(request):
    backend = request.param()
    return backend, transpile_for(backend)


def test_transpiled_circuits_pass_every_check(machine):
    backend, circuits = machine
    assert [c.name for c in circuits] == [c.name for c in all_circuits()]
    assert circuit_problems(circuits, backend) == []
    assert ideal_problems(circuits) == []


def test_a_gate_the_machine_does_not_have_is_caught():
    assert any("bell-zz" in p and "cx" in p for p in circuit_problems([all_circuits()[0]], FakeKingston()))


def test_a_gate_between_unconnected_qubits_is_caught():
    qc = QuantumCircuit(156, name="bell-zz")
    qc.cz(0, 155)
    assert any("(0, 155)" in p for p in circuit_problems([qc], FakeKingston()))


@pytest.mark.parametrize("depth, ok", [(40, True), (41, False)])
def test_three_qubit_circuits_may_be_40_deep_and_no_deeper(depth, ok):
    a, b = FakeKingston().coupling_map.get_edges()[0]
    qc = QuantumCircuit(156, name="grover-110")
    for _ in range(depth):
        qc.cz(a, b)
    qc.barrier()  # must not count as a gate
    assert two_qubit_depth(qc) == depth
    assert (circuit_problems([qc], FakeKingston()) == []) is ok


def test_a_two_qubit_circuit_simplified_to_nothing_is_caught():
    qc = QuantumCircuit(156, name="grover-10")
    qc.x(1)
    assert any("grover-10" in p and "no two-qubit gates" in p for p in circuit_problems([qc], FakeKingston()))


def test_the_sampler_has_the_agreed_settings():
    options = make_sampler(FakeKingston()).options
    assert options.max_execution_time == 60
    assert options.dynamical_decoupling.enable is False
    assert options.twirling.enable_gates is False
    assert options.twirling.enable_measure is False


@pytest.mark.parametrize("wrap", [lambda b: b, AerSimulator.from_backend], ids=["local sampler", "aer noise model"])
def test_noisy_simulation_is_worse_than_ideal_but_passes(machine, wrap):
    backend, circuits = machine
    job = make_sampler(wrap(backend), seed=1).run(circuits, shots=SHOTS)
    counts = read_counts(job.result(), circuits)
    assert all(sum(c.values()) == SHOTS for c in counts.values())
    result = score(counts)
    assert 0.6 < result["grover-3"]["average"] < 0.93  # ideal is 0.945, so noise was applied
    assert all(test["passed"] for test in result.values())


def test_a_live_machine_is_refused_unless_a_real_run_is_asked_for():
    live = object.__new__(IBMBackend)
    with pytest.raises(ValueError, match="real job"):
        make_sampler(live)


def test_a_real_run_is_refused_inside_a_test_even_when_asked_for():
    live = object.__new__(IBMBackend)
    with pytest.raises(RuntimeError, match="test"):
        make_sampler(live, real=True)
