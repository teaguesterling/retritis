---
name: jetsam-workflow
description: |-
  Git and GitHub work goes through jetsam. To commit named files and push, do not load this skill. Run in Bash:
  jetsam ship -m '<message>' --include <file> --no-pr --execute
  No plan, no confirm. It commits only that file, pushes, and prints "✓ Staged 1 files", "✓ Committed: <message> (<sha>)", "✓ Pushed to origin/<branch>". A failure prints ✗ and exits 1.
  For several files, repeat --include, one for each file, in the same call. Each must match a changed file, or the command prints ✗ No changed files match include pattern '<name>'; nothing was committed. --include is a glob; for a name with [ * ?:
  jetsam save -m '<message>' --execute '<file>' && jetsam sync --execute
  Commit without push: the save command alone. The message may span lines, so trailers go inside it. In another repository, start with cd <repo> &&.
  Load this skill for pull requests, merges, releases, tags, branch work, or a ✗ you cannot explain.
version: 1.2.0
---

# Jetsam Git Workflow

## Commit and push: the CLI, in one Bash call

No plan, no `confirm()`, no look at the state first.

| Goal | Command |
|---|---|
| Commit one file and push | `jetsam ship -m '<message>' --include <file> --no-pr --execute` |
| Commit several files and push | `jetsam ship -m '<message>' --include <file> --include <file> --no-pr --execute` |
| Commit, no push | `jetsam save -m '<message>' --execute '<file>' '<file>'` |
| Push commits that exist | `jetsam sync --execute` |

- `--include` is a glob pattern, relative to the current folder: `'f[1].txt'`
  commits `f1.txt`. Repeat it for each file; each pattern is added. Each pattern
  must match a changed file: if one does not, or one is empty, the command
  prints `✗ No changed files match include pattern '<name>'; nothing was
  committed` (or `✗ An empty include pattern was given; ...`), exits 1 and
  commits nothing. For a name with `[`, `*` or `?`, use `save` with the quoted
  name; its file arguments are literal.
- **Always pass `--no-pr` to `ship`** unless you want a pull request.
- A multi-line message goes inside the quotes. Put trailers such as
  `Co-Authored-By:` there.
- A file that you did not name stays out of the commit, staged or not.
- `sync` stashes other uncommitted changes and restores them, except on a
  conflict (below). A change that was staged comes back unstaged.
- The CLI acts on the current folder. For another repository:
  `cd <repo> && jetsam ...`

**When it fails** (`✗`, exit 1):

- `No changed files match include pattern`: nothing was committed. Check the
  file name and the folder.
- `push: ... [rejected]`: the commit exists and the remote has newer work. Run
  `jetsam fetch && jetsam sync --execute`. Do not commit again.
- `merge` or `rebase` in `sync`, with a conflict: the repository stays mid-merge
  (default branch) or mid-rebase (other branches). Your other uncommitted changes
  stay in the stash, and the output does not say so. Recover as follows.

**Recover from a `sync` conflict:**

1. `git stash list`. Note if `stash@{0}` is `jetsam sync auto-stash`.
2. Then give up, or resolve:
   - Give up: `git merge --abort`, or `git rebase --abort`.
   - Resolve: edit the files, `git add <file>`, then `git commit --no-edit`
     (merge) or `GIT_EDITOR=true git rebase --continue` (rebase; repeat if it
     stops again). Then `jetsam sync --execute`.
3. Only if step 1 showed the auto-stash: `git stash pop`.

Reads: `jetsam status`, `log`, `diff`, `show`, `checks`, `prs`, `runs`,
`run-view <id>`, `issues`. Each takes `--help`.

## Pull requests, releases, tags, branches: plan, then confirm

These steps are hard to undo, so read the plan before it runs. With the jetsam
MCP server, a workflow tool returns a plan and `confirm(id=...)` runs it.
Without the server, run the CLI with `--dry-run`, then with `--execute`.

| Goal | MCP tool | CLI |
|---|---|---|
| Commit, push, open a PR | `mcp__plugin_jetsam_jetsam__ship` | `jetsam ship -m '<title>' --include <file>` |
| Open a PR with a body | none | `jetsam pr create -t '<title>' -b '<body>'` |
| Merge the PR and clean up | `mcp__plugin_jetsam_jetsam__finish` | `jetsam finish` |
| New branch for an issue or feature | `mcp__plugin_jetsam_jetsam__start` | `jetsam start <target>` (`-w`: worktree) |
| Change branch | `mcp__plugin_jetsam_jetsam__switch` | `jetsam switch <branch>` |
| Prune merged branches | `mcp__plugin_jetsam_jetsam__tidy` | `jetsam tidy` |
| Release | `mcp__plugin_jetsam_jetsam__release` | `jetsam release <tag>` |
| Tags | `mcp__plugin_jetsam_jetsam__tag` | `jetsam tag create\|delete\|push <name>` |

`pr create` has no `--dry-run`: it opens the PR at once.

**Force push after a rebase or an amend: use git, not `sync`.** `jetsam sync`,
with or without `--force-with-lease`, first replays onto the old remote branch,
which undoes the rebase. Run:

`git push --force-with-lease --force-if-includes`

It refuses (exit 1) if the remote has commits that your branch never held.

PR comments and reviews are MCP tools (`pr_view`, `pr_comments`, `pr_comment`,
`pr_review`, `issue_close`), all with the prefix `mcp__plugin_jetsam_jetsam__`.

## MCP plan details

- `show_plan(id=...)` shows a plan again, `modify_plan(id=..., message=...,
  exclude=...)` changes it, and `cancel(id=...)` drops it.
- Errors from workflow tools are `{error, message, recoverable}`. The `git`
  passthrough returns `{ok, stdout, stderr, returncode}`: read `returncode`.
  A `git grep` with no match is `returncode: 1` and is not an error.

## Another repository

**Commit and push: the same CLI forms, after `cd`.**

`cd <repo> && jetsam ship -m '<message>' --include <file> --no-pr --execute`

File names are relative to that folder. The CLI has no `cwd` flag. It assumes
that `JETSAM_ACTIVE_ROOT` is not set in the shell; if it is set, `unset` it
first, or jetsam reads that repository instead.

### MCP tools: use `cwd=`, NOT `git -C`

Every workflow verb (`status`, `save`, `sync`, `ship`, `start`, `finish`,
`tidy`, `release`, `tag`, `log`, `diff`, `switch`, `pr_*`, `issues`,
`issue_close`, `checks`) accepts `cwd: str | None = None` (as of jetsam
`33d5869`, 2026-06-06). Set it to operate on another repo.

**Omitting it is not the same as "use the current repo".** When `cwd` is
omitted the verb falls back to the session's `active_root`, which this
plugin's `.mcp.json` seeds from `${PWD}` -- the directory `claude` was
launched from. That is the right repo for most sessions and the wrong one
whenever the work moved to a worktree or another project. Measured
2026-11-03: with `active_root` set to one repo, `status()` answered for it
while `log()` and `diff()` answered for the server's own directory, and
neither said so. **Confirm the subject from `repo_root` in the reply before
acting on it.**

**For a plan, a pull request or a read in another repository, pass `cwd=` to
the workflow verb. Do NOT fall through to
`mcp__plugin_jetsam_jetsam__git(args=["-C", path, ...])`:** the passthrough skips
the plan and the structured state that the workflow verbs return.

```
mcp__plugin_jetsam_jetsam__status(cwd="/path/to/other")
mcp__plugin_jetsam_jetsam__diff(cwd="/path/to/other")
```

The `mcp__plugin_jetsam_jetsam__git` passthrough (which supports `-C <path>`) is the
fallback ONLY for operations no workflow verb covers: LFS hook bypass with
`--no-verify`, admin-bypass merges, cross-fork pushes, heredoc commit
bodies. If a verb covers it, use the verb with `cwd=`.

## Session config — `mcp__plugin_jetsam_jetsam__config`

Available in jetsam 1.1.2+ (released, on PyPI; merged to main). In-memory
only — wiped on server restart.

```
mcp__plugin_jetsam_jetsam__config()                                    # read current
mcp__plugin_jetsam_jetsam__config(set={"active_root": "/path/to/repo"}) # update
mcp__plugin_jetsam_jetsam__config(reset=true)                          # revert to env-seed
```

**The `active_root` key is the cross-repo ergonomics shortcut.** Set it once
and every workflow verb's `cwd=None` falls back to it instead of the
server's process cwd. Explicit `cwd=...` on a single call still wins. For
single cross-repo operations the per-call `cwd=` is still cleaner; for
multi-step work in a non-default repo, `config(set={"active_root": X})` is
the better path.

Common keys (shared with squackit/blq when they get config):
- `active_root` — fallback when verb's `cwd=` is omitted
- `log_level` — debug | info | warn | error

Jetsam-specific:
- `default_sync_strategy` — rebase | merge
- `default_base_branch` — override for "main"
- `signing_required` — fail fast if GPG isn't configured
- `auto_confirm_safe_verbs` — list of verbs that bypass `plan→confirm`

Env-var seeding at MCP server launch (via `.mcp.json` env block):
`JETSAM_ACTIVE_ROOT`, `JETSAM_LOG_LEVEL`, `JETSAM_DEFAULT_SYNC_STRATEGY`,
`JETSAM_DEFAULT_BASE_BRANCH`, `JETSAM_SIGNING_REQUIRED`,
`JETSAM_AUTO_CONFIRM_SAFE_VERBS`. These are read once at launch; the server
holds the values in RAM. `config(reset=true)` reverts to those seed values,
not hardcoded defaults.

**`JETSAM_ACTIVE_ROOT` is seeded to `${PWD}` by this plugin's `.mcp.json`**, so
`active_root` is the directory `claude` was launched from. Use `${PWD}`, not
`${CLAUDE_PROJECT_DIR}`: an `.mcp.json` `env` value is an ordinary
environment-variable reference, and nothing sets `CLAUDE_PROJECT_DIR` for MCP
config. Measured on Claude Code 2.1.317 — `${PWD}` and `${HOME}` expand,
`${CLAUDE_PROJECT_DIR}` reports `Missing environment variables`.

**Name the repository on every call that is not about the session's own
directory.** The seed covers the common case and nothing else. When the work is
in a worktree or another project, pass `cwd="<repo path>"`, or set it once with
`config(set={"active_root": "<repo path>"})`. A verb that resolves the wrong
repository answers confidently and gives no hint it did: measured 2026-11-03,
with `active_root` set to one repo, `log()` and `diff()` still answered for the
server's own directory while `status()` answered for `active_root`. Confirm the
subject from `repo_root` in the reply before acting on it.

Validation is strict + atomic: unknown keys raise, invalid values raise,
either way the in-memory config is left unchanged.
