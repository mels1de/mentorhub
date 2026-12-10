"""Email rendering: Jinja2 templates with an HTML and a plain-text version of every email.

`<name>.html` extends `base.html` and is autoescaped (user content such as a mentor's name or
a booking note can't inject markup); `<name>.txt` is plain text and not escaped.
"""

from functools import cache
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app.core.config import Settings
from app.integrations.ports import EmailMessage

TEMPLATES = Path(__file__).parent / "templates"


@cache
def _environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(enabled_extensions=("html",), default_for_string=False),
        # A missing variable is a bug, not an empty string in someone's inbox.
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render(
    template: str, /, *, to: str, subject: str, settings: Settings, **context: Any
) -> EmailMessage:
    env = _environment()
    values = {"app_url": settings.frontend_url.rstrip("/"), "subject": subject, **context}
    return EmailMessage(
        to=to,
        subject=subject,
        text=env.get_template(f"{template}.txt").render(values).strip() + "\n",
        html=env.get_template(f"{template}.html").render(values),
    )
