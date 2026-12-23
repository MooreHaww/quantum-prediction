"""Keeps IBM tokens and instance CRNs out of files, commits and messages.

Also run by the git hooks in .githooks, on the staged files or on a commit message file.
"""

import logging
import re
import subprocess
import sys
import traceback
import warnings
from pathlib import Path

CRN = r"crn(?::|%3A)v1(?::|%3A)[a-z][^\s'\"<>)]*"
# an IBM Cloud API key: exactly 44 letters, digits, - or _, with upper case, lower case and a digit
KEY = r"(?<![\w-])(?=[\w-]*[a-z])(?=[\w-]*[A-Z])(?=[\w-]*[0-9])[\w-]{44}(?![\w-])"
SECRET = re.compile(f"{CRN}|{KEY}", re.ASCII)
BAD_TOKEN_MESSAGE = re.compile(r"(Invalid `token` value\..* got ).*")


def holds_secret(text):
    return SECRET.search(text) is not None


def mask(text):
    return BAD_TOKEN_MESSAGE.sub(r"\1<hidden>", SECRET.sub("<hidden>", text))


def run_masked(main):
    """Run a command with secrets masked in its warnings, logs and errors."""
    make_record = logging.getLogRecordFactory()

    def masked_record(*args, **kwargs):
        record = make_record(*args, **kwargs)
        record.msg, record.args = mask(record.getMessage()), ()
        return record

    logging.setLogRecordFactory(masked_record)
    warnings.showwarning = lambda message, category, *_: print(mask(f"{category.__name__}: {message}"), file=sys.stderr)
    try:
        main()
    except Exception:
        sys.exit(mask(traceback.format_exc()))


def staged_files():
    """Name and staged content of every file in the commit being made."""

    def git(*args):
        return subprocess.run(["git", *args], check=True, capture_output=True).stdout

    for name in filter(None, git("diff", "--cached", "--name-only", "--diff-filter=d", "-z").decode().split("\0")):
        yield name, git("show", f":{name}")


def check_commit(message_file=None):
    contents = [("the commit message", Path(message_file).read_bytes())] if message_file else staged_files()
    # dropping zero bytes makes UTF-16 files, which PowerShell can write, readable too
    found = [name for name, data in contents if holds_secret(data.replace(b"\0", b"").decode("latin-1"))]
    if found:
        sys.exit("Commit blocked: something that looks like an IBM token or CRN is in " + ", ".join(found))


if __name__ == "__main__":
    check_commit(*sys.argv[1:])
