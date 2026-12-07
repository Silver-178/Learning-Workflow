# Troubleshooting

Every message below is one the code actually emits. If something fails in a way
not listed here, the safe move is to stop and report it rather than editing
state by hand.

## Installation

**`Python 3.12 or 3.13 required; found 3.11`**
The interpreter is outside the supported range. `numpy==2.5.5` requires 3.12 or
newer, so a 3.11 install cannot resolve the lock. Install 3.12/3.13 and re-run.

**`Runtime dependency installation failed. Existing files were left in place`**
The environment was kept deliberately. Fix the network or index and re-run; the
installer reuses the existing `.venv`.

**Install into a path with spaces or Chinese characters**
Supported, and verified. If a tool outside this project mangles the path, run the
installer from inside the folder instead of passing an absolute path.

## Learning state

**`unsupported schema version; refusing to modify the database`**
The course database is newer or older than this build understands. Do not delete
it. Copy it aside and open an issue with the version number.

**`database is missing required tables: attempts`**
Something removed a table. The workflow refuses to recreate it, because silently
rebuilding would mix old and new evidence. Restore a backup or start a new course
ID.

**`database is not a readable SQLite file`**
The file is corrupt or is not a database. It is left byte-for-byte untouched so
you can recover it.

**`no imported course context`**
`resume` needs `data/<kind>/<course>/context.json`. Without it there is no
historical anchor to resume from; use `report` and `plan` instead.

**`archive is outside the course directory`**
A historical archive must live under `data/<kind>/<course>/`. Copy it there; an
in-project path elsewhere is refused so one course cannot read another's history.

## Code execution

**`learner authorisation required; after the learner approves ... re-run with --consent <token>`**
Two things are required: `--trusted-code` (intent) and `--consent <token>`
(bound to that exact submission). Show the learner the token, get their approval,
then re-run. A token for a different answer will not work.

**`frozen tests changed`**
The public test file changed after the question was frozen. Re-freeze the
question; the old attempt keeps its original evidence.

**`test must be an approved public test file`**
Tests must live under `resources/exercism/exercises/practice` or the course's own
`public-tests/`, and be named `<module>_test.py`.

**`formal isolated coding judge unavailable; fail closed`**
By design. Formal hidden assessment stays off until an independent OS-level
isolation boundary exists.

## Uninstall

**`refusing to remove .venv: this interpreter is running from inside it`**
You used the project's own Python. Run the uninstall with a system Python; the
tool refuses rather than leaving a half-deleted environment.

**`uninstall plan refused, nothing was deleted: .pytest_cache: link or reparse point`**
A link appeared where a removable cache should be. Nothing was deleted. Inspect
the link and remove it yourself if it is genuinely a cache.

**`removed=1 failed=1`**
One entry could not be deleted (usually a file lock). The rest were processed.
Close whatever holds the file and re-run; nothing was silently skipped.

## Memory

**`memory/local/ is a link; refusing to write learner memory`**
Someone redirected the memory directory. Remove the link and let the workflow
recreate a real directory.

**`unknown memory file`**
Only the four shipped template names may be materialised. Add your own notes
elsewhere.

## Release builds

**`refusing to build: reserved device name: docs/CON.md`**
A path cannot be extracted on Windows. Rename it.

**`link in the source tree`**
The build refuses symlinks or junctions. Replace them with real files.

Run `python scripts/verify_release.py <artifact> --manifest <manifest>` to check
an artifact without a repository.
