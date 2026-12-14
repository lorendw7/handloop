---
name: trace-across-files
description: Use when the function named in the issue looks correct when you read it, or when it gets its values from another file.
---

# Tracing a bug into another file

The issue names the place where the wrong result shows. The mistake is often somewhere else: in a
helper, a constant or a table that this function uses.

1. In the function the issue names, list every name it does not define itself: functions it calls,
   constants, dictionaries, imported names.
2. For each of them, find the definition with search_code (for example `def tax_rate` or
   `RATES =`), and read that file.
3. Follow the value from the issue's example by hand: what goes in, what each step returns. Stop
   at the first step whose result is already wrong. That step holds the bug.
4. Fix the bug where it is. Do not correct the wrong value later in the caller: other callers of
   the same helper would still get it.
5. Before you finish, search for other users of what you changed and check that your fix is right
   for them too.

A sign that you are in the wrong file: your fix needs a special case for the exact value in the issue.
