"""Every test runs with the network and IBM logins blocked."""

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
