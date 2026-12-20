"""jetsam-warn.sh must put its hint in the model's context (PreToolUse
hookSpecificOutput.additionalContext on stdout), only for write steps, at most
once per verb group per session, and never block the command.
stderr at exit 0 is never shown to the model (Claude Code hooks reference)."""
from __future__ import annotations

import json
import os
import subprocess

import pytest

from conftest import REPO

HOOK = REPO / "plugins/jetsam/hooks/jetsam-warn.sh"

WRITES = [
    ("git commit -m x", "save"),
    ("git push origin main", "sync"),
    ("gh pr create --title t --body b", "ship"),
    ("gh pr merge 5 --squash", "finish"),
    ("git tag v1.0.0", "tag"),
]
READS = [
    "git log --oneline",
    "git show HEAD",
    "git status",
    "git diff",
    "gh run list",
    "gh api repos/x/y",
]


def run(cmd, sid, tmp_path):
    env = dict(os.environ, TMPDIR=str(tmp_path))
    inp = json.dumps({"session_id": sid, "hook_event_name": "PreToolUse",
                      "tool_name": "Bash", "tool_input": {"command": cmd}})
    return subprocess.run(["bash", str(HOOK)], input=inp, env=env,
                          capture_output=True, text=True, timeout=15)


@pytest.mark.parametrize("cmd,verb", WRITES)
def test_write_step_hints_the_model(cmd, verb, tmp_path):
    r = run(cmd, "s1", tmp_path)
    assert r.returncode == 0
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    assert "permissionDecision" not in out  # never changes the permission flow
    text = out["additionalContext"]
    assert verb in text and len(text.split()) <= 25


@pytest.mark.parametrize("cmd", READS)
def test_read_step_is_silent(cmd, tmp_path):
    r = run(cmd, "s1", tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "")


@pytest.mark.parametrize("cmd,verb", WRITES)
def test_second_call_of_group_is_silent(cmd, verb, tmp_path):
    assert run(cmd, "s2", tmp_path).stdout.strip()
    assert run(cmd, "s2", tmp_path).stdout.strip() == ""
    assert run(cmd, "other", tmp_path).stdout.strip()  # new session hints again
