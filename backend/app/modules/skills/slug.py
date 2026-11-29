import re


def slugify(name: str) -> str:
    """`C`, `C++`, `C#` and `.NET` stay distinct; `Node.js` and `node js` collide on purpose."""
    slug = re.sub(r"^\.(?=\w)", "dot-", name.lower())
    slug = slug.replace("+", "-plus-").replace("#", "-sharp-")
    return re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
