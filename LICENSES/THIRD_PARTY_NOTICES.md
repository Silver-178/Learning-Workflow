# Licences and provenance

This repository is **mixed-licence**. Read this file before reusing anything.

## 1. Original project code — MIT

Copyright (c) 2026 CyberSilver. Licensed under the MIT License; the full text is
in [`../LICENSE`](../LICENSE).

It covers the work authored for this project:

| Area | Examples |
|---|---|
| Agent instructions | `SKILL.md`, `AGENTS.md`, `references/`, `shared/routing.json`, `shared/runtime-guide.md`, `shared/assessment-rules.md`, `shared/state-contract.md`, `shared/autonomous-study.md`, `shared/output-standards.md` |
| Scripts | `scripts/*.py` |
| Tests | `tests/*.py` |
| Examples | `examples/**` |
| Documentation | `README.md`, `README.zh-CN.md`, `docs/**`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `VERIFICATION.md` |
| Installers and locks | `install.ps1`, `install.sh`, `requirements.lock`, `requirements-dev.lock` |
| Memory templates | `memory/templates/**` |
| CI and templates | `.github/**` |
| Specification documents | `specs/**` |

`shared/learning-core.md` is **not** in this list: see section 3.

## 2. Third-party code and resources — their own licences

These files are copied verbatim from their upstream projects and are **not**
relicensed by this project.

### Exam Cram Coach — MIT

- Upstream: https://github.com/ZeKaiNie/universal-examprep-skill
- Pinned commit: `5a9e16c03e220d5d1a1e8117509a75950f86dccb`
- Copyright (c) 2026 ZeKaiNie
- Files: `upstream/exam-cram-coach/skills/universal-exam-cram-coach/**`
  (12 Python files plus its `LICENSE`, byte-identical to the pinned commit)
- Licence text shipped at `upstream/exam-cram-coach/skills/universal-exam-cram-coach/LICENSE`

This runtime is vendored deliberately: the workflow works offline and does not
download code at install time. Its `SKILL.md` is withheld so the upstream skill
cannot auto-register alongside this one.

### Exercism Python practice exercises — MIT

- Upstream: https://github.com/exercism/python
- Pinned commit: `de643bbdee80f51509500731515fc0e1e999c143`
- Copyright (c) 2021 Exercism
- Files: `resources/exercism/exercises/practice/**` (39 files, byte-identical)
- Licence text shipped at `LICENSES/EXERCISM-MIT-LICENSE.txt`

### Jane Street Socratic Tutor — method reference only

- Upstream: https://github.com/janestreet/agent_skills
- Pinned commit: `45a7e47ad18b692e0df94df5619bc38b482f3d51`
- Licence: MIT
- **No source files from this project are bundled.** Its tutoring method is
  referenced conceptually only.

## 3. Adapted educational material — CC BY-SA 4.0

`shared/learning-core.md` adapts six student-learning method ideas from
**Education Agent Skills** by Gareth Manning:

- Upstream: https://github.com/GarethManning/education-agent-skills
- Pinned commit: `f1a496e012e9efe3fe2969d238b667d0bf710653`
- Copyright (c) 2026 Gareth Manning
- Source licence: Creative Commons Attribution-ShareAlike 4.0 International
  (https://creativecommons.org/licenses/by-sa/4.0/)
- Licence text shipped at
  `LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt`

Methods adapted: retrieve-first gating, teach-back evaluation, stuck-and-error
diagnosis, progressive hint ladder, transfer bridge, unassisted evidence
checkpoint.

**This file remains CC BY-SA 4.0. It is not relicensed as MIT.** The adaptation
is a Chinese-language condensation written for this project: no upstream file is
copied verbatim, and the upstream documents use a different structure (a
five-heading per-skill template with example transcripts). Adaptation is still a
derivative work, so ShareAlike applies to it.

If you redistribute this repository, keep that file's attribution and licence
intact.

## 4. Runtime dependencies — installed, not distributed

Seven pinned packages are installed from PyPI by the installer; none is bundled
here. Their licences are their own: `fsrs`, `numpy`, `pandas`, `pypdfium2`,
`python-dateutil`, `typing_extensions`, `tzdata`. Test tooling (`pytest` and its
dependencies) is separate and equally unbundled.

## 5. Mixed-licence map at a glance

| Content | Licence | May be relicensed? |
|---|---|---|
| Original code and docs (section 1) | MIT | yes, MIT permits it |
| Exam Cram Coach runtime | MIT (ZeKaiNie) | keep its notice |
| Exercism exercises | MIT (Exercism) | keep its notice |
| `shared/learning-core.md` | CC BY-SA 4.0 | **no** — ShareAlike applies |
| Runtime dependencies | their own | n/a, not distributed |

## 6. What this notice is not

A provenance summary, not legal advice. The upstream licence texts shipped in
`LICENSES/` and inside the vendored directory are the authoritative terms for
those components; this file only records what is where.
