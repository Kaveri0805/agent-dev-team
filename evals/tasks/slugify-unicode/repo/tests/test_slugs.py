from slugs import slugify


def test_basic() -> None:
    assert slugify("Hello World") == "hello-world"
