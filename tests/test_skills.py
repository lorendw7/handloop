"""Acceptance tests for handloop/skills.py (step 13): parse_skill(), load_skills(), skills_prompt(),
load_skill_spec() and with_skills(). Written first by the assistant; they pass once the five
functions work. The last tests also read the example skills in skills/ and the wiring in
handloop/harness.py, which are the assistant's, through the user's functions."""
from pathlib import Path

import pytest

from handloop import harness, skills
from handloop.tools import TOOL_SPECS, ToolError

GOOD = """---
name: trace-across-files
description: Use when the function named in the issue looks correct.
---

# Tracing

1. Read the callers.
"""


def skill(name="alpha", description="Use for alpha work.", body="Do alpha."):
    return {"name": name, "description": description, "body": body}


THREE = [skill(), skill("beta", "Use for beta work.", "Do beta.\n\nThen stop."), skill("gamma-2", "Third.", "G")]


def write(folder: Path, name: str, text: str) -> None:
    (folder / name).mkdir()
    (folder / name / "SKILL.md").write_text(text, encoding="utf-8")


def md(name, description="Use for this.", body="Do it."):
    return f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n"


# ---- parse_skill -----------------------------------------------------------------------------
def test_a_skill_file_becomes_name_description_and_body():
    assert skills.parse_skill(GOOD) == {
        "name": "trace-across-files",
        "description": "Use when the function named in the issue looks correct.",
        "body": "# Tracing\n\n1. Read the callers."}


def test_a_value_may_contain_colons_and_spaces_around_it_are_stripped():
    text = "---\nname:   a1  \ndescription:  Use when: the issue says 'error: x'.  \n---\nbody"
    parsed = skills.parse_skill(text)
    assert parsed["name"] == "a1"
    assert parsed["description"] == "Use when: the issue says 'error: x'."


def test_other_keys_and_blank_lines_in_the_front_matter_are_ignored():
    text = "---\nlicense: MIT\n\nname: a\n\ndescription: d\nallowed-tools: read_file\n---\nbody"
    assert skills.parse_skill(text) == {"name": "a", "description": "d", "body": "body"}


def test_a_rule_line_in_the_body_does_not_end_anything():
    text = "---\nname: a\ndescription: d\n---\nfirst part\n\n---\n\nsecond: part\n"
    assert skills.parse_skill(text)["body"] == "first part\n\n---\n\nsecond: part"


def test_marker_lines_may_have_spaces_around_them_and_windows_line_ends_work():
    text = "--- \r\nname: a\r\ndescription: d\r\n ---\r\nline 1\r\nline 2\r\n"
    assert skills.parse_skill(text) == {"name": "a", "description": "d", "body": "line 1\nline 2"}


def test_indentation_inside_the_body_is_kept():
    text = "---\nname: a\ndescription: d\n---\n\n\n1. Step\n    code()\n\n"
    assert skills.parse_skill(text)["body"] == "1. Step\n    code()"


@pytest.mark.parametrize("text", [
    "",                                                  # nothing
    "# Just Markdown\n\nNo front matter.",               # does not start with ---
    "\n---\nname: a\ndescription: d\n---\nbody",         # --- is not the first line
    "---\nname: a\ndescription: d\nbody without end",    # never closed
    "---\nname: a\nthis line has no colon\ndescription: d\n---\nbody",
])
def test_broken_front_matter_is_an_error(text):
    with pytest.raises(ValueError):
        skills.parse_skill(text)


@pytest.mark.parametrize("key, text", [
    ("name", "---\ndescription: d\n---\nbody"),
    ("name", "---\nname:\ndescription: d\n---\nbody"),
    ("description", "---\nname: a\n---\nbody"),
    ("description", "---\nname: a\ndescription:   \n---\nbody"),
])
def test_a_missing_or_empty_key_is_an_error_that_names_the_key(key, text):
    with pytest.raises(ValueError, match=key):
        skills.parse_skill(text)


@pytest.mark.parametrize("name", ["Fix-Bug", "fix_bug", "fix bug", "fix/bug", "修复"])
def test_a_name_with_other_characters_is_an_error(name):
    with pytest.raises(ValueError):
        skills.parse_skill(md(name))


def test_a_description_may_be_max_description_long_and_no_longer():
    assert skills.parse_skill(md("a", "d" * skills.MAX_DESCRIPTION))["description"] == "d" * skills.MAX_DESCRIPTION
    with pytest.raises(ValueError):
        skills.parse_skill(md("a", "d" * (skills.MAX_DESCRIPTION + 1)))


@pytest.mark.parametrize("text", ["---\nname: a\ndescription: d\n---", "---\nname: a\ndescription: d\n---\n\n  \n"])
def test_an_empty_body_is_an_error(text):
    with pytest.raises(ValueError):
        skills.parse_skill(text)


# ---- load_skills -----------------------------------------------------------------------------
def test_skills_are_read_from_the_folders_and_sorted_by_name(tmp_path):
    write(tmp_path, "zeta", md("zeta", body="Z"))
    write(tmp_path, "alpha", md("alpha", "Use for alpha.", "A\n\nmore"))
    write(tmp_path, "mid-1", md("mid-1"))
    loaded = skills.load_skills(tmp_path)
    assert [s["name"] for s in loaded] == ["alpha", "mid-1", "zeta"]
    assert loaded[0] == {"name": "alpha", "description": "Use for alpha.", "body": "A\n\nmore"}


def test_the_folder_may_be_given_as_a_string_and_text_is_read_as_utf8(tmp_path):
    write(tmp_path, "cn", md("cn", "修 bug 之前用。", "先读测试。"))
    assert skills.load_skills(str(tmp_path)) == [{"name": "cn", "description": "修 bug 之前用。", "body": "先读测试。"}]


def test_folders_without_a_skill_file_and_plain_files_are_skipped(tmp_path):
    write(tmp_path, "real", md("real"))
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "README.md").write_text(md("notes"), encoding="utf-8")
    (tmp_path / "SKILL.md").write_text(md("top"), encoding="utf-8")      # not inside a skill folder
    (tmp_path / "real" / "deeper").mkdir()                                # only one level is read
    (tmp_path / "real" / "deeper" / "SKILL.md").write_text(md("deeper"), encoding="utf-8")
    assert [s["name"] for s in skills.load_skills(tmp_path)] == ["real"]


def test_an_empty_folder_has_no_skills(tmp_path):
    assert skills.load_skills(tmp_path) == []


def test_a_folder_that_does_not_exist_is_not_the_same_as_no_skills(tmp_path):
    with pytest.raises(FileNotFoundError):
        skills.load_skills(tmp_path / "nope")


def test_the_name_must_be_the_folder_name(tmp_path):
    write(tmp_path, "one-name", md("another-name"))
    with pytest.raises(ValueError) as caught:
        skills.load_skills(tmp_path)
    assert "one-name" in str(caught.value) and "another-name" in str(caught.value)


def test_a_broken_skill_file_is_an_error_that_names_its_folder(tmp_path):
    write(tmp_path, "fine", md("fine"))
    write(tmp_path, "broken-one", "no front matter here")
    with pytest.raises(ValueError, match="broken-one"):
        skills.load_skills(tmp_path)


# ---- skills_prompt ---------------------------------------------------------------------------
def test_the_prompt_lists_names_and_descriptions_under_the_header():
    assert skills.skills_prompt(THREE) == (skills.HEADER + "\n- alpha: Use for alpha work.\n"
                                           "- beta: Use for beta work.\n- gamma-2: Third.")


def test_the_prompt_keeps_the_order_given_and_has_no_body_in_it():
    text = skills.skills_prompt([THREE[1], THREE[0]])
    assert text.splitlines()[1:] == ["- beta: Use for beta work.", "- alpha: Use for alpha work."]
    assert "Do alpha." not in text and "Then stop." not in text


def test_without_skills_the_prompt_is_empty():
    assert skills.skills_prompt([]) == ""


# ---- load_skill_spec -------------------------------------------------------------------------
def test_the_tool_schema_has_the_shape_of_the_other_tools():
    spec = skills.load_skill_spec(THREE)
    assert set(spec) == set(TOOL_SPECS[0]) == {"type", "function"}
    assert spec["type"] == "function"
    fn = spec["function"]
    assert set(fn) == {"name", "description", "parameters"}
    assert fn["name"] == skills.TOOL_NAME == "load_skill"
    assert isinstance(fn["description"], str) and fn["description"].strip()
    assert fn["parameters"]["type"] == "object"
    assert fn["parameters"]["required"] == ["name"]
    assert list(fn["parameters"]["properties"]) == ["name"]


def test_the_name_parameter_is_a_string_limited_to_the_skill_names():
    prop = skills.load_skill_spec([THREE[2], THREE[0]])["function"]["parameters"]["properties"]["name"]
    assert prop["type"] == "string"
    assert prop["enum"] == ["gamma-2", "alpha"]
    assert isinstance(prop["description"], str) and prop["description"].strip()


def test_the_schema_does_not_carry_the_bodies():
    assert "Do alpha." not in repr(skills.load_skill_spec(THREE))


# ---- with_skills -----------------------------------------------------------------------------
class Tools:
    """A call_tool() that records what ran and returns a fixed text."""

    def __init__(self, result="ok", error=None):
        self.result, self.error, self.ran = result, error, []

    def __call__(self, name, args):
        self.ran.append((name, args))
        if self.error:
            raise self.error
        return self.result


def test_load_skill_returns_the_body_and_does_not_reach_the_tools():
    tools = Tools()
    call = skills.with_skills(tools, THREE)
    assert call("load_skill", {"name": "beta"}) == "Do beta.\n\nThen stop."
    assert call("load_skill", {"name": "alpha"}) == "Do alpha."
    assert tools.ran == []


def test_other_tools_run_as_before():
    tools = Tools("x = 1")
    args = {"path": "a.py"}
    assert skills.with_skills(tools, THREE)("read_file", args) == "x = 1"
    assert tools.ran == [("read_file", args)]


def test_errors_of_other_tools_are_not_caught_or_changed():
    error = ToolError("There is no file 'nope.py'.")
    with pytest.raises(ToolError) as caught:
        skills.with_skills(Tools(error=error), THREE)("read_file", {"path": "nope.py"})
    assert caught.value is error


@pytest.mark.parametrize("args", [{"name": "delta"}, {"name": "Alpha"}, {}, {"name": None}, {"name": 3},
                                  {"name": ["alpha"]}, {"skill": "alpha"}, None, "alpha"])
def test_an_unknown_or_missing_skill_name_is_a_tool_error_that_lists_the_names(args):
    tools = Tools()
    with pytest.raises(ToolError, match="^There is no skill") as caught:
        skills.with_skills(tools, THREE)("load_skill", args)
    assert all(name in str(caught.value) for name in ("alpha", "beta", "gamma-2"))
    assert tools.ran == []


def test_a_tool_of_that_name_behind_the_wrapper_is_never_called_even_without_skills():
    tools = Tools("from the inner tool")
    with pytest.raises(ToolError, match="^There is no skill"):
        skills.with_skills(tools, [])("load_skill", {"name": "alpha"})
    assert tools.ran == []


# ---- the example skills and the wiring (the assistant's, read through the functions above) ----
def test_the_example_skills_in_the_repository_load():
    loaded = skills.load_skills(harness.SKILLS_DIR)
    assert len(loaded) == 8
    assert all(len(s["body"]) > 200 for s in loaded)


def test_lazy_puts_the_list_in_the_prompt_and_adds_the_tool():
    tools = Tools("x = 1")
    prompt, specs, call = harness.use_skills("lazy", "SYSTEM", TOOL_SPECS, tools, folder=harness.SKILLS_DIR)
    loaded = skills.load_skills(harness.SKILLS_DIR)
    assert prompt == "SYSTEM\n\n" + skills.skills_prompt(loaded)
    assert [s["function"]["name"] for s in specs] == [s["function"]["name"] for s in TOOL_SPECS] + ["load_skill"]
    assert len(TOOL_SPECS) == 5                                   # the shared list was not changed
    assert call("load_skill", {"name": loaded[0]["name"]}) == loaded[0]["body"]
    assert call("read_file", {"path": "a.py"}) == "x = 1"


def test_inline_puts_every_body_in_the_prompt_and_adds_no_tool():
    tools = Tools()
    prompt, specs, call = harness.use_skills("inline", "SYSTEM", TOOL_SPECS, tools, folder=harness.SKILLS_DIR)
    assert prompt.startswith("SYSTEM\n\n")
    assert all(s["body"] in prompt for s in skills.load_skills(harness.SKILLS_DIR))
    assert specs == TOOL_SPECS and call is tools


def test_off_changes_nothing_and_reads_nothing(tmp_path):
    tools = Tools()
    assert harness.use_skills("off", "SYSTEM", TOOL_SPECS, tools, folder=tmp_path / "nope") == ("SYSTEM", TOOL_SPECS, tools)
