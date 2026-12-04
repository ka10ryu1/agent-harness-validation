"""Rendering primitives for the Test 4 synthetic invoices.

* Builder: a ReportLab canvas that records, for every value it draws, WHERE (page) and AS WHAT TEXT it was printed.
  Ground truth is built only from these registrations, so a value that is never drawn can never be "correct".
* Raster effects: scanner-like degradation (noise, blur, tint, JPEG), rotation, skew, low resolution.
* Handwriting: Seto font (a Japanese handwriting font) glyph by glyph with jitter, elastic warping and ink variation,
  plus hand-drawn strokes (circles, strike-throughs, check marks, underlines). This only approximates handwriting.
"""
from __future__ import annotations

import io
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

TOOLS = Path(__file__).resolve().parents[3] / ".tools" / "ocr" / "root" / "usr" / "share" / "fonts"
FONT_FILES = {
    "G": TOOLS / "opentype/ipaexfont-gothic/ipaexg.ttf",
    "M": TOOLS / "opentype/ipaexfont-mincho/ipaexm.ttf",
}
HAND_FONTS = [TOOLS / "truetype/seto/setofont.ttf", TOOLS / "truetype/klee/KleeOne-Regular.ttf"]
_registered = False


def register_fonts() -> None:
    global _registered
    if _registered:
        return
    for name, path in FONT_FILES.items():
        if not path.exists():
            raise SystemExit(f"font missing: {path} (run scripts/setup_ocr.sh)")
        pdfmetrics.registerFont(TTFont(name, str(path)))
    _registered = True


# ---------------------------------------------------------------- formatting helpers
def yen(n: int) -> str:
    return f"{n:,}"


def num(x, dec: int | None = None) -> str:
    """Thousands separators; without an explicit precision a fractional value keeps its decimal (never rounded away:
    the printed number must equal the ground-truth value)."""
    if dec is None:
        dec = 0 if float(x).is_integer() else 1
    return f"{x:,.{dec}f}"


def wareki_year(y: int) -> int:
    return y - 2018  # Reiwa


def fmt_date(d, style: str) -> str:
    """d: datetime.date. Styles seen on Japanese utility bills."""
    if style == "kanji":
        return f"{d.year}年{d.month}月{d.day}日"
    if style == "slash":
        return f"{d.year}/{d.month:02d}/{d.day:02d}"
    if style == "reiwa":
        return f"令和{wareki_year(d.year)}年{d.month}月{d.day}日"
    if style == "R.":
        return f"R{wareki_year(d.year)}.{d.month}.{d.day}"
    if style == "dot":
        return f"{d.year}.{d.month:02d}.{d.day:02d}"
    raise ValueError(style)


def fmt_month(y: int, m: int, style: str) -> str:
    if style in ("kanji", "slash", "dot"):
        return {"kanji": f"{y}年{m}月", "slash": f"{y}/{m:02d}", "dot": f"{y}.{m:02d}"}[style]
    if style in ("reiwa", "R."):
        return f"令和{wareki_year(y)}年{m}月"
    raise ValueError(style)


# ---------------------------------------------------------------- PDF builder with evidence registration
@dataclass
class Ev:
    target: tuple          # ("doc",) | ("rec", i) | ("item", i, j) | ("total", k)
    field: str
    text: str              # the exact printed token that carries the value
    page: int = 0
    box: tuple | None = None   # (x_left_mm, baseline_mm, width_mm, font_pt) of the drawn string, when known


class Builder:
    """Coordinates are in mm from the TOP-LEFT corner (converted to PDF points internally)."""

    def __init__(self, path: Path, size=A4, landscape_page: bool = False):
        register_fonts()
        self.size = landscape(size) if landscape_page else size
        self.W, self.H = self.size
        self.c = canvas.Canvas(str(path), pagesize=self.size, invariant=1, pageCompression=1)
        # no title/author/subject/keywords: nothing that hints at the answers (metadata is also stripped afterwards)
        self.c.setCreator("")
        self.c.setProducer("")
        self.page = 1
        self.evs: list[Ev] = []
        self.overlays: dict[int, list] = {}

    # --- registration
    def reg(self, ev, box=None):
        if ev is None:
            return
        for e in ev if isinstance(ev, list) else [ev]:
            target, fld, text = e
            self.evs.append(Ev(tuple(target), fld, text, self.page, box))

    def find(self, target, fld, page=None):
        """Positions of a registered value (for placing handwriting over / next to it)."""
        return [e for e in self.evs if e.target == tuple(target) and e.field == fld and e.box
                and (page is None or e.page == page)]

    # --- primitives
    def font(self, f="G", size=9, color=(0, 0, 0)):
        self.c.setFont(f, size)
        self.c.setFillColorRGB(*color)

    def text(self, x, y, s, size=9, f="G", color=(0, 0, 0), align="l", ev=None):
        self.font(f, size, color)
        X, Y = x * mm, self.H - y * mm
        w = self.width(s, size, f)
        if align == "l":
            self.c.drawString(X, Y, s)
            xl = x
        elif align == "r":
            self.c.drawRightString(X, Y, s)
            xl = x - w
        else:
            self.c.drawCentredString(X, Y, s)
            xl = x - w / 2
        self.reg(ev, (xl, y, w, size))

    def width(self, s, size=9, f="G") -> float:
        return pdfmetrics.stringWidth(s, f, size) / mm

    def rect(self, x, y, w, h, stroke=(0, 0, 0), fill=None, lw=0.6, radius=0):
        c = self.c
        c.setLineWidth(lw)
        c.setStrokeColorRGB(*stroke) if stroke else None
        if fill:
            c.setFillColorRGB(*fill)
        args = (x * mm, self.H - (y + h) * mm, w * mm, h * mm)
        if radius:
            c.roundRect(*args, radius * mm, stroke=1 if stroke else 0, fill=1 if fill else 0)
        else:
            c.rect(*args, stroke=1 if stroke else 0, fill=1 if fill else 0)

    def line(self, x1, y1, x2, y2, lw=0.5, color=(0, 0, 0), dash=None):
        c = self.c
        c.setLineWidth(lw)
        c.setStrokeColorRGB(*color)
        c.setDash(*(dash or ()))
        c.line(x1 * mm, self.H - y1 * mm, x2 * mm, self.H - y2 * mm)
        c.setDash()

    def table(self, x, y, widths, rows, rh=6.5, size=8.5, f="G", head=None, head_fill=(0.88, 0.88, 0.88),
              aligns=None, grid=(0.3, 0.3, 0.3), lw=0.4, bold_rows=(), zebra=None):
        """rows: list of rows; a cell is str or (str, ev). Returns the y below the table."""
        allrows = ([head] if head else []) + rows
        tw = sum(widths)
        for r, row in enumerate(allrows):
            yy = y + r * rh
            if head and r == 0 and head_fill:
                self.rect(x, yy, tw, rh, stroke=None, fill=head_fill)
            elif zebra and r % 2 == 0:
                self.rect(x, yy, tw, rh, stroke=None, fill=zebra)
            xx = x
            for ci, cell in enumerate(row):
                s, ev = (cell if isinstance(cell, tuple) else (cell, None))
                al = (aligns[ci] if aligns else "l") if not (head and r == 0) else "c"
                sz = size
                if s and self.width(s, sz, f) > widths[ci] - 2:  # shrink to fit
                    sz = max(5.5, sz * (widths[ci] - 2) / self.width(s, sz, f))
                if al == "r":
                    self.text(xx + widths[ci] - 1.5, yy + rh * 0.68, s, sz, f, ev=ev, align="r")
                elif al == "c":
                    self.text(xx + widths[ci] / 2, yy + rh * 0.68, s, sz, f, ev=ev, align="c")
                else:
                    self.text(xx + 1.5, yy + rh * 0.68, s, sz, f, ev=ev)
                xx += widths[ci]
        if grid:
            n = len(allrows)
            for r in range(n + 1):
                self.line(x, y + r * rh, x + tw, y + r * rh, lw, grid)
            xx = x
            for w in [0] + list(widths):
                xx += w
                self.line(xx, y, xx, y + n * rh, lw, grid)
        return y + len(allrows) * rh

    def image(self, png_rgba: Image.Image, x, y, w, h):
        """Place an RGBA image (e.g. a handwriting overlay) at mm coords (top-left anchor)."""
        from reportlab.lib.utils import ImageReader
        buf = io.BytesIO()
        png_rgba.save(buf, "PNG")
        buf.seek(0)
        self.c.drawImage(ImageReader(buf), x * mm, self.H - (y + h) * mm, w * mm, h * mm, mask="auto")

    def footer_note(self, text="※ 本帳票は検証用に生成した架空のサンプルです（実在の事業者・顧客とは関係ありません）"):
        self.text(self.W / mm / 2, self.H / mm - 6, text, 6, "G", (0.45, 0.45, 0.45), align="c")

    def new_page(self):
        self.footer_note()
        self.c.showPage()
        self.page += 1

    def save(self):
        self.footer_note()
        self.c.showPage()
        self.c.save()


# ---------------------------------------------------------------- raster effects
def pdf_to_images(pdf: Path, dpi: int) -> list[Image.Image]:
    import fitz
    out = []
    with fitz.open(pdf) as doc:
        for p in doc:
            pix = p.get_pixmap(dpi=dpi, alpha=False)
            out.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    return out


def scan_effect(img: Image.Image, rng: random.Random, strength: float = 1.0, gray: bool = True) -> Image.Image:
    """Scanner-like degradation: paper tint, uneven illumination, noise, specks, slight blur."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    nr = np.random.default_rng(rng.randrange(2**32))
    tint = np.array([rng.uniform(238, 250), rng.uniform(236, 248), rng.uniform(228, 242)], np.float32)
    a = a / 255.0 * tint                                          # paper colour
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    illum = 1 - 0.06 * strength * ((xx / w - rng.uniform(0.3, 0.7)) ** 2 + (yy / h - rng.uniform(0.3, 0.7)) ** 2)
    a = a * illum[..., None]
    a += nr.normal(0, 6 * strength, a.shape)                     # sensor noise
    specks = nr.random((h, w)) < 0.0004 * strength                # dust
    a[specks] = nr.uniform(40, 120)
    a = np.clip(a, 0, 255).astype(np.uint8)
    out = Image.fromarray(a)
    out = out.filter(ImageFilter.GaussianBlur(radius=0.5 + 0.4 * strength))
    if gray:
        out = out.convert("L").convert("RGB")
    return out


def skew(img: Image.Image, deg: float, rng: random.Random, shadow: bool = True) -> Image.Image:
    a = np.asarray(img)
    h, w = a.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    # slight perspective-like shear
    M[0, 1] += rng.uniform(-0.01, 0.01)
    out = cv2.warpAffine(a, M, (w, h), borderMode=cv2.BORDER_CONSTANT, borderValue=(235, 235, 232))
    if shadow:
        band = int(w * 0.025)
        grad = np.linspace(0.35, 1.0, band)[None, :, None]
        out[:, :band] = (out[:, :band] * grad).astype(np.uint8)
    return Image.fromarray(out)


def jpeg(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def images_to_pdf(pages: list[bytes], sizes_pt: list[tuple[float, float]], out: Path) -> None:
    """A PDF whose pages are ONLY images: no text layer, no metadata."""
    import fitz
    doc = fitz.open()
    for data, (w, h) in zip(pages, sizes_pt):
        pg = doc.new_page(width=w, height=h)
        pg.insert_image(pg.rect, stream=data)
    doc.set_metadata({})
    doc.del_xml_metadata()
    doc.save(out, garbage=4, deflate=True, no_new_id=True)
    doc.close()


def strip_metadata(pdf: Path) -> None:
    import fitz
    tmp = pdf.with_suffix(".tmp.pdf")
    with fitz.open(pdf) as doc:
        doc.set_metadata({})
        doc.del_xml_metadata()
        doc.save(tmp, garbage=4, deflate=True, no_new_id=True)
    tmp.replace(pdf)


# ---------------------------------------------------------------- handwriting (approximation)
INK_BLUE = (28, 45, 120)
INK_BLACK = (30, 30, 38)
INK_RED = (190, 30, 35)


@dataclass
class Hand:
    """Accumulates handwritten marks on a transparent layer of the page size (pixels at the given dpi)."""
    size_px: tuple[int, int]
    dpi: int
    rng: random.Random
    layer: Image.Image = field(init=False)

    def __post_init__(self):
        self.layer = Image.new("RGBA", self.size_px, (0, 0, 0, 0))

    def px(self, mm_v: float) -> int:
        return int(round(mm_v / 25.4 * self.dpi))

    def write(self, x_mm, y_mm, s, size_mm=6.0, ink=INK_BLUE, slant=-4.0, font_idx=0):
        """Glyph-by-glyph handwriting: size, rotation and baseline jitter per character, slanted overall."""
        rng = self.rng
        fs = self.px(size_mm)
        font = ImageFont.truetype(str(HAND_FONTS[font_idx]), fs)
        pad = fs
        tile = Image.new("L", (int(fs * (len(s) + 2) * 1.1), fs * 3), 0)
        d = ImageDraw.Draw(tile)
        cx = pad
        for ch in s:
            k = rng.uniform(0.88, 1.12)
            f = ImageFont.truetype(str(HAND_FONTS[font_idx]), max(8, int(fs * k)))
            g = Image.new("L", (int(fs * 2), int(fs * 2)), 0)
            ImageDraw.Draw(g).text((fs * 0.3, fs * 0.2), ch, font=f, fill=255,
                                   stroke_width=max(1, fs // 28) if rng.random() < 0.7 else 0, stroke_fill=255)
            g = g.rotate(rng.uniform(-7, 7), resample=Image.BICUBIC, center=(fs, fs))
            tile.paste(g, (int(cx - fs * 0.3), int(fs * 0.5 + rng.uniform(-0.08, 0.08) * fs)), g)
            adv = f.getlength(ch)
            cx += adv * rng.uniform(0.86, 1.02) + fs * 0.02
        tile = tile.crop((0, 0, int(cx + pad), tile.height))
        tile = _elastic(tile, rng, alpha=fs * 0.06, sigma=fs * 0.35)
        tile = tile.transform(tile.size, Image.AFFINE, (1, math.tan(math.radians(slant)), 0, 0, 1, 0),
                              resample=Image.BICUBIC)
        tile = tile.rotate(rng.uniform(-2.5, 2.5), resample=Image.BICUBIC, expand=True)
        self._ink(tile, ink, self.px(x_mm) - pad, self.px(y_mm) - int(fs * 1.4))

    def _ink(self, mask: Image.Image, ink, x, y):
        a = np.asarray(mask).astype(np.float32) / 255.0
        nr = np.random.default_rng(self.rng.randrange(2**32))
        a = a * nr.uniform(0.72, 1.0, a.shape)                    # uneven ink
        a = cv2.GaussianBlur(a, (0, 0), 0.6)
        rgba = np.zeros((*a.shape, 4), np.uint8)
        rgba[..., :3] = ink
        rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
        self.layer.alpha_composite(Image.fromarray(rgba), (max(0, x), max(0, y)))

    def _stroke(self, pts, width_mm=0.55, ink=INK_BLUE):
        w, h = self.layer.size
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        base = max(2, self.px(width_mm))
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d.line([(x1, y1), (x2, y2)], fill=255, width=max(1, int(base * self.rng.uniform(0.8, 1.15))))
        bb = m.getbbox()
        if not bb:
            return
        crop = m.crop(bb)
        self._ink(crop, ink, bb[0], bb[1])

    def circle(self, cx_mm, cy_mm, rx_mm, ry_mm, ink=INK_RED):
        rng = self.rng
        t0 = rng.uniform(0, 2 * math.pi)
        turns = rng.uniform(1.05, 1.18)                          # hand-drawn loops overshoot
        pts = []
        for k in range(120):
            t = t0 + 2 * math.pi * turns * k / 119
            r = 1 + 0.05 * math.sin(3 * t + rng.uniform(0, 0.2)) + rng.uniform(-0.012, 0.012)
            pts.append((self.px(cx_mm + rx_mm * r * math.cos(t)), self.px(cy_mm + ry_mm * r * math.sin(t) * (1 + 0.04 * k / 119))))
        self._stroke(pts, 0.5, ink)

    def strike(self, x1_mm, y_mm, x2_mm, ink=INK_BLUE, double=False):
        for off in ([0, 1.0] if double else [0]):
            pts = []
            for k in range(30):
                x = x1_mm + (x2_mm - x1_mm) * k / 29
                pts.append((self.px(x), self.px(y_mm + off + 0.6 * math.sin(k / 5) * self.rng.uniform(0.3, 1) - 0.3 * k / 29)))
            self._stroke(pts, 0.45, ink)

    def underline(self, x1_mm, y_mm, x2_mm, ink=INK_RED):
        self.strike(x1_mm, y_mm, x2_mm, ink)

    def check(self, x_mm, y_mm, s_mm=5.0, ink=INK_RED):
        p = [(x_mm, y_mm), (x_mm + s_mm * 0.35, y_mm + s_mm * 0.45), (x_mm + s_mm, y_mm - s_mm * 0.6)]
        pts = []
        for (a, b), (c, d) in zip(p, p[1:]):
            for k in range(12):
                pts.append((self.px(a + (c - a) * k / 11 + self.rng.uniform(-0.1, 0.1)), self.px(b + (d - b) * k / 11)))
        self._stroke(pts, 0.6, ink)

    def arrow(self, x1, y1, x2, y2, ink=INK_BLUE):
        pts = [(self.px(x1 + (x2 - x1) * k / 20), self.px(y1 + (y2 - y1) * k / 20 + 0.4 * math.sin(k / 3))) for k in range(21)]
        self._stroke(pts, 0.45, ink)
        ang = math.atan2(y2 - y1, x2 - x1)
        for s in (2.6, -2.6):
            hx, hy = x2 - 2.5 * math.cos(ang + s / 6), y2 - 2.5 * math.sin(ang + s / 6)
            self._stroke([(self.px(x2), self.px(y2)), (self.px(hx), self.px(hy))], 0.45, ink)

    def stamp(self, cx_mm, cy_mm, text="済", r_mm=7.0, ink=INK_RED):
        """A rubber stamp (printed by a stamp, not handwriting): double circle + glyph, patchy ink."""
        R = self.px(r_mm)
        m = Image.new("L", (R * 2 + 8, R * 2 + 8), 0)
        d = ImageDraw.Draw(m)
        d.ellipse((4, 4, 4 + 2 * R, 4 + 2 * R), outline=255, width=max(2, R // 9))
        d.ellipse((4 + R // 7, 4 + R // 7, 4 + 2 * R - R // 7, 4 + 2 * R - R // 7), outline=255, width=max(1, R // 18))
        f = ImageFont.truetype(str(FONT_FILES["M"]), int(R * 1.05))
        d.text((4 + R, 4 + R), text, font=f, fill=255, anchor="mm")
        m = m.rotate(self.rng.uniform(-15, 15), resample=Image.BICUBIC)
        a = np.asarray(m).astype(np.float32)
        nr = np.random.default_rng(self.rng.randrange(2**32))
        a *= (nr.random(a.shape) > 0.18)                          # patchy ink
        self._ink(Image.fromarray(a.astype(np.uint8)), ink, self.px(cx_mm) - R - 4, self.px(cy_mm) - R - 4)


def _elastic(img: Image.Image, rng: random.Random, alpha: float, sigma: float) -> Image.Image:
    a = np.asarray(img).astype(np.float32)
    nr = np.random.default_rng(rng.randrange(2**32))
    dx = cv2.GaussianBlur(nr.uniform(-1, 1, a.shape).astype(np.float32), (0, 0), sigma) * alpha * 8
    dy = cv2.GaussianBlur(nr.uniform(-1, 1, a.shape).astype(np.float32), (0, 0), sigma) * alpha * 8
    h, w = a.shape
    x, y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    out = cv2.remap(a, x + dx, y + dy, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def composite(page: Image.Image, hand: Hand) -> Image.Image:
    base = page.convert("RGBA")
    base.alpha_composite(hand.layer)
    return base.convert("RGB")
