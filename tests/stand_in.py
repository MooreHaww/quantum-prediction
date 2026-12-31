"""A made-up Quantum Inspire that runs on this PC. It answers as the official API describes, and nothing here is real.

The same object can be used directly, in place of qi.Server, or over http by the real login tool in .venv-qi.
"""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from qiskit import QuantumCircuit

from ideal import exact_probabilities

ACCESS = "made-up-access"
USER_NUMBER = 987654  # stands for personal details in the answers, so it must never be saved
TUNA_9, SIMULATOR = 6, 1  # what a job is sent to, by number
TIME = "2027-01-02T09:{:02}:00.000000Z"


def made_up(**changes):
    """Tuna-9 numbers for qubits 2, 4 and 5, roughly as good as the real ones: times in µs, errors as fractions."""
    return {
        "t1": {"4": 25, "2": 30, "5": 20},
        "t2_echo": {"4": 20, "2": 25, "5": 18},
        "t2_ramsey": {"4": 10, "2": 14, "5": 9},
        "start": {"4": 0.002, "2": 0.003, "5": 0.002},
        "readout": {"4": 0.015, "2": 0.012, "5": 0.02},
        "one_qubit": {"4": 0.0007, "2": 0.0006, "5": 0.0009},
        "bell": {"2-4": 0.018, "2-5": 0.02},
    } | changes


def dashboard(**changes):
    """Six hours of made-up dashboard values. Their median and their newest value are both the numbers above."""
    history = {}
    for name, series in made_up(**changes).items():
        unit = 1 if name.startswith("t") else 100  # the dashboard shows errors in %
        history[name] = {label: [0.9 * v * unit, 1.1 * v * unit, v * unit] for label, v in series.items()}
    return history


def run_text(text, shots, machine):
    """Shots per result for one circuit text on a perfect machine, written the way that machine writes them.

    Tuna-9 gives one place per bit of the register, as the circuit assigns them. The lab's simulator gives one place
    per qubit and ignores what the circuit assigns. Both count from the right, and a place that is never measured is 0.
    The sources are in docs/decisions.md, section 7.
    """
    by_bit, places = machine == TUNA_9, []
    for line in text.splitlines():
        if m := re.fullmatch(r"qubit\[(\d+)\] q", line):
            qubits = int(m[1])
        elif m := re.fullmatch(r"bit\[(\d+)\] b", line):
            width = int(m[1]) if by_bit else qubits
            circuit = QuantumCircuit(qubits, width)
        elif m := re.fullmatch(r"R([yz])\((-?[\d.]+)\) q\[(\d+)\]", line):
            getattr(circuit, "r" + m[1])(float(m[2]), int(m[3]))
        elif m := re.fullmatch(r"CZ q\[(\d+)\], q\[(\d+)\]", line):
            circuit.cz(int(m[1]), int(m[2]))
        elif m := re.fullmatch(r"b\[(\d+)\] = measure q\[(\d+)\]", line):
            places.append(int(m[1] if by_bit else m[2]))
            circuit.measure(int(m[2]), places[-1])

    def written(values):  # of only the measured places, the lowest on the right
        value = dict(zip(sorted(places), reversed(values)))
        return "".join(value.get(place, "0") for place in reversed(range(width)))

    counts = {written(values): round(chance * shots) for values, chance in exact_probabilities(circuit).items()}
    counts[max(counts, key=counts.get)] += shots - sum(counts.values())
    return {bits: n for bits, n in counts.items() if n}


class StandIn:
    def __init__(self):
        self.batches, self.jobs, self.uploads = {}, {}, {}
        self.finish = lambda text: "completed"  # or "failed", or "running" for a job that is not done yet
        self.compile = lambda text: [text]
        self.on_queue = lambda: None
        self.failing = {}  # {method: how many calls still succeed before one never arrives}
        self.losing = {}  # the same, but then the call does arrive, and only its answer is lost

    def _may_break(self, method, calls):
        if method in calls:
            calls[method] -= 1
            if calls[method] < 0:
                raise ConnectionError(f"{method} was cut off")

    def new_batch(self, backend):
        self._may_break("new_batch", self.failing)
        number = 501 + len(self.batches)
        self.batches[number] = {"status": "planned", "backend": backend, "started": None, "finished": None}
        self._may_break("new_batch", self.losing)
        return number

    def new_job(self, batch, text, shots):
        self._may_break("new_job", self.failing)
        number = 9001 + len(self.jobs)
        self.jobs[number] = {"batch": batch, "text": text, "asked": shots, "status": "planned"}
        self._may_break("new_job", self.losing)
        return number

    def queue(self, batch):
        self.on_queue()
        self._may_break("queue", self.failing)
        assert self.batches[batch]["status"] == "planned", "a batch can be queued only once"
        self.batches[batch] |= {"status": "queued"}
        self.work()
        self._may_break("queue", self.losing)

    def work(self):
        """Run everything that is queued, as far as finish() lets it."""
        for number, batch in self.batches.items():
            jobs = [j for j in self.jobs.values() if j["batch"] == number]
            if batch["status"] in ("queued", "running"):
                for job in jobs:
                    if job["status"] in ("planned", "running"):
                        job["status"] = self.finish(job["text"])
                done = all(j["status"] in ("completed", "failed", "cancelled") for j in jobs)
                minute = number - 501
                batch |= {"status": "finished" if done else "running", "started": TIME.format(minute)}
                batch["finished"] = TIME.format(minute + 1) if done else None

    def batch(self, number):
        return {key: self.batches[number][key] for key in ("status", "started", "finished")}

    def job(self, number):
        job = self.jobs[number]
        machine = self.batches[job["batch"]]["backend"]
        counts = run_text(job["text"], job["asked"], machine) if job["status"] == "completed" else None
        return {"status": job["status"], "shots": job["asked"] if counts else None, "counts": counts}

    def compiled(self, text, backend):
        return self.compile(text)


class Http(BaseHTTPRequestHandler):
    """The addresses the official client uses, as listed in the public API description."""

    def log_message(self, *args):
        pass

    def answer(self, data, code=200):
        body = b"" if data is None else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_one(self):
        qi, url = self.server.qi, urlparse(self.path)
        parts, asked = url.path.strip("/").split("/"), {k: v[0] for k, v in parse_qs(url.query).items()}
        length = int(self.headers.get("Content-Length") or 0)
        sent = json.loads(self.rfile.read(length)) if length else {}
        if parts[0] == ".well-known":
            here = f"http://127.0.0.1:{self.server.server_port}"
            return self.answer(dict.fromkeys(["token_endpoint", "device_authorization_endpoint", "revocation_endpoint"], here))
        if self.headers.get("Authorization") != f"Bearer {ACCESS}":
            return self.answer({"detail": "not logged in"}, 401)

        def page(items):
            return self.answer({"items": items, "total": len(items), "page": 1, "size": 50, "pages": 1})

        def batch(number):
            b = qi.batches[number]
            return {"id": number, "created_on": TIME.format(0), "status": b["status"], "user_id": USER_NUMBER,
                    "backend_type_id": b["backend"], "backend_id": 1, "queued_at": TIME.format(0),
                    "reserved_at": b["started"], "finished_at": b["finished"], "aggregated_algorithm_type": "quantum",
                    "job_ids": [n for n, j in qi.jobs.items() if j["batch"] == number]}

        def job(number):
            j = qi.jobs[number]
            return {"id": number, "created_on": TIME.format(0), "file_id": 1, "algorithm_type": "quantum",
                    "status": j["status"], "batch_job_id": j["batch"], "queued_at": None, "finished_at": None,
                    "number_of_shots": self.server.shots or j["asked"], "raw_data_enabled": False, "session_id": "s",
                    "trace_id": "t", "message": f"user {USER_NUMBER}", "source": "x"}

        what = (self.command, *parts)
        if what == ("GET", "languages"):
            page([{"id": 1, "name": "cQASM", "version": "3.0"}, {"id": 2, "name": "Python", "version": "3"}])
        elif what == ("POST", "projects"):
            self.answer({"id": 1, "created_on": TIME.format(0)} | sent, 201)
        elif what == ("POST", "algorithms"):
            self.answer({"id": 1, "link": None} | sent, 201)
        elif what == ("POST", "commits"):
            number = len(qi.uploads) + 1
            qi.uploads[number] = []
            self.answer({"id": number, "created_on": TIME.format(0), "hash": "0"} | sent, 201)
        elif what == ("POST", "files"):
            qi.uploads[sent["commit_id"]].append(sent | {"id": sent["commit_id"], "generated": False, "name": None})
            self.answer(qi.uploads[sent["commit_id"]][-1], 201)
        elif self.command == "GET" and parts == ["files"]:
            page([f for f in qi.uploads[int(asked["commit_id"])] if f["generated"]])
        elif self.command == "POST" and parts[0] == "commits":
            assert sent["compile_stage"] == "decomposition"
            [original] = qi.uploads[int(parts[1])]
            made = [original | {"content": text, "generated": True, "name": "compiled"}
                    for text in qi.compiled(original["content"], sent["backend_type_id"])]
            qi.uploads[int(parts[1])] += made
            self.answer(None, 204)
        elif what == ("POST", "batch_jobs"):
            self.answer(batch(qi.new_batch(sent["backend_type_id"])), 201)
        elif self.command == "PATCH" and parts[0] == "batch_jobs":
            qi.queue(int(parts[1]))
            self.answer(batch(int(parts[1])))
        elif self.command == "GET" and parts == ["batch_jobs"]:
            page([batch(int(asked["id"]))])
        elif what == ("POST", "jobs"):
            text = qi.uploads[sent["file_id"]][0]["content"]
            self.answer(job(qi.new_job(sent["batch_job_id"], text, sent["number_of_shots"])), 201)
        elif self.command == "GET" and parts[0] == "jobs":
            self.answer(job(int(parts[1])))
        elif self.command == "GET" and parts[0] == "results":
            found = qi.job(int(parts[2]))
            page([{"id": 1, "created_on": TIME.format(0), "job_id": int(parts[2]), "execution_time_in_seconds": 0.8,
                   "shots_requested": found["shots"], "shots_done": found["shots"], "results": found["counts"],
                   "raw_data": None}]) if found["counts"] else self.answer({"detail": "Not Found"}, 404)
        else:
            self.answer({"detail": f"unknown address {what}"}, 404)

    def respond(self):
        try:
            self.handle_one()
        except ConnectionError as error:
            self.answer({"detail": str(error)}, 500)

    do_GET = do_POST = do_PATCH = respond


def serve(stand_in, shots=None):
    """Put the stand-in behind http on this PC. shots makes it accept a different number than was asked."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Http)
    server.qi, server.shots = stand_in, shots
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
