# Versioning and compatibility

## Scheme

`MAJOR.MINOR.PATCH`, with a pre-release suffix while the project is unlicensed
and unreleased: `1.0.0-beta.1`, `1.0.0-beta.2`, `1.0.0`.

| Part | Bumped when |
|---|---|
| MAJOR | a change breaks existing course databases, state files, or the documented command surface |
| MINOR | a new capability is added without breaking the above |
| PATCH | a fix that changes no contract |
| Pre-release | anything before the first licence-confirmed release |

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
  reads an old database.
- Historical archives are read-only evidence. A new build may read an older
  archive; it may not rewrite one.

## Support window

Once released, the current MINOR and the previous MINOR receive fixes. Older
lines are documented as unsupported rather than silently left to rot.

## Release checklist

1. Full suite green; count recorded.
2. `pip check` and `doctor.py` clean.
3. Release build twice from the same commit; the two archives must be identical.
4. Artifact verified with no repository present.
5. `CHANGELOG.md` entry written.
6. Licence status confirmed. Original work is MIT (© 2026 CyberSilver); a build
   without `--authorised` still stamps `PREVIEW_NOT_DISTRIBUTABLE`.
