"""jetsam-warn.sh hints for two exact forms only (a plain commit with one
message, a plain push), matched against the whole command. It puts the hint in
the model's context (PreToolUse hookSpecificOutput.additionalContext on
stdout), at most once per group per session, and never blocks the command.
Any other command is silent: a wrong hint is worse than none.
stderr at exit 0 is never shown to the model (Claude Code hooks reference)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

import pytest

from conftest import REPO

HOOK = REPO / "plugins/jetsam/hooks/jetsam-warn.sh"
ONE_CALL = "jetsam ship -m '<message>' --include '<file>' --no-pr --execute"


@pytest.fixture(autouse=True)
def fake_jetsam(tmp_path, monkeypatch):
    """The hook is silent without jetsam on PATH (CI has none): put a stub there."""
    stub = tmp_path / "stubbin" / "jetsam"
    stub.parent.mkdir()
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub.parent}{os.pathsep}{os.environ['PATH']}")


def run(cmd, sid, tmp_path, cwd=None, path=None):
    env = dict(os.environ, TMPDIR=str(tmp_path))
    if path is not None:
        env["PATH"] = path
    inp = json.dumps({"session_id": sid, "hook_event_name": "PreToolUse",
                      "tool_name": "Bash", "tool_input": {"command": cmd},
                      "cwd": str(cwd or tmp_path)})
    return subprocess.run(["bash", str(HOOK)], input=inp, env=env,
                          capture_output=True, text=True, timeout=15)


def hint(cmd, tmp_path, sid="h", cwd=None):
    r = run(cmd, sid, tmp_path, cwd)
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return ""
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    assert "permissionDecision" not in out  # never changes the permission flow
    assert len(out["additionalContext"].encode()) < 250
    return out["additionalContext"]


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "topic", str(d)], check=True)
    return d


HINTED = [
    "git commit -m x", "git commit -m 'fix: a b'", 'git commit -m "fix: a b"',
    "git commit --message x", "git commit --message=x", "git commit -am x",
    "git add a b && git commit -m x", "cd /x && git commit -m x",
    "cd /x && git add a && git commit -m x",
    "git push", "git push origin HEAD", "cd /x && git push",
    "git commit -m x && git push", "git add a && git commit -m x && git push",
    "cd /x && git commit -m x && git push origin HEAD",
]


@pytest.mark.parametrize("cmd", HINTED)
def test_the_two_forms_are_hinted_with_the_one_call_form(cmd, tmp_path):
    text = hint(cmd, tmp_path)
    # The hint names the one-call form (as in the skill) and what it commits.
    assert ONE_CALL in text and "commits only named files" in text
    # --include is a glob: a name with [ * ? goes to the save form (literal names).
    assert ("A name with [ * ? is a glob: use jetsam save -m '<message>' "
            "--execute '<file>', then git push.") in text
    assert "sync" not in text  # sync can rebase; the hint never sends to it


def test_push_of_the_current_branch_is_hinted(tmp_path, repo):
    assert ONE_CALL in hint("git push -u origin topic", tmp_path, cwd=repo)
    assert ONE_CALL in hint(f"cd {repo} && git push -u origin topic", tmp_path,
                            sid="cd", cwd=tmp_path)


@pytest.mark.parametrize("cmd", ["git push -u origin other",
                                 "cd {repo} && git push -u origin other"])
def test_push_of_another_branch_is_silent(cmd, tmp_path, repo):
    assert hint(cmd.format(repo=repo), tmp_path, cwd=repo) == ""


# Every form in the findings file (efb039d) that is not one of the two forms.
SILENT = [
    # reads and other commit forms
    "git commit --help", "git commit -h", "git commit --short",
    "git commit --porcelain", "git commit --long",
    "git commit --amend --no-edit", "git commit -m x --amend",
    "git commit --amen -m x", 'git commit "--amend" -m x',
    "git commit --fixup HEAD", "git commit --squash HEAD",
    "git commit --no-verify -m x", "git commit -n -m x", "git commit -an -m x",
    "git commit -nm x", "git commit --dry-run", "git commit -p",
    "git commit --patch", "git commit --allow-empty -m x",
    "git commit -s -m x", "git commit -S -m x", "git commit -m x -s",
    "git commit --author=a -m x", "git commit --date=now -m x",
    "git commit --trailer a=b -m x", "git commit -C HEAD",
    "git commit --reuse-message=HEAD", "git commit -o f -m x",
    "git commit -i f -m x", "git commit --interactive", "git commit -m x f",
    "git commit", "git commit -m x -m y", "git commit -m",
    "git -C /x commit -m x", "git -c a=b commit -m x",
    "git commit-tree abc -m x", "git commit-graph write",
    # push forms
    "git push origin", "git push origin topic", "git push fork topic",
    "git push origin other", "git push -f", "git push --force",
    "git push --force-with-lease", "git push --delete origin b",
    "git push origin :b", "git push origin +topic", "git push --tags",
    "git push origin v1.0.0", "git push origin topic:main",
    "git push -o x", "git push --no-verify", "git push -n", "git push --dry-run",
    "git push --set-upstream origin HEAD", "git push -u origin HEAD",
    # tag, gh, merge and other verbs
    "git tag v1.0.0", "git tag", "git tag -d v1 v2", "git tag -l 'v*'",
    "gh pr create --title t --body b", "gh pr create --base dev",
    "gh pr create --draft", "gh pr create --help", "gh pr merge 5 --squash",
    "gh pr merge", "git log --oneline", "git status", "git diff", "gh run list",
    "git mv a c", "git merge x", "git rebase x",
    # shell structure around a form
    "git commit -m x; git push", "git commit -m x || git push",
    "git status && git commit -m x", "git status\ngit commit -m x",
    "git add a; git commit -m x", "false || git commit -m x",
    "git commit -m x | cat", "git commit -m x 2>&1", "git push 2>&1 | tail -3",
    "git commit -m x &", "(git commit -m x)", "{ git commit -m x; }",
    "if true; then git commit -m x; fi", "for i in 1; do git push; done",
    "! git commit -m x", "env git commit -m x", "sudo git commit -m x",
    "time git commit -m x", "command git commit -m x",
    "/usr/bin/git commit -m x", "GIT_EDITOR=true git commit -m x",
    'x="$(git commit -m x)"', "git add a && \\\n  git commit -m x",
    # text that only mentions git
    "echo 'run && git commit -m x'", 'rg "a; git push" docs',
    "cat > n.md <<EOF\ngit commit -m x\nEOF",
    "cat <<\\EOF\ngit commit -m x\nEOF",
    "cat <<'END-OF'\ngit commit -m x\nEND-OF",
    "# git commit -m x",
    # heredoc, substitution or backticks in the message
    "git commit -m \"$(cat <<'EOF'\nfix: it's done\n\nbody\nEOF\n)\"",
    'git commit -m "$(date)"', "git commit -m `date`", "git commit -m 'a\nb'",
    'git commit -m "a$b"', "git commit -m <(date)",
    "cd $(pwd) && git commit -m x",
    # unspaced operators and other gaps found in review
    "git commit -a x", "git commit -m x;ls", "git commit -m x&y",
    "git commit -m x|y", "git commit -m x>f", "git commit -m x#c",
    "git commit -m x$y", "cd a && cd b && git commit -m x",
    "git add && git commit -m x",
]


@pytest.mark.parametrize("cmd", SILENT)
def test_every_other_form_is_silent(cmd, tmp_path, repo):
    assert hint(cmd, tmp_path, cwd=repo) == ""


def test_silent_form_does_not_use_up_the_hint(tmp_path):
    assert hint("git commit --amend --no-edit", tmp_path) == ""
    assert hint("git commit -m x", tmp_path)


def test_second_call_of_group_is_silent(tmp_path):
    assert hint("git commit -m x", tmp_path, sid="s2")
    assert hint("git commit -m y && git push", tmp_path, sid="s2") == ""
    assert hint("git push", tmp_path, sid="s2")  # push alone is its own group
    assert hint("git push", tmp_path, sid="s2") == ""
    assert hint("git commit -m x", tmp_path, sid="other")  # new session


def test_silent_when_jetsam_is_not_on_path(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for tool in ("jq", "git", "grep", "bash", "cat"):
        (bin_ / tool).symlink_to(shutil.which(tool))
    r = run("git commit -m x", "np", tmp_path, path=str(bin_))
    assert (r.returncode, r.stdout) == (0, "")
    assert hint("git commit -m x", tmp_path, sid="np")  # same call, stub present


def test_command_over_32kb_is_skipped_fast(tmp_path):
    t = time.time()
    r = run("git commit -m " + "x" * 40000, "big", tmp_path)
    assert (r.returncode, r.stdout) == (0, "")
    assert time.time() - t < 2
    assert hint("git commit -m " + "x" * 3000, tmp_path, sid="big")  # long, under the cap


def test_slow_shapes_stay_under_the_timeout(tmp_path):
    for cmd in ["git status; " * 6700 + "git push", "cat <<EOF\n" * 3000,
                '"\\' * 20000 + "git push"]:
        t = time.time()
        r = run(cmd, "slow", tmp_path)
        assert r.returncode == 0 and r.stdout.strip() == ""
        assert time.time() - t < 2


@pytest.mark.parametrize("raw", [
    b"", b"not json", b"{}", b'{"tool_input":{}}',
    b'{"tool_input":{"command":5}}', b"\xff\xfe",
    b'{"tool_input":{"command":"git commit -m \\u0000"}}'])
def test_bad_input_is_silent_exit_0(raw, tmp_path):
    r = subprocess.run(["bash", str(HOOK)], input=raw, capture_output=True,
                       env=dict(os.environ, TMPDIR=str(tmp_path)), timeout=15)
    assert (r.returncode, r.stdout) == (0, b"")


def test_command_is_never_run_or_echoed(tmp_path):
    assert hint(f"cd $(touch {tmp_path}/pwned) && git commit -m x", tmp_path) == ""
    text = hint("git commit -m SECRETWORD", tmp_path, sid="e")
    assert text and "SECRETWORD" not in text
    for cmd in (f"git commit -m `touch {tmp_path}/pwned2`",
                f"git commit -m '$(touch {tmp_path}/pwned3)'",
                f'git commit -m "$(touch {tmp_path}/pwned4)"'):
        hint(cmd, tmp_path, sid=cmd)
    assert not list(tmp_path.glob("pwned*"))
