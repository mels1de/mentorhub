import io
import random

from PIL import Image, ImageDraw, ImageFont

COLORS = ["#4f46e5", "#0891b2", "#059669", "#d97706", "#dc2626", "#7c3aed", "#db2777", "#2563eb"]
SIZE = 256


def initials_png(name: str, rng: random.Random) -> bytes:
    """A square PNG with the person's initials: offline, no licensing questions."""
    initials = "".join(part[0] for part in name.split()[:2]).upper()
    image = Image.new("RGB", (SIZE, SIZE), rng.choice(COLORS))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=110)
    draw.text((SIZE / 2, SIZE / 2), initials, fill="white", font=font, anchor="mm")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
