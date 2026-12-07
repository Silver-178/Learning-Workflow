# Security policy

## Reporting a vulnerability

Open a private security advisory if the repository host supports it. If it does
not, contact the maintainer through the channel you already use and **do not**
open a public issue with exploit details.

Please include:

- the affected file and, if possible, the commit;
- what an attacker gains;
- the smallest reproduction you can manage, using synthetic data only;
- whether the issue requires a local attacker, a malicious course archive, or a
  malicious submission.

Do not include real learner data, credentials, or material from another person's
installation.

## Scope

In scope:

- the path guard (`scripts/safe_paths.py`) and anything that bypasses it;
- state handling in `scripts/study.py` and `scripts/course_context.py`;
- the public-test execution boundary in `scripts/grade.py`;
- the release build and artifact verifier;
- anything that could write outside the project directory.

Out of scope, by design:

- **Sandboxing submitted code.** Public pytest grading is not a sandbox and is
  documented as such.
- **Formal hidden assessment.** Disabled; it fails closed.
- **Model behaviour.** The prompt layer is a contract, not an enforcement
  mechanism; the program layer is what this project can guarantee.
- **Arbitrary shell commands** run outside this codebase. The path guard
  constrains these scripts, not your shell.

## What the project already refuses

| Condition | Behaviour |
|---|---|
| drive root, UNC root, home or its ancestors as a scan root | refused |
| a link, junction or reparse point in a path or its ancestry | refused |
| unknown or corrupt state database | refused, file untouched |
| archive outside the course directory | refused |
| manifest entry escaping the archive | refused |
| code execution without a consent token for that submission | refused |
| uninstall that would delete learning data or local memory | refused |
| release build without a licence | stamped `PREVIEW_NOT_DISTRIBUTABLE` |

## Known limits, stated plainly

- Check-to-use races and concurrent replacement by the same account are not
  prevented; that needs OS-level isolation.
- The consent token binds an approval to exact bytes. It is not a human
  signature, and it cannot stop a caller willing to compute it.
- Hash integrity proves consistency, not authenticity of historical records.

## Disclosure

Fixes are prepared privately and released with a `CHANGELOG.md` entry under
"Security". Credit is given unless you ask otherwise.
