# Qoder

Qoder is an agent client whose skill layout differs between editions. This
package keeps the client-independent core in one folder and expects the client
to read it, rather than shipping a second copy.

## Install

1. Copy this folder into a workspace Qoder can read.
2. Run the installer for your platform from that folder.

## Register the skill

- Open the folder as the workspace.
- If your Qoder edition supports project skills, register the root `SKILL.md`
  once. Do not mirror the reference modules into a client-specific directory:
  duplicated cores drift apart.
- If it does not, ask Qoder to read `SKILL.md` before a learning session.

## Verify

- `scripts/doctor.py` reports `status: PASS`.
- Only one workflow is active per session.

## Not claimed

Compatibility of a specific Qoder edition with folder-based skills has not been
verified for this package, and the Chinese-market build may differ. Nothing here
writes to global settings or installs a hook.
