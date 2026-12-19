import re


def slugify(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def toc(markdown: str) -> list[str]:
    """Table-of-contents lines like '- [Title](#title)', indented 2 spaces per level below 1."""
    lines = []
    for line in markdown.splitlines():
        match = re.match(r"(#+) (.*)", line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            lines.append("  " * (level - 1) + f"- [{title}](#{slugify(title)})")
    return lines
