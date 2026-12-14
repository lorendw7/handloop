---
name: database-migration
description: Use when a change adds, removes or renames a column or a table in a SQL database that already holds production data.
---

# Changing a database schema that is in use

The old code and the new code run at the same time during a deployment. Every step of a migration
must work with both.

1. Adding a column: add it as nullable or with a default. Never add a NOT NULL column without a
   default to a table that has rows.
2. Renaming a column: do not rename. Add the new column, write to both, copy the old values in
   batches, switch reads, and remove the old column in a later release.
3. Removing a column: first release code that does not read or write it. Remove it one release later.
4. Indexes on large tables: create them without locking writes (in PostgreSQL, CREATE INDEX
   CONCURRENTLY), outside a transaction.
5. Backfills: in batches of a few thousand rows with a pause between them, never one UPDATE over
   the whole table.
6. Every migration has a tested way back, or a written reason why there is none.

Before running it, check the row count of the table and time the migration on a copy of the data.
