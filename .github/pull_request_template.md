## What this changes

<!-- One paragraph. What behaviour is different after this pull request? -->

## Evidence

- Failing test that proves the problem (name and output):
- Command that proves the fix:
- Full suite result (count, not "all green"):

## Checklist

- [ ] A test existed before the fix and failed for the intended reason
- [ ] `pytest -q tests` passes; I have pasted the count
- [ ] `pip check` and `scripts/doctor.py` are clean
- [ ] No test was deleted, skipped or weakened to make this pass
- [ ] No new dependency, or the reason is explained and the lock file is updated
- [ ] The teaching core still contains no client name
- [ ] Nothing writes outside the project directory
- [ ] `CHANGELOG.md` updated if the change is user-visible

## What is not covered

<!-- Limits of this change, and anything a reviewer should try to break. -->
