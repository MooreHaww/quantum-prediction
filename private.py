"""Keeps login tokens, CRNs, email addresses and user numbers out of files, commits and messages.

Also run by the git hooks in .githooks, on the staged files or on a commit message file.
"""

import json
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
# a Quantum Inspire login token, whole or cut short, and a token of any other form that has its name in front
JWT = r"eyJ[\w-]{10,}"
NAMED_TOKEN = r"(?i:(?:access|refresh|id)_?token)[\\\"']*\s*[:=]\s*[\\\"']*[\w.~+/-]{16,}"
USER_NUMBER = r"(?i:(?:member|owner|user)[ _]?id)[\\\"']*\s*[:=]?\s*[\\\"']*\d+"
# the test address and Quantum Inspire's support address are public
EMAIL = (r"(?<![\w.%+-])(?!test@example\.invalid|support@quantum-inspire\.com)"
         r"[\w.%+-]{2,}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
SECRET = re.compile("|".join([CRN, KEY, JWT, NAMED_TOKEN, USER_NUMBER, EMAIL]), re.ASCII)
WARNING = "something that looks like a token or CRN, an email address or a user number"
BAD_TOKEN_MESSAGE = re.compile(r"(Invalid `token` value\..* got ).*")


def holds_secret(text):
    return SECRET.search(text) is not None


def mask(text):
    return BAD_TOKEN_MESSAGE.sub(r"\1<hidden>", SECRET.sub("<hidden>", text))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def to_json(data):
    text = json.dumps(data, indent=2) + "\n"
    if holds_secret(text):
        raise ValueError(f"not saved: the data holds {WARNING}")
    return text


def write_json(path, data):
    """Written beside the file first, so a crash halfway cannot damage what is already saved."""
    text = to_json(data)
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8", newline="\n")
    part.replace(path)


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
        sys.exit(f"Commit blocked: {WARNING} is in " + ", ".join(found))


if __name__ == "__main__":
    check_commit(*sys.argv[1:])
