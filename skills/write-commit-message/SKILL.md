---
name: write-commit-message
description: Use when the user asks you to write a git commit message or a pull request title for a change.
---

# Writing a commit message

A commit message is read by someone who has not seen the change and wants to know whether it
matters to them.

1. First line: at most 60 characters, in the imperative ("Fix rounding of tax", not "Fixed" or
   "Fixes"). No full stop at the end. Say what changes for the user of the code, not which file
   was touched.
2. Leave the second line empty.
3. Body: why the change was needed, and what was wrong before. Say what you tried and rejected if
   the obvious fix does not work. Wrap lines at 72 characters.
4. Mention the issue number on its own line at the end, like "Closes 123".
5. One commit, one reason. If the message needs the word "and", ask whether it is two commits.

Do not describe the diff line by line; the diff does that. Do not write "minor changes" or
"update code". If the change breaks existing callers, start the body with "BREAKING:" and say what
they must do.
