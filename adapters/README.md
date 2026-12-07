# Client adapters

The teaching core in `scripts/` and `shared/` is client-neutral. These notes
cover only how to point a specific agent at this folder.

**None of these clients is claimed to install this package automatically.** Each
note describes a documented, manual route and says what has actually been
verified. If your client's UI differs from the note, follow the client and treat
the note as stale.

| Client | Adapter | Verified here? |
|---|---|---|
| Today | [today.md](today.md) | no — no client account available |
| Codex | [codex.md](codex.md) | no |
| OpenCode | [opencode.md](opencode.md) | no |
| Antigravity | [antigravity.md](antigravity.md) | no |
| Qoder | [qoder.md](qoder.md) | no |

Every adapter follows the same shape: install, point the client at the root
`SKILL.md`, confirm the two workflows are visible but mutually exclusive, and
check the boundaries below.

Boundaries that hold for every client:

- The package is not a sandbox and does not run unknown code.
- Formal hidden coding assessment stays disabled.
- Nothing is written outside the project folder, and no global configuration or
  global hook is created.

If a client offers no skill-import flow at all, keep the folder in a persistent
workspace and load the root `SKILL.md` explicitly at the start of a learning
session. That fallback works everywhere and is the only route this project
claims.

## Not claimed

No client listed above is verified for native automatic installation by this
project. The adapters describe a documented manual route only. Where a note and
your client's behaviour disagree, the client is right and the note is stale.
