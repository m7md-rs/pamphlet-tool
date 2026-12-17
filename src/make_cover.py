from io import BytesIO
from pathlib import Path

from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


MM = 72 / 25.4 # points per millimetre

A5 = { # in points
    "width":  148.5 * MM,
    "height": 210.0 * MM,
}

# Spine text layout
TITLE_FONT = "Helvetica-Bold"
AUTHOR_FONT = "Helvetica"
SPINE_READS_DOWN = True    # False: bottom-to-top (common in continental Europe)
MAX_FONT_SIZE = 26         # pt, for the title
MIN_FONT_SIZE = 5          # pt, below this the spine is too thin for text
AUTHOR_RATIO = 0.7         # author size relative to the title size
SIDE_CLEARANCE = 2.5 * MM  # clear space between text and each spine edge
END_CLEARANCE = 10 * MM    # clear space at the head and tail of the spine
TITLE_AUTHOR_GAP = 8 * MM  # minimum gap between title and author

MARK_WIDTH = 0.5           # pt
MARK_GRAY = 0.4
CORNER_MARK_LENGTH = 5 * MM

BUILTIN_FONTS = {name.lower(): name for name in pdfmetrics.standardFonts if name not in ("Symbol", "ZapfDingbats")}


def make_cover(spine_mm: float, buffer_mm: float, draw_marks: bool, cover_path: Path | None, 
               author: str, title: str, font: str | None, title_font: str | None) -> PdfWriter:
    author_font = font or AUTHOR_FONT
    title_font = title_font or font or TITLE_FONT

    spine = spine_mm * MM
    buffer = buffer_mm * MM
    width = 2*buffer + 2*A5["width"] + spine
    height = A5["height"]

    # Left edge of each region
    back_x = buffer
    spine_x = back_x + A5["width"]
    front_x = spine_x + spine

    page = PageObject.create_blank_page(width=width, height=height)

    if cover_path is not None:
        place_front_cover(page, PdfReader(cover_path).pages[0], front_x)

    overlay = draw_overlay(width, height, spine_x, spine, buffer, author, title, draw_marks, title_font, author_font)
    if overlay is not None:
        page.merge_page(overlay)

    page.rotate(-90)
    page.transfer_rotation_to_content()

    writer = PdfWriter()
    writer.add_page(page)

    print(f"[*] Generated cover: {width/MM:.1f}mm x {height/MM:.1f}mm (spine {spine_mm:g}mm, buffer {buffer_mm:g}mm)")
    return writer


def place_front_cover(page: PageObject, cover: PageObject, front_x: float):
    cover.transfer_rotation_to_content()
    box = cover.mediabox
    width, height = float(box.width), float(box.height)

    scale = min(A5["width"] / width, A5["height"] / height)
    tx = front_x + (A5["width"] - width*scale) / 2 - float(box.left)*scale
    ty = (A5["height"] - height*scale) / 2 - float(box.bottom)*scale

    page.merge_transformed_page(cover, Transformation().scale(scale).translate(tx, ty))


def draw_overlay(width, height, spine_x, spine, buffer, author, title, draw_marks, title_font, author_font):
    has_text = bool(title) or bool(author)
    if not draw_marks and not has_text:
        return None

    out = BytesIO()
    c = canvas.Canvas(out, pagesize=(width, height))

    if draw_marks:
        c.setLineWidth(MARK_WIDTH)
        c.setStrokeGray(MARK_GRAY)
        # Boundaries between buffer | back | spine | front | buffer
        # (a set, so a zero-width spine gives a single fold mark)
        for x in {spine_x, spine_x + spine}:
            if 0 < x < width:
                c.line(x, 0, x, height)

        draw_corner_marks(c, width, height)

    if has_text:
        if spine == 0:
            print("[!] Warning: spine is 0mm, skipping spine text")
        else:
            draw_spine_text(c, title, author, title_font, author_font, spine_x + spine/2, spine, height)

    c.save()
    out.seek(0)
    return PdfReader(out).pages[0]


def draw_spine_text(c: canvas.Canvas, title: str, author: str, title_font: str, author_font: str, center_x: float, spine: float, length: float):
    lines = []  # (text, font, size multiplier)
    if title:
        lines.append((title, title_font, 1.0))
    if author:
        lines.append((author, author_font, AUTHOR_RATIO if title else 1.0))

    # Text is centered on its cap height, so descenders reach furthest from the
    # middle of the spine: cap/2 + descender (in units of font size). That extent
    # has to stay inside half the spine minus the side clearance.
    extent = max((cap/2 + desc) * m for (cap, desc), m in ((font_metrics(f), m) for _, f, m in lines))
    base_size = min(MAX_FONT_SIZE, (spine/2 - SIDE_CLEARANCE) / extent)

    available = length - 2*END_CLEARANCE
    gap = TITLE_AUTHOR_GAP if len(lines) == 2 else 0
    natural = sum(stringWidth(t, f, base_size*m) for t, f, m in lines)
    if natural + gap > available:
        base_size *= (available - gap) / natural

    if base_size < MIN_FONT_SIZE:
        print(f"[!] Warning: spine too thin or text too long to fit, skipping spine text")
        return

    widths = [stringWidth(t, f, base_size*m) for t, f, m in lines]

    # Distance from the edge where reading starts to the first letter
    if len(lines) == 2:
        starts = [END_CLEARANCE, length - END_CLEARANCE - widths[1]]   # title first, author last
    else:
        starts = [(length - widths[0]) / 2]

    for (text, font, m), start in zip(lines, starts):
        draw_spine_line(c, text, font, base_size*m, center_x, start, length)    # Text is centered on its cap height, so descenders reach furthest from the


def draw_spine_line(c: canvas.Canvas, text: str, font: str, size: float, center_x: float, start: float, length: float):
    cap, _ = font_metrics(font)
    c.saveState()
    c.setFont(font, size)
    if SPINE_READS_DOWN:
        # Letter tops point towards the front cover
        c.translate(center_x - cap*size/2, length - start)
        c.rotate(-90)
    else:
        # Letter tops point towards the back cover
        c.translate(center_x + cap*size/2, start)
        c.rotate(90)
    c.drawString(0, 0, text)
    c.restoreState()


def draw_corner_marks(c: canvas.Canvas, width: float, height: float):
    l = CORNER_MARK_LENGTH
    corners = (
        (l, height - l, -1, 1),         # top-left
        (width - l, height - l, 1, 1),  # top-right
        (l, l, -1, -1),                 # bottom-left
        (width - l, l, 1, -1),          # bottom-right
    )

    c.saveState()
    c.setLineWidth(MARK_WIDTH)
    c.setStrokeGray(0)
    for x, y, dx, dy in corners:
        c.line(x, y, x + dx * l, y)       # horizontal arm
        c.line(x, y, x, y + dy * l)       # vertical arm
    c.restoreState()


def font_metrics(font_name: str) -> tuple[float, float]:
    """Cap height and descender depth, as fractions of the font size."""
    face = pdfmetrics.getFont(font_name).face # type: ignore[attr-defined]
    cap = getattr(face, "capHeight", None) or face.ascent
    return cap / 1000, abs(face.descent) / 1000
