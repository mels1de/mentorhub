import pytest

from app.modules.skills.slug import slugify


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Python", "python"),
        ("System Design", "system-design"),
        ("C", "c"),
        ("C++", "c-plus-plus"),
        ("C#", "c-sharp"),
        (".NET", "dot-net"),
        ("Node.js", "node-js"),
        ("node JS", "node-js"),
        ("CI/CD", "ci-cd"),
    ],
)
def test_slugify(name: str, slug: str) -> None:
    assert slugify(name) == slug
