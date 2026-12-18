"""Turn titles into URL slugs."""


def slugify(text: str) -> str:
    return text.strip().lower().replace(" ", "-")
