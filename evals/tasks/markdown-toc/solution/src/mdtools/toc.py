import re

HEADING = re.compile(r"(#{1,6}) +(.*?)(?: +#+)? *$")
FENCE = re.compile(r"^(```|~~~)")


def slugify(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def toc(markdown: str, max_level: int = 6) -> list[str]:
    """Table-of-contents lines like '- [Title](#title)', indented 2 spaces per level below 1."""
    lines: list[str] = []
    seen: dict[str, int] = {}
    fence: str | None = None
    for line in markdown.splitlines():
        fence_match = FENCE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence is not None:
            continue
        match = HEADING.fullmatch(line)
        if not match:
            continue
        level = len(match.group(1))
        title = match.group(2).strip()
        slug = slugify(title)
        count = seen.get(slug, 0)
        seen[slug] = count + 1  # counted even when left out, so anchors match the page
        if level > max_level:
            continue
        anchor = slug if count == 0 else f"{slug}-{count}"
        lines.append("  " * (level - 1) + f"- [{title}](#{anchor})")
    return lines
