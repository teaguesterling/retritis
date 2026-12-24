---
name: duckeyefs-workflow
description: >-
  Use this skill when working with duckeyefs (beta, Linux only): mounting a folder so
  that documents, source code, logs and data files have parsed views as plain files
  (`.@/FILE/outline.tsv`, `doc/sec/KEY`, `ast/fn/NAME`, `data/col/NAME`), when a
  path contains `.@`, or when the user mentions duckeyefs, eyesup or `duckeye --fs`.
version: 0.1.0
---

# duckeyefs — parsed views as files (beta, Linux + FUSE)

## Which tool

| You have | Use |
|---|---|
| a word to search for in plain text | `rg` / `grep` |
| a shell, and one table over many files | the `duckeye` CLI (`duckeye -T --tsv`, `duckeye -f log --tsv`) |
| a PDF, HTML or archive member, or no FUSE | the `duckeye` CLI |
| a reader that takes only files, or globs and `awk` over sections, functions, columns | duckeyefs |

Do not expect duckeyefs to be cheaper than `grep` for a plain lookup.

## Mount and unmount

```sh
# Read-only copy at another path (for an agent or a container)
duckeyefs ~/proj ~/mnt/proj          # ~/mnt/proj must exist
fusermount3 -u ~/mnt/proj

# Linked: `.@` appears inside your own folders, files stay editable
duckeye --fs mount ~/proj            # or: duckeyefs mount ~/proj
duckeyefs status
duckeye --fs unmount ~/proj          # removes the links; the server keeps running
```

Linked mode adds symlinks to each folder and `.@` to `.git/info/exclude`. One server
serves every linked folder of your user. Stop it only if you started it and
`duckeyefs status` lists no linked folder: `fusermount3 -u "$XDG_RUNTIME_DIR/duckeyefs"`.

## Paths

The views of file `F` in folder `P` are in `P/.@/F/`. At the root, `.@/.@/` covers the
whole tree. For a subfolder `P`, a read-only mount has `.@/P/`; a linked folder has
`P/.@/.@/`. `ls`, `rg` and `find` skip `.@`, so name the path. Start with `outline.tsv`;
its `unit` column is the path to read.

| Domain | Paths under `.@/F/` |
|---|---|
| Documents | `doc.md`, `doc/sec/KEY`, `doc/code/KEY.sh`, `doc/table/KEY`, `doc/links.tsv` |
| Code | `ast/fn/NAME` (`Type.name`; add `.py` etc. to drop line numbers), `ast/type/NAME`, `ast/var/NAME`, `ast/imports.tsv` |
| Logs | under `as/log/fmt/auto/`: `log.tsv`, `log/level/error`, `log/source/NAME` |
| Data | `data.tsv`, `data/col/NAME`, `data/schema.tsv`, `data/summary.tsv` |
| Any | `dynamic/TERM/.../hits` (or `units.tsv`), `bin/search WORDS`, `bin/select SELECTOR` |
| Other file names | `as/MODEL/fmt/FORMAT/...`, such as `as/data/fmt/csv/data.tsv` |

`dynamic/` terms are `text:` `sel:` `kind:` `name:` `in:` `lines:` `level:` `source:`,
combined with AND. Quote the path.

## Examples (run from the mount or the linked folder)

One section of a document:

```sh
cat docs/.@/guide.md/outline.tsv            # find the unit
cat docs/.@/guide.md/doc/sec/ports          # that section, with line numbers
.@/.@/bin/search WIDGET_PORT                # which sections or functions hold a word
```

One function in a code tree:

```sh
cat src/.@/server.py/outline.tsv
cat src/.@/server.py/ast/fn/WidgetStore.add
cat '.@/src/dynamic/name:*serve*/units.tsv'
```

A log and a data file:

```sh
cat logs/.@/app.log/as/log/fmt/auto/log/level/error
cat data/.@/users.csv/data/schema.tsv
cat data/.@/users.csv/data/col/name
cat .@/stock.dat/as/data/fmt/csv/data.tsv   # unknown extension
```

To keep a format for a file: `duckeyefs set -f data:csv stock.dat` (writes
`.duckeye-formats` in the current folder; `--list`, `--clear FILE`).

## Troubleshooting and limits

- A view is only `error.txt`: read it. For a missing DuckDB extension, run
  `duckeye --init`.
- `bin/duckdb` on a document or source file fails with "needs the markdown extension"
  or "read_ast does not exist": add `LOAD markdown; LOAD duck_block_utils;
  LOAD sitting_duck; LOAD panduck;` to `~/.duckdbrc`.
- `as/doc/fmt/markdown/` fails for a file without a markdown name.
- `log.tsv` is empty or `log/level/` is missing: the format was not detected. Use
  `as/log/fmt/auto/`, or a name from `ls .@/FILE/as/log/fmt/`.
- `XDG_RUNTIME_DIR` through a symlink: linked mode can report that the mount did not come
  up, then mount later. Use the real path; `fusermount3 -u` the late mount.
- "Transport endpoint is not connected": `fusermount3 -u` the stale mount.
- Every view is read only. A view can be about 1 second stale after an edit.
- Linked `.@` entries break in a container; use a mount there.

## Docs

Under `https://duckeye.readthedocs.io/en/latest/duckeyefs/`:
[getting started](https://duckeye.readthedocs.io/en/latest/duckeyefs/getting-started/) ·
[paths](https://duckeye.readthedocs.io/en/latest/duckeyefs/paths/) ·
[queries and verbs](https://duckeye.readthedocs.io/en/latest/duckeyefs/queries/) ·
[modes and options](https://duckeye.readthedocs.io/en/latest/duckeyefs/modes/) ·
[agents](https://duckeye.readthedocs.io/en/latest/duckeyefs/howto-agent/) ·
[troubleshooting](https://duckeye.readthedocs.io/en/latest/duckeyefs/troubleshooting/)
