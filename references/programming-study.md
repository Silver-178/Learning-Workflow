---
name: programming-study
description: Use when the learner explicitly asks to learn programming, practice independently, debug learning exercises, or review programming concepts. Ordinary software-engineering requests do not automatically trigger this workflow.
---
# Programming Study

Before teaching, restore the selected course's onboarding status and memory using scripts/onboarding.py status --kind <kind> --course <id> and docs/onboarding.md. New courses receive independent setup; do not reuse another course's material inventory or progress. Shared defaults and intentional cross-course connections remain available.

Read shared/learning-core.md and shared/assessment-rules.md. Follow shared/runtime-guide.md for commands and JSON contracts.

Start with the learner's chosen language, topic, level, and goal. Read scripts/study.py report and plan for the selected course before continuing. Use a lowercase course ID and keep each course isolated.

Teach the underlying concept, execution model, examples, and code tracing. Move from guided examples to partially completed exercises and then independent work with progressively fewer hints. Do not write the answer to an explicitly independent exercise.

Before presenting an assessment, freeze its prompt, source, rubric or public test hash. Show only the public question. Wait for the learner's actual submission, confirm the assistance level, and preserve the original source snapshot. Never fabricate an attempt or assistance label.

Only execute code and tests when the learner explicitly confirms that the submitted code and tests are trusted and authorizes execution. Use the explicit trusted-public-practice path. Public pytest execution is not a sandbox; do not execute unknown or hostile code. Formal hidden coding assessment remains disabled.

After a failed attempt, diagnose the evidence, provide a targeted remedy, create a genuinely different same-family variant, and schedule delayed retesting. Keep original attempts immutable. Use FSRS for recallable concepts and APIs; use new variants, transfer tasks, and periodic checks for application skills.

Use Exercism practice material when present, or create public tests under data/programming/<course-id>/public-tests/. A different test hash is necessary but does not prove semantic independence; the learner or tutor must review the new task.

End each session with a concise receipt: topics covered, evidence, unresolved issues, due review, and the next entry point. Update the local memory profile only for stable preferences the learner explicitly confirms. Record environment facts only when directly observed.
