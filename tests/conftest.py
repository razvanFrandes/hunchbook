import io
import json

import pytest

from hunchbook import cli, hook


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    h = tmp_path / "hb"
    monkeypatch.setenv("HUNCHBOOK_HOME", str(h))
    return h


@pytest.fixture
def run(capsys):
    """Run the CLI in-process; returns (exit code, stdout, stderr)."""

    def _run(*argv):
        code = cli.main([str(a) for a in argv])
        out = capsys.readouterr()
        return code, out.out, out.err

    return _run


@pytest.fixture
def prompt(capsys):
    """Send a prompt through the hook; returns what it prints."""

    def _prompt(text, cwd="/work/shop"):
        hook.main(io.StringIO(json.dumps({"prompt": text, "cwd": cwd})))
        return capsys.readouterr().out

    return _prompt


LESSON = dict(
    title="Mock the clock in billing tests",
    cue="writing tests for billing code that depends on the current date",
    lesson="Freeze time with a fake clock passed in; never call now() inside billing logic.",
    evidence="Three flaky billing tests on 2026-11-02 all failed at midnight UTC.",
    keywords="billing, clock, flaky, timezone, tests",
)


@pytest.fixture
def learn(run):
    def _learn(where=("--me",), flags=(), **over):
        d = {**LESSON, **over}
        args = ["learn"] + [x for k, v in d.items() for x in (f"--{k}", v)] + list(where) + list(flags)
        return run(*args)

    return _learn
