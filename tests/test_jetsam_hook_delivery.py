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
    ("git push", "sync"),
    ("gh pr create --title t --body b", "ship"),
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


def run(cmd, sid, tmp_path, cwd=None):
    env = dict(os.environ, TMPDIR=str(tmp_path))
    inp = json.dumps({"session_id": sid, "hook_event_name": "PreToolUse",
                      "tool_name": "Bash", "tool_input": {"command": cmd},
                      "cwd": str(cwd or tmp_path)})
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


def hint(cmd, tmp_path, sid="h", cwd=None):
    r = run(cmd, sid, tmp_path, cwd)
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return ""
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in out
    assert len(out["additionalContext"].encode()) < 200
    return out["additionalContext"]


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "topic", str(d)], check=True)
    return d


# 1: finish merges only the current branch's PR, so no hint names it.
@pytest.mark.parametrize("cmd", ["gh pr merge 5 --squash", "gh pr merge"])
def test_pr_merge_is_silent(cmd, tmp_path):
    assert hint(cmd, tmp_path) == ""


# 2: save/ship stage more than the agent staged unless files= is passed.
@pytest.mark.parametrize("cmd", ["git commit -m x", "gh pr create --body b"])
def test_commit_hints_say_what_gets_staged(cmd, tmp_path):
    text = hint(cmd, tmp_path)
    assert "modified tracked file" in text and "files=" in text


@pytest.mark.parametrize("cmd", [
    "git commit --amend --no-edit", "git commit -m x --amend",
    "git commit --fixup HEAD", "git commit --no-verify -m x",
    "git commit --dry-run",
])
def test_commit_forms_save_lacks_are_silent(cmd, tmp_path):
    assert hint(cmd, tmp_path) == ""


# 3: sync pushes the current branch, no flags of the caller's choosing.
@pytest.mark.parametrize("cmd", [
    "git push", "git push origin", "git push origin topic",
    "git push -u origin topic", "git push --set-upstream origin HEAD",
    "git push 2>&1 | tail -3",
])
def test_plain_push_is_hinted(cmd, tmp_path, repo):
    assert "sync" in hint(cmd, tmp_path, cwd=repo)


@pytest.mark.parametrize("cmd", [
    "git push --delete origin b", "git push origin :b",
    "git push origin v1.0.0", "git push origin refs/tags/v1",
    "git push --tags", "git push --follow-tags",
    "git push --force", "git push -f origin topic",
    "git push --force-with-lease", "git push origin +topic",
    "git push origin topic:main", "git push origin other",
    "git push fork topic", "git push --dry-run",
    'git push origin "v1.0.0"',
])
def test_push_forms_sync_lacks_are_silent(cmd, tmp_path, repo):
    assert hint(cmd, tmp_path, cwd=repo) == ""


# 4: a read is never hinted and never uses up its group's one hint.
@pytest.mark.parametrize("read,write", [
    ("git tag", "git tag v1"),
    ("git tag -l 'v*'", "git tag v1"),
    ("git tag --list", "git tag v1"),
    ("git tag --contains HEAD", "git tag v1"),
    ("git tag -n", "git tag v1"),
    ("git tag --points-at HEAD", "git tag v1"),
    ("git tag | tail -1", "git tag v1"),
    ("git tag 2>/dev/null", "git tag v1"),
    ("git commit-tree abc -m x", "git commit -m x"),
    ("git commit-graph write", "git commit -m x"),
])
def test_read_is_silent_and_keeps_the_hint(read, write, tmp_path):
    assert hint(read, tmp_path) == ""
    assert hint(write, tmp_path)


# 5: the forms agents really type.
@pytest.mark.parametrize("cmd", [
    "git add a b && git commit -m x",
    "cd /x && git commit -m x",
    "git -C /x commit -m x",
    "git   commit   -m x",
    "git status\ngit commit -m x",
    "git add a; git commit -m x",
    "false || git commit -m x",
    "GIT_EDITOR=true git commit -m x",
    "git add a && \\\n  git commit -m x",
    "git commit -m \"$(cat <<'EOF'\nfix: it's done\n\nbody\nEOF\n)\"",
])
def test_common_agent_forms_are_hinted(cmd, tmp_path):
    assert "save" in hint(cmd, tmp_path)


@pytest.mark.parametrize("cmd", [
    "echo 'run && git commit -m x'",
    'rg "a; git push" docs',
    "cat > n.md <<EOF\ngit commit -m x\nEOF",
    "# git commit -m x",
])
def test_text_that_only_mentions_git_is_silent(cmd, tmp_path):
    assert hint(cmd, tmp_path) == ""


def test_command_is_never_run_or_echoed(tmp_path):
    cmd = f"cd $(touch {tmp_path}/pwned) && git -C `touch {tmp_path}/pwned2` commit -m SECRETWORD"
    text = hint(cmd, tmp_path)
    assert "SECRETWORD" not in text
    assert not list(tmp_path.glob("pwned*"))


def test_one_hint_per_call_and_later_group_still_hinted(tmp_path, repo):
    assert "save" in hint("git commit -m x && git push", tmp_path, cwd=repo)
    assert "sync" in hint("git commit -m x && git push", tmp_path, cwd=repo)
