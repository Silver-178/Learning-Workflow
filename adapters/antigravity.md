# Antigravity

Antigravity is an agent client with its own workspace conventions. This project
only requires that the client can read files from the folder it is opened in.

## Install

1. Copy this folder into a workspace Antigravity can read.
2. Run the installer for your platform from that folder.

## Register the skill

- Open the folder as the workspace.
- If your build supports project skills, register the root `SKILL.md` once.
- If not, ask the agent to read `SKILL.md` at the start of each learning
  session.

## Verify

- `scripts/doctor.py` reports `status: PASS`.
- The two workflows are mutually exclusive in practice.

## Not claimed

This project has not been verified inside a live Antigravity session. It does
not install anything globally and does not create client-side hooks. Treat the
steps above as the documented manual route, not as a supported integration.
