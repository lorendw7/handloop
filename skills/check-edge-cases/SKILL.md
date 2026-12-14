---
name: check-edge-cases
description: Use after your fix makes the issue's example work and before you give the final answer, to check the inputs near the example.
---

# Checking a fix beyond the example in the issue

A fix that works for the one example in the issue may still be wrong for the inputs next to it.
The first fix that comes to mind is often of that kind. Before you finish, read your changed
function once more and go through this list. Skip the lines that cannot apply.

- Empty input: an empty list, an empty string, zero items.
- One element, and exactly two elements.
- The boundary itself: if the code compares with `<`, try the value where `<` and `<=` differ.
- Even and odd lengths, if anything is divided by two or indexed from the middle.
- Negative numbers and zero, if there is arithmetic or rounding.
- Upper case, lower case and extra spaces, if text is compared.
- The caller's data: does the function change a list or dictionary that was passed in, or a
  default argument that is shared between calls?
- More than one occurrence: several matches, repeated values, overlapping ranges.

For each line that applies, compute by hand what the new code returns. If one is wrong, the fix is
too narrow: change the rule in the code, do not add a special case for that input.
