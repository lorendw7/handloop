---
name: recover-from-failed-edit
description: Use when edit_file answers that old_text was not found, or that old_text appears several times in the file.
---

# When edit_file refuses an edit

edit_file replaces one exact piece of text. It refuses when the text is not in the file exactly as
you wrote it, or when it is there more than once. Sending the same call again gives the same answer.

If old_text was not found:
1. Call read_file on the file again. Do not rely on what you remember of it.
2. Copy the lines from that output, with the same indentation. Four spaces are not a tab, and a
   line may end with spaces you did not see.
3. Make old_text shorter: one whole line that holds the mistake is usually enough.
4. Check the path. A file of the same name may exist in another folder.

If old_text appears several times:
1. Add the line before or after it to old_text, so that the whole piece appears once.
2. Put the same extra line into new_text, or it is deleted.

After a successful edit, read the file once to see that the result is what you meant, then run the tests.
