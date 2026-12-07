# Codex

Codex reads project-level instructions from the repository it is opened in. This
package uses the same folder-based layout: the root `SKILL.md` is the entry
point and `references/` holds the two workflow modules.

## Install

1. Clone or copy this folder to a stable location on the machine.
2. Run the installer for your platform. It creates a project-local environment
   and verifies itself.

## Register the skill

- Open Codex with this folder as the project root.
- If your Codex build discovers project skills from a folder, register this
  folder once; do not copy the two reference modules into a second location.
- If it does not, ask Codex to read `SKILL.md` at the start of a learning
  session.

## Verify

- Only one of the two workflows is active in a session.
- `scripts/doctor.py` reports `status: PASS`.

## Not claimed

This project does not install Codex skills globally, does not modify
`~/.codex`, and does not claim that Codex discovers this folder automatically in
every version. Earlier internal attempts to mirror skills into per-client
directories were deliberately dropped: one core, many thin adapters.
