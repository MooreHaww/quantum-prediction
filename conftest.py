"""Every test runs with the network and IBM logins blocked.

This can't reach into the separate process that runs qi.py. There, qi.py itself refuses any server but this PC.
"""

import socket

import pytest
import qiskit_ibm_runtime


@pytest.fixture(autouse=True)
def no_ibm(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("a test tried to reach the network or IBM")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(qiskit_ibm_runtime.QiskitRuntimeService, "__init__", blocked)
