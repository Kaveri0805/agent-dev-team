from mdtools.toc import toc

DOC = """# Project

## Setup

```bash
# install dependencies
pip install x
```

~~~
## not a heading
~~~

## Usage ##

### Setup

## Setup

####### Seven
#NoSpace
"""


def test_full_document() -> None:
    assert toc(DOC) == [
        "- [Project](#project)",
        "  - [Setup](#setup)",
        "  - [Usage](#usage)",
        "    - [Setup](#setup-1)",
        "  - [Setup](#setup-2)",
    ]


def test_max_level() -> None:
    assert toc(DOC, max_level=2) == [
        "- [Project](#project)",
        "  - [Setup](#setup)",
        "  - [Usage](#usage)",
        "  - [Setup](#setup-2)",  # the hidden ### Setup still owns setup-1 on the page
    ]


def test_six_hashes_is_a_heading() -> None:
    assert toc("###### Deep") == ["          - [Deep](#deep)"]
