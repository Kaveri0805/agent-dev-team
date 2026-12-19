from mdtools.toc import toc


def test_simple() -> None:
    assert toc("# Title\n\n## Getting Started") == [
        "- [Title](#title)",
        "  - [Getting Started](#getting-started)",
    ]
