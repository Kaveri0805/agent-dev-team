"""An offline, scripted run of the full team on one benchmark task.

No API key needed. The script is realistic on purpose: the Developer's first fix
is incomplete, the Tester's tests catch it, and the orchestrator sends the work
back before the Reviewer approves. Real runs use the same code path with Claude.
"""

from __future__ import annotations

from agent_team.llm.fake import ScriptedLLM, tool_call

FIRST_TRY = "    return len(text.split())\n"
FIXED_MODULE = '''"""Small text statistics helpers."""

import re

_WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)*")


def word_count(text: str) -> int:
    """Return the number of words in `text`."""
    return len(_WORD.findall(text))


def char_count(text: str, include_spaces: bool = True) -> int:
    """Return the number of characters in `text`."""
    if include_spaces:
        return len(text)
    return len(text.replace(" ", ""))
'''

NEW_TESTS = """import pytest
from textstats import word_count


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Hello,  world !", 2), ("", 0), ("don't stop", 2), ("a\\tb\\nc", 3)],
)
def test_word_count_rules(text: str, expected: int) -> None:
    assert word_count(text) == expected
"""

MODULE = "src/textstats/__init__.py"


def word_count_script() -> ScriptedLLM:
    return ScriptedLLM(
        {
            "planner": [
                tool_call("repo_map"),
                tool_call("read_file", path=MODULE),
                tool_call(
                    "submit",
                    summary="Count words with a regex instead of splitting on single spaces.",
                    files_to_change=[MODULE],
                    steps=[
                        "Replace text.split(' ') in word_count with a word regex",
                        "Treat apostrophes inside words as part of the word",
                    ],
                    acceptance_criteria=[
                        "word_count('Hello,  world !') == 2",
                        "word_count('') == 0",
                        'word_count("don\'t stop") == 2',
                        "tabs and newlines separate words",
                    ],
                ),
            ],
            "developer": [
                # first attempt: handles whitespace but not punctuation
                tool_call("read_file", path=MODULE),
                tool_call(
                    "replace_in_file",
                    path=MODULE,
                    old='    return len(text.split(" "))\n',
                    new=FIRST_TRY,
                ),
                tool_call("submit", summary="Split on any whitespace.", files_changed=[MODULE]),
                # second attempt, after the failing test report
                tool_call("write_file", path=MODULE, content=FIXED_MODULE),
                tool_call("run_tests"),
                tool_call(
                    "submit",
                    summary="Count regex word tokens so punctuation is ignored.",
                    files_changed=[MODULE],
                ),
            ],
            "tester": [
                tool_call("write_file", path="tests/test_word_count.py", content=NEW_TESTS),
                tool_call("run_tests"),
                tool_call(
                    "submit",
                    tests_added=["tests/test_word_count.py"],
                    notes="The punctuation case fails on the current code.",
                ),
            ],
            "reviewer": [
                tool_call("git_diff"),
                tool_call("submit", approved=True, comments=[]),
            ],
        },
        model="scripted-demo",
    )
