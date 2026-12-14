---
name: bug-not-covered-by-tests
description: Use when run_tests passes before you have changed anything, so the tests in tests/ do not show the bug from the issue.
---

# Fixing a bug that the tests do not show

If the tests pass on the broken code, they cannot tell you whether your fix works. The issue text
is the only description of what is wrong, so work from it.

1. Write down the example from the issue as input and expected output. If the issue gives several
   examples, keep all of them.
2. Read the function and compute by hand what it returns for that input, line by line. Find the
   line where your hand result first differs from what the issue expects.
3. Change that line. Then compute the example by hand again with the new code. Do the same for one
   ordinary input, to see that the normal case still works.
4. Run the tests. They should still pass; that only shows you broke nothing they cover.
5. Do not add or edit tests to show the bug. Change source files only.

Do not finish on "the tests pass" alone. Finish when the hand computation gives the output the
issue asks for.
