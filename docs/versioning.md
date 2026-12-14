# Versioning and compatibility

## Scheme

The project uses MAJOR.MINOR.PATCH version numbers, with a pre-1.0 exception described below. The first usable release is
`v0.1.0`. It is a normal release, not a beta or pre-release.

The `0.y.z` series means the project is in initial development: compatibility is not
guaranteed across MINOR releases. Breaking changes must still be documented, and
data migrations must be tested. The project will declare its stable compatibility
contract at `v1.0.0`.

| Part | Bumped when |
|---|---|
| MAJOR | After 1.0.0, a change breaks a documented stable interface or stored-data contract |
| MINOR | A capability is added; before 1.0.0 this may also include a documented contract change |
| PATCH | A backward-compatible bug, security, or documentation fix; before 1.0, a maintainer-approved compatible feature bundle |
| Pre-release | Used only for explicitly labelled preview builds; not used for v0.1.0 |

During initial 0.x development, compatible feature bundles may use a patch-number increment by explicit maintainer decision (for example v0.1.5 for the onboarding and course-memory update). This is a project-specific pre-1.0 convention, not strict SemVer for feature additions. Document compatibility changes and migrations regardless of version number. The stable compatibility commitment remains reserved for 1.0.0.

## What counts as a breaking change

- A `study.py` command renamed, removed, or given new required arguments.
- The SQLite schema version changing without a migration path.
- The on-disk shape of `data/<kind>/<course>/` or `memory/local/` changing in a
  way that loses information.
- A previously accepted course ID or JSON contract becoming invalid.
- The supported Python range narrowing.

## State compatibility

- The database carries `PRAGMA user_version`. A build refuses any version it
  does not understand rather than repairing it.
- A version bump that changes the schema must ship a migration and a test that
  reads an old database. V0.2.1 migrates SQLite user_version=1 to 2 by adding
  Lesson session/review tables and scheduler-mode events transactionally; the
  existing concepts, questions and attempts remain intact.
- Historical archives are read-only evidence. A new build may read an older
  archive; it may not rewrite one.

## Support window

During the 0.x series, fixes target the current MINOR line and the immediately
previous MINOR line where practical. Older lines are documented as unsupported.
After 1.0.0, the current MINOR and previous MINOR receive fixes.

## Release checklist

1. Full suite green; count and skipped tests recorded.
2. `pip check` and `doctor.py` clean.
3. Release build twice from the same commit; the two archives must be identical.
4. Artifact verified with no repository present; tamper self-test must reject a modified archive.
5. `CHANGELOG.md` entry written and release tag matches the manifest version.
6. Rights-holder authorisation confirmed. Original work is MIT (© 2026 CyberSilver);
   third-party notices and `shared/learning-core.md` CC BY-SA 4.0 remain separate.
7. The release workflow uses `--authorised` only after all CI jobs pass.
