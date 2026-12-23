from circuits import all_circuits

ITEMS_2 = ["00", "01", "10", "11"]
ITEMS_3 = ["000", "001", "010", "011", "100", "101", "110", "111"]


def test_the_job_holds_two_bell_and_twelve_grover_circuits_in_a_fixed_order():
    names = [c.name for c in all_circuits()]
    assert names == ["bell-zz", "bell-xx"] + [f"grover-{i}" for i in ITEMS_2 + ITEMS_3]


def test_grover_uses_one_oracle_call_for_2_qubits_and_two_for_3_qubits():
    ops = {c.name: c.count_ops() for c in all_circuits()}
    # each iteration is one oracle and one diffuser, each with one controlled phase flip
    assert ops["grover-10"]["cz"] == 2 * 1
    assert ops["grover-110"]["ccz"] == 2 * 2
