import pytest

from app.modules.mentors.images import detect_image_type


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01", "image/jpeg"),
        (b"\x89PNG\r\n\x1a\n\x00\x00\x00\r", "image/png"),
        (b"RIFF\x24\x00\x00\x00WEBP", "image/webp"),
        (b"RIFF\x24\x00\x00\x00WAVE", None),
        (b"<svg xmlns=", None),
        (b"<!doctype ht", None),
        (b"", None),
    ],
)
def test_detect_image_type(head: bytes, expected: str | None) -> None:
    assert detect_image_type(head) == expected
