from typing import Literal

# No SVG: it can carry scripts.
type ImageType = Literal["image/jpeg", "image/png", "image/webp"]

EXTENSIONS: dict[ImageType, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}

SIGNATURE_LENGTH = 12


def detect_image_type(head: bytes) -> ImageType | None:
    """Type by file signature; the Content-Type a client declares proves nothing."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None
