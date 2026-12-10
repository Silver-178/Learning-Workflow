# Today

Today is an agent client whose published documentation describes Community
Skills and account-scoped memory. This project targets it as one possible
client; nothing here depends on it.

## Install

1. Put this folder in a persistent workspace inside your Today account, or
   upload it as an archive and extract it there.
2. Run the installer from that workspace (`install.sh`, or `install.ps1` on
   Windows). It creates a project-local environment and verifies itself.

## Register the skill

- If your Today build offers a Community Skills or custom-skill import flow,
  register this folder once. The root `SKILL.md` is the entry point; do not
  register the two reference modules separately.
- If no such flow exists, keep the folder in the workspace and ask Today to read
  `SKILL.md` before any learning task. This fallback is the only route this
  project can claim.

## First use

After loading the root skill, ask the agent to set up Learning Workflow or start a course. Follow docs/onboarding.md in the persistent workspace. Each new course uses its own kind/ID, onboarding status and memory; reusable global defaults reduce repeated questions. Platform-native invocation and file output capabilities still require actual verification.

## Verify

- Both `professional-study` and `programming-study` are reachable, and only one
  is loaded per session.
- The package starts with an empty `memory/local/` and no course data.
- The formal-assessment boundary is still reported as disabled.

## Not claimed

Today's public documentation does not describe a stable procedure for importing
an arbitrary local folder in every client version. Whether native import works
in your account is unverified here, and this project does not assert it does.

If Today keeps its own account-scoped memory, treat it as extra continuity, not
as the authoritative record. The files under `memory/local/` are the portable
record.
