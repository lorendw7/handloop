"""Skills: instructions that the model loads when it needs them.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 13). The assistant does not write code here.

A skill is a folder with a file SKILL.md in it: a few lines of front matter (a name and a
one-line description) and then a body of instructions, in Markdown.

    skills/
        trace-across-files/
            SKILL.md        ---
                            name: trace-across-files
                            description: Use when the function named in the issue looks correct ...
                            ---

                            # Tracing a bug into another file
                            1. ...

Putting every body in the system prompt costs its tokens on every model call, whether the task
needs that skill or not. So only the names and descriptions go into the system prompt, and the
model gets a tool, load_skill, that returns one body. This is called progressive disclosure. What
it saves and what it costs (the model must notice that it needs a skill, and spend a step loading
it) is what step 13 measures.

A skill is a dict with exactly three keys: {"name": ..., "description": ..., "body": ...}.

Nothing here touches loop.py: the list goes into the system prompt, the tool into tool_specs, and
with_skills() wraps call_tool() like the wrappers of steps 6 and 11. The example skills are in
skills/ and the wiring is in handloop/harness.py (use_skills), both written by the assistant.
"""
from typing import Callable

from handloop.tools import ToolError  # noqa: F401 - with_skills() raises it

TOOL_NAME = "load_skill"
MAX_DESCRIPTION = 200    # characters; every description is sent with every model call
HEADER = ("Skills are instructions for particular kinds of work. Before work that a skill covers, "
          "call load_skill with its name and follow what it returns.")


def parse_skill(text: str) -> dict:
    """Split the text of one SKILL.md into {"name", "description", "body"}.

    The format, read line by line (text.splitlines()); a "---" line is a line that is "---" after
    stripping the white space around it:
    - The first line must be a "---" line. Front matter runs to the next "---" line; only that
      one closes it, so a "---" line later in the body (a horizontal rule in Markdown) is body.
    - A front matter line is "key: value". Split at the first ":" only (a value may contain
      colons) and strip the white space around both parts. Blank lines are skipped. Keys other
      than name and description are allowed and ignored (real skills carry a licence and more).
    - The body is every line after the closing "---" line, joined with "\\n", with the white space
      at its two ends stripped.

    Raise ValueError, with a message that says what is wrong, when:
    - the first line is not a "---" line, or front matter is never closed;
    - a front matter line that is not blank has no ":";
    - name or description is missing or empty (the message names the key);
    - name is anything but lower-case letters, digits and "-" (it is put into the system prompt
      and into a JSON schema, and it is a folder name);
    - description is longer than MAX_DESCRIPTION characters;
    - the body is empty.

    This is not a YAML parser: quotes are not removed and a value cannot run over several lines.
    """
    raise NotImplementedError("step 13: write parse_skill()")


def load_skills(folder) -> list[dict]:
    """Read every skill in a folder: each directory directly inside it that has a file SKILL.md.

    :param folder: a path (str or Path). If it does not exist, let the FileNotFoundError out: a
        wrong path must not look like "no skills".
    :return: the skills, sorted by name.

    - A directory without SKILL.md, and a plain file in `folder`, are skipped.
    - Read SKILL.md as UTF-8 and parse it with parse_skill().
    - The name in the front matter must equal the directory's name; otherwise raise ValueError
      that shows both.
    - When parse_skill() raises ValueError, raise a ValueError that also names the directory, so
      that the person who wrote the skill knows which file to fix.
    """
    raise NotImplementedError("step 13: write load_skills()")


def skills_prompt(skills: list[dict]) -> str:
    """The text for the system prompt: what skills there are, not what they say.

    - No skills: return "".
    - Otherwise HEADER, then one line per skill, in the order given, all joined with "\\n":
          - <name>: <description>
    No body appears in it.
    """
    raise NotImplementedError("step 13: write skills_prompt()")


def load_skill_spec(skills: list[dict]) -> dict:
    """The schema of the load_skill tool, in the format of handloop.tools.TOOL_SPECS.

    {"type": "function", "function": {"name": TOOL_NAME, "description": ..., "parameters": ...}}
    - One parameter, "name": a string, required, with "enum" set to the skills' names in the order
      given. The enum tells the model (and a server that constrains the output) which names exist.
    - Both descriptions (the tool's and the parameter's) are yours to write and must not be empty.
      They are part of the prompt: the model decides from them when to call the tool.
    """
    raise NotImplementedError("step 13: write load_skill_spec()")


def with_skills(call_tool: Callable[[str, dict], str], skills: list[dict]) -> Callable[[str, dict], str]:
    """Return a call_tool(name, arguments) that answers load_skill itself.

    - A tool other than TOOL_NAME runs as before: same arguments, its result returned unchanged,
      its exceptions not caught.
    - TOOL_NAME never reaches the inner call_tool. Return the body of the skill whose name is
      arguments["name"], exactly as it is.
    - Raise ToolError when arguments is not a dict, or its "name" is missing, not a string, or
      not the name of a skill. The message is for the model: it starts with "There is no skill"
      and lists the names that exist, so that the next call can be right (with feedback_errors
      the loop sends it back).
    """
    raise NotImplementedError("step 13: write with_skills()")
