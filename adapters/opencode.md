# OpenCode

OpenCode supports project-level skills and commands. This package needs no
OpenCode-specific code: the root `SKILL.md` is a standard skill entry point.

## Install

1. Copy this folder somewhere persistent, or open the repository directly.
2. Run the installer for your platform. It creates a project-local environment
   and verifies itself.

## Register the skill

- Open OpenCode with this folder as the working directory.
- If project skills are discovered automatically, the root `SKILL.md` is enough.
  Do not duplicate the two reference modules into another skills directory.
- Otherwise, ask OpenCode to read `SKILL.md` before a learning session.

## Verify

- `scripts/doctor.py` reports `status: PASS`.
- Both workflows are described, and only one is loaded per session.

## Not claimed

Nothing here writes to your global OpenCode configuration, and this project does
not claim native skill discovery for every OpenCode release. The skill is a
folder of instructions plus small scripts; any client that can read files can
use it explicitly.
