import pytest
from qiskit import QuantumCircuit

from circuits import all_circuits, ideal_distribution
from ideal import exact_probabilities, ideal_problems, sampled_ok


def circuit(name):
    return next(c for c in all_circuits() if c.name == name)


def test_all_14_circuits_match_theory():
    assert ideal_problems(all_circuits()) == []


def test_example_items_have_their_textbook_probabilities():
    assert exact_probabilities(circuit("grover-10"))["10"] == pytest.approx(1, abs=1e-9)
    assert exact_probabilities(circuit("grover-110"))["110"] == pytest.approx(121 / 128, abs=1e-9)


def test_an_oracle_with_its_qubits_reversed_is_caught():
    reversed_bits = circuit("grover-01").copy(name="grover-10")
    assert any("grover-10" in p for p in ideal_problems([reversed_bits]))


def test_one_grover_iteration_too_few_is_caught():
    uniform = QuantumCircuit(3, name="grover-110")
    uniform.h(range(3))
    uniform.measure_all()
    assert any("grover-110" in p for p in ideal_problems([uniform]))


def test_a_bell_circuit_without_entanglement_is_caught():
    # two fair coins glued together would pass bell-zz, so bell-xx has to catch them
    unentangled = QuantumCircuit(2, name="bell-xx")
    unentangled.h([0, 1])
    unentangled.measure_all()
    assert any("bell-xx" in p for p in ideal_problems([unentangled]))


def test_a_mistake_in_reading_out_is_caught():
    swapped = QuantumCircuit(3, name="grover-110")
    swapped.compose(circuit("grover-110").remove_final_measurements(inplace=False), inplace=True)
    swapped.measure_all(add_bits=True)
    data = swapped.copy_empty_like()
    for step in swapped.data:
        if step.operation.name == "measure":
            clbit = swapped.clbits[2 - swapped.find_bit(step.clbits[0]).index]
            data.measure(step.qubits[0], clbit)
        else:
            data.append(step)
    assert any("grover-110" in p for p in ideal_problems([data]))


def test_sampled_limits_are_the_agreed_ones():
    bell, two, three = (ideal_distribution(n) for n in ("bell-zz", "grover-10", "grover-110"))
    # 00 within 4 points of 50%, and no 01 or 10 at all
    assert sampled_ok("bell-zz", {"00": 2200, "11": 1896}, bell)
    assert not sampled_ok("bell-zz", {"00": 2220, "11": 1876}, bell)
    assert not sampled_ok("bell-zz", {"00": 2048, "11": 2047, "01": 1}, bell)
    # every shot is the marked item
    assert not sampled_ok("grover-10", {"10": 4095, "00": 1}, two)
    # within 2 points of 94.53%
    assert sampled_ok("grover-110", {"110": 3800, "000": 296}, three)
    assert not sampled_ok("grover-110", {"110": 3780, "000": 316}, three)
