r"""Everything that needs Quantum Inspire's own tools or a login. It runs in .venv-qi, and tuna.py calls it.

    qi.py read <folder>                     offline: the circuit texts, as the lab's own reader sees them
    qi.py compile <folder> <backend id>     what the server makes of them for that machine. Runs nothing
    qi.py send <jobs file> <folder>         create the jobs, save every ID, and only then queue them
    qi.py fetch <jobs file>                 save the state of every job, and its counts once they are there

Only this file uses the login, through Quantum Inspire's own client. It never reads, prints or saves a token itself.
"""

import json
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from math import degrees
from pathlib import Path
from urllib.parse import urlparse

from private import mask, read_json, run_masked, write_json

CIRCUITS_PER_JOB = 5  # Quantum Inspire's limit
CHECKED_STAGE = "decomposition"  # the step in which the server replaces gates, the only one it takes for Tuna-9
OFFICIAL = "https://api.quantum-inspire.com"
LOG_IN = r"""Log in first. Run this yourself:
    .venv-qi\Scripts\qi login
Keep its output, the config file and any token out of chats and screenshots."""


# Reading a circuit text


def steps(text):
    """The circuit as [gate, qubits, angle in degrees or measured bit], in order."""
    from opensquirrel import Circuit

    found = []
    for s in Circuit.from_string(text).ir.statements:
        value = None
        if s.name == "measure":
            value = s.bit.index
        elif getattr(s, "bsr", None):
            value = round(degrees(s.bsr.angle) % 360, 4) % 360
        found.append([s.name, [q.index for q in s.get_qubit_operands()], value])
    return found


def action(text):
    """What a circuit does: its gates, which bit reads which qubit, and how many two-qubit gates each pair gets."""
    from opensquirrel import Circuit
    from opensquirrel.ir import Barrier, Gate, Init, Measure, Reset, Wait

    gates, bits, pairs, touched = [], {}, Counter(), set()
    for s in Circuit.from_string(text).ir.statements:
        if isinstance(s, (Barrier, Wait)):
            continue
        qubits = [q.index for q in s.get_qubit_operands()]
        if touched & set(qubits) and isinstance(s, (Init, Reset)) or set(bits.values()) & set(qubits):
            raise ValueError(f"{s.name} on qubit {qubits} comes in the middle of the circuit")
        if isinstance(s, Measure):
            bits[s.bit.index] = qubits[0]
        elif isinstance(s, Gate):
            gates.append(s)
            touched |= set(qubits)
            if len(qubits) == 2:
                pairs[f"{s.name} {min(qubits)}-{max(qubits)}"] += 1
        elif not isinstance(s, (Init, Reset)):
            raise ValueError(f"{s} is not something this check knows")
    return gates, bits, pairs, sorted(touched | set(bits.values()))


def verdict(ours, theirs):
    """Compare two circuit texts by what they do, on the same real qubits."""
    from opensquirrel.circuit_matrix_calculator import get_circuit_matrix
    from opensquirrel.reindexer import get_reindexed_circuit

    try:
        (gates, bits, pairs, qubits), (gates2, bits2, pairs2, qubits2) = action(ours), action(theirs)
        if qubits != qubits2:
            return f"different qubits: {qubits} became {qubits2}"
        if bits != bits2:
            return f"different bits: {bits} became {bits2}"
        if pairs != pairs2:  # the same result from more gates still means more noise than was predicted
            return f"different two-qubit gates: {dict(pairs)} became {dict(pairs2)} (CZ gates are the noisy ones)"
        if any(abs(g.bsr.axis[0]) > 1e-6 for g in gates2 if len(g.get_qubit_operands()) == 1):
            return "turns a qubit around x, like Rx, which is reported to turn the wrong way"
        a, b = (get_circuit_matrix(get_reindexed_circuit(g, qubits)) for g in (gates, gates2))
        # 1 when both do exactly the same. One angle that is 5 degrees off already gives 0.999
        overlap = abs((a.conj() * b).sum()) / len(a)
        return "the same" if overlap > 1 - 1e-6 else f"does something else (overlap {overlap:.6f})"
    except Exception as error:
        return f"could not be checked ({type(error).__name__}: {mask(str(error))[:150]})"


def compile_only(server, folder, backend):
    """Ask the server what it makes of every circuit, and compare. This runs nothing on a machine."""
    differ = []
    for file in sorted(folder.glob("*.cq")):
        ours = file.read_text(encoding="utf-8")
        compiled = server.compiled(ours, backend)
        answers = [verdict(ours, theirs) for theirs in compiled] or ["could not be checked: the server gave nothing back"]
        answer = next((a for a in answers if a != "the same"), "the same")
        print(f"{file.stem}: {answer}", flush=True)
        if answer != "the same":
            differ.append((file.stem, compiled))
    if differ:
        kept = Path(tempfile.mkdtemp(prefix="server-check-"))
        for name, compiled in differ:
            (kept / f"{name}.txt").write_text("\n\n=====\n\n".join(compiled), encoding="utf-8")
        raise SystemExit(f"The server check did not pass, so nothing may be sent. The server's versions are in {kept}")


# The jobs


def never_went_out(batch):
    """True if it was never queued, so it has not run and can't run by itself. After a cut-off, the server knows."""
    return batch["sent"] is None or batch["status"] == "planned"


def add_jobs(plan, names, folder):
    """Put circuits into jobs of 5, in order, each with a checksum of the exact text that may be sent.

    names are all the circuits that may go out now. A job that never went out is kept, unless one of its circuits may not.
    """
    def is_kept(batch):
        return not never_went_out(batch) or {job["circuit"] for job in batch["jobs"]} <= set(names)

    plan["batches"] = [batch for batch in plan["batches"] if is_kept(batch)]
    waiting = [job["circuit"] for batch in plan["batches"] if never_went_out(batch) for job in batch["jobs"]]
    names = [name for name in names if name not in waiting]
    for start in range(0, len(names), CIRCUITS_PER_JOB):
        jobs = [
            {"circuit": name, "sha256": checksum(folder, name), "id": None, "status": None, "shots": None, "counts": None}
            for name in names[start : start + CIRCUITS_PER_JOB]
        ]
        plan["batches"].append(
            {"id": None, "sent": None, "status": None, "started": None, "finished": None, "jobs": jobs}
        )
    return plan


def free_to_send(plan, names):
    """The circuits that may go out: without counts, and with only jobs that never went out, failed or were cancelled."""
    blocked = {
        job["circuit"] for batch in plan["batches"] for job in batch["jobs"]
        if job["counts"] or not (never_went_out(batch) or job["status"] in ("failed", "cancelled"))
    }
    return [name for name in names if name not in blocked]


def pending(plan):
    """The circuits in a job that went out and has not ended, as far as we know."""
    return [job["circuit"] for batch in plan["batches"] if not never_went_out(batch) for job in batch["jobs"]
            if job["status"] in (None, "planned", "running")]


def final_counts(plan):
    """For each circuit, the counts of the first of its jobs that returned any."""
    counts = {}
    for batch in plan["batches"]:
        for job in batch["jobs"]:
            if job["counts"]:
                counts.setdefault(job["circuit"], job["counts"])
    return counts


def checksum(folder, name):
    return sha256((folder / f"{name}.cq").read_bytes()).hexdigest()


def send(server, file, folder):
    """Create everything first and save each ID at once. Only queueing makes a job run, so that comes last.

    After an interruption, this goes on with the jobs that never went out. One that was only half made is made anew,
    because a circuit could be in it twice. The half-made one is never queued, so it never runs.
    """
    plan = read_json(file)
    new = [batch for batch in plan["batches"] if never_went_out(batch)]
    changed = [j["circuit"] for b in new for j in b["jobs"] if checksum(folder, j["circuit"]) != j["sha256"]]
    if changed:
        raise SystemExit(f"Nothing was sent: {', '.join(changed)} changed after the plan was made")
    print("Creating the jobs. Nothing runs yet.", flush=True)
    for batch in new:
        if all(job["id"] for job in batch["jobs"]):
            continue
        for job in batch["jobs"]:
            job["id"] = None
        batch["id"] = server.new_batch(plan["backend_type_id"])
        write_json(file, plan)
        for job in batch["jobs"]:
            text = (folder / f"{job['circuit']}.cq").read_text(encoding="utf-8")
            job["id"] = server.new_job(batch["id"], text, plan["shots"])
            write_json(file, plan)
    for number, batch in enumerate(new, 1):
        # saved before the call: if it is cut off, the job may have gone out
        batch |= {"sent": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": None}
        write_json(file, plan)
        server.queue(batch["id"])
        names = ", ".join(job["circuit"] for job in batch["jobs"])
        print(f"Job {number} of {len(new)} is sent. ID {batch['id']}: {names}", flush=True)


def fetch(server, file):
    """Save the state of every job. Counts are saved once and never replaced.

    A job that failed or was cancelled is asked again, because the first job that returns counts is the one that counts.
    """
    plan = read_json(file)
    for batch in plan["batches"]:
        if batch["id"] is None:
            continue
        batch |= server.batch(batch["id"])
        for job in batch["jobs"]:
            if job["id"] is not None and not job["counts"]:
                job |= server.job(job["id"])
        write_json(file, plan)


# The real server


def utc(moment):
    return moment and moment.astimezone(timezone.utc).isoformat(timespec="seconds")


class Server:
    """The few things we ask of Quantum Inspire. What comes back holds only what may be saved in a public repo.

    The calls with _ are private parts of its client, because the public one queues a job before we can save its ID.
    A new version may change them, so the version is fixed, and a new one needs a new rehearsal.
    """

    def __init__(self):
        from qi2_shared.settings import ApiSettings
        from quantuminspire.managers.resource_manager import ResourceManager

        try:
            settings = ApiSettings.from_config_file()
            account = settings.active_auth_settings
            self._owner = account.owner_id if account.tokens else None
        except (FileNotFoundError, ValueError):
            self._owner = None
        if self._owner is None:
            raise SystemExit(LOG_IN)
        host = settings.get_host()
        on_this_pc, testing = urlparse(host).hostname == "127.0.0.1", "PYTEST_CURRENT_TEST" in os.environ
        if not (on_this_pc if testing else host == OFFICIAL):
            raise SystemExit(f"refused: the login may only go to {OFFICIAL}, and in a test only to a server on this PC")
        self._qi = ResourceManager()
        self._algorithm = None

    def _upload(self, text):
        """Store one circuit in the account. This runs nothing."""
        from compute_api_client import AlgorithmType

        if self._algorithm is None:
            project = self._qi.create_project(self._owner, "quantum-prediction", "Bell state and Grover, predicted first")
            self._algorithm = self._qi.create_algorithm(project.id, "circuits", AlgorithmType.QUANTUM).id
            self._language = self._qi._get_language_for_algorithm(AlgorithmType.QUANTUM).id
        commit = self._qi._create_commit(self._algorithm)
        return commit.id, self._qi._create_file(text, self._language, commit.id).id

    def compiled(self, text, backend):
        from compute_api_client import CommitsApi, CompilePayload, CompileStage, FilesApi

        commit, _ = self._upload(text)
        payload = CompilePayload(compile_stage=CompileStage(CHECKED_STAGE), backend_type_id=backend)
        self._qi._invoke(CommitsApi, "compile_commit_commits_id_compile_post", commit, payload)
        files = self._qi._invoke(FilesApi, "read_files_files_get", commit_id=commit, generated=True)
        return [file.content for file in files.items]

    def new_batch(self, backend):
        return self._qi._create_batch_job(backend).id

    def new_job(self, batch, text, shots):
        _, file = self._upload(text)
        job = self._qi._create_job(file, batch, shots, raw_data_enabled=False)
        if job.number_of_shots != shots:
            raise RuntimeError(f"Quantum Inspire accepted {job.number_of_shots} shots instead of {shots}")
        return job.id

    def queue(self, batch):
        self._qi._enqueue_batch_job(batch)

    def batch(self, number):
        from compute_api_client import BatchJobsApi

        [batch] = self._qi._invoke(BatchJobsApi, "read_batch_jobs_batch_jobs_get", id=number).items
        return {"status": batch.status.value, "started": utc(batch.reserved_at), "finished": utc(batch.finished_at)}

    def job(self, number):
        from compute_api_client.exceptions import NotFoundException

        status, found = self._qi.get_job(number).status.value, []
        if status not in ("planned", "running"):
            try:
                found = self._qi.get_results(number)
            except NotFoundException:  # a job that failed may have none
                pass
        result = next((r for r in found if r.results), None)
        if result is None:
            return {"status": status, "shots": None, "counts": None}
        # int() so that nothing but numbers can end up in the public repo
        counts = {str(bits): int(n) for bits, n in result.results.items()}
        return {"status": status, "shots": result.shots_done, "counts": counts}


def main():
    command, *args = sys.argv[1:]
    paths = [Path(a) for a in args]
    if command == "read":
        texts = {file.stem: file.read_text(encoding="utf-8") for file in sorted(paths[0].glob("*.cq"))}
        print(json.dumps({name: steps(text) for name, text in texts.items()}))
        return
    server = Server()
    from compute_api_client.exceptions import ApiException

    try:
        if command == "compile":
            compile_only(server, paths[0], int(args[1]))
        else:
            {"send": send, "fetch": fetch}[command](server, *paths)
    except Exception as error:
        if type(error).__name__ == "AuthorisationError" or getattr(error, "status", None) == 401:
            raise SystemExit(LOG_IN) from None
        if not isinstance(error, ApiException):
            raise
        # the client's own error text can hold account details, so only the useful part is shown
        raise SystemExit(f"Quantum Inspire answered {error.status} {error.reason}: {mask(str(error.body))[:300]}") from None


if __name__ == "__main__":
    run_masked(main)
