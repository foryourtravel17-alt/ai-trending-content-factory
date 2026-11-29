"""Original Bullseye Theory editorial card for official-source briefs."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

NAVY = (7, 17, 31)
PANEL = (14, 29, 48)
LIME = (184, 255, 92)
GOLD = (217, 183, 110)
WHITE = (238, 244, 250)
MUTED = (157, 174, 193)
LINE = (42, 62, 82)


def _font(size: int, bold: bool = False):
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    )
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def render_official_brief(item: dict, output_path: str | Path) -> Path:
    """Render a 1080x1350 original card; no exchange chart or price data is used."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (1080, 1350), NAVY)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((34, 34, 1046, 1316), radius=32, outline=LINE, width=3)
    d.text((76, 72), "BULLSEYE THEORY", font=_font(34, True), fill=GOLD)
    d.text((76, 126), "INDIA MARKETS  /  OFFICIAL SOURCE BRIEF",
           font=_font(19, True), fill=MUTED)
    d.line((76, 178, 1004, 178), fill=LINE, width=2)

    source = str(item.get("source", "OFFICIAL SOURCE")).upper()[:48]
    d.rounded_rectangle((76, 220, 1004, 284), radius=14, fill=PANEL, outline=LIME, width=2)
    d.text((102, 238), source, font=_font(22, True), fill=LIME)

    title_font = _font(42, True)
    title_lines = _wrap(d, item.get("title", "Official market update"), title_font, 880)[:5]
    y = 340
    for line in title_lines:
        d.text((78, y), line, font=title_font, fill=WHITE)
        y += 58

    d.line((76, 690, 1004, 690), fill=LINE, width=2)
    d.text((78, 728), "BULLSEYE CONTEXT", font=_font(23, True), fill=GOLD)
    context_font = _font(29)
    context_lines = _wrap(d, item.get("context", ""), context_font, 880)[:5]
    y = 780
    for line in context_lines:
        d.text((78, y), line, font=context_font, fill=WHITE)
        y += 44

    d.rounded_rectangle((76, 1080, 1004, 1216), radius=18, fill=PANEL)
    d.text((104, 1104), "SOURCE + TIMESTAMP", font=_font(18, True), fill=LIME)
    d.text((104, 1144), str(item.get("published_label", "Timestamp unavailable"))[:64],
           font=_font(22), fill=WHITE)
    d.text((76, 1250), "FACTS FIRST  •  STRUCTURE ALWAYS  •  RISK CONTROL",
           font=_font(18, True), fill=MUTED)
    im.save(path, format="PNG", optimize=True)
    return path
