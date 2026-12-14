from pathlib import Path

from app.modules.ai.knowledge_base import load_chunks
from evals.questions import KNOWLEDGE


def test_each_question_becomes_a_chunk_with_its_topic(tmp_path: Path) -> None:
    (tmp_path / "prices.md").write_text("# Prices\n\n## How much?\nIt depends.\n\n## How?\nCash.\n")

    first, second = load_chunks(tmp_path)

    assert (first.article, first.position, first.title) == ("prices", 0, "How much?")
    assert first.content == "Prices. How much?\nIt depends."
    assert (second.position, second.content) == (1, "Prices. How?\nCash.")


def test_the_articles_are_complete() -> None:
    chunks = load_chunks()

    assert len(chunks) > 30
    assert all(chunk.title and chunk.content.partition("\n")[2] for chunk in chunks)


def test_the_evaluation_expects_questions_that_exist() -> None:
    existing = {(chunk.article, chunk.title) for chunk in load_chunks()}

    assert {(article, title) for _, article, title in KNOWLEDGE} <= existing
