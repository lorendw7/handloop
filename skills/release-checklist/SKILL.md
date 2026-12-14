---
name: release-checklist
description: Use when the user asks you to prepare, tag or publish a new version of a Python package.
---

# Releasing a version of a Python package

1. Decide the version number. Bug fixes only: raise the last number. New features that keep old
   callers working: raise the middle number. A change that breaks callers: raise the first number.
2. Set the number in one place only (pyproject.toml) and check that the package reads it from
   there.
3. Write the changelog entry: date, version, and one line per change that a user can notice, with
   the most important first. Group them as Added, Changed, Fixed, Removed.
4. Run the whole test suite on a clean checkout, on the oldest and the newest supported Python.
5. Build the source archive and the wheel, install the wheel into an empty environment, and import
   the package there.
6. Tag the commit with the version, prefixed with "v". Push the tag only after the build passed.
7. Publish to the test index first, install from it, then publish to the real index.

A published version cannot be replaced. If it is broken, publish the next number and mark the
broken one as yanked.
