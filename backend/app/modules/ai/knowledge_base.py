"""Help articles as Markdown files, split into one chunk per `##` question."""

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ARTICLES = Path(__file__).parent / "knowledge"


@dataclass(frozen=True)
class Chunk:
    article: str
    position: int
    title: str
    content: str


@cache
def load_chunks(directory: Path = ARTICLES) -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for path in sorted(directory.glob("*.md")):
        head, *sections = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        topic = head.strip().removeprefix("# ").strip()
        for position, section in enumerate(sections):
            question, _, answer = section.partition("\n")
            chunks.append(
                Chunk(
                    article=path.stem,
                    position=position,
                    title=question.strip(),
                    # The topic and the question carry words people search for.
                    content=f"{topic}. {question.strip()}\n{answer.strip()}",
                )
            )
    return tuple(chunks)
