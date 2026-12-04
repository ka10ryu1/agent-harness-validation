"""Test 4b raster effects: closer-to-real degradation than Test 4's scanner effect.

* fax():      fax transmission (204 x 98 dpi, 1-bit, dropped / repeated scan lines, streaks, receiver header line)
* photo():    a smartphone photo of a sheet on a desk (perspective, uneven light, colour cast, blur, JPEG)
* carbon():   a faint carbon / duplicate copy (low contrast, bluish ink, thin paper)
* damage:     physical marks applied BEFORE scanning: punch holes, staple, fold line, coffee stain, a rubber stamp over a
              printed value (multiply blend: the value stays legible), and an opaque sticky note that HIDES what is under
              it (the generator drops the evidence of every value it covers, so a hidden value is never "correct").
"""
from __future__ import annotations

import math
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import render as RD

PT_MM = 25.4 / 72


def px(mm_v: float, dpi: int) -> int:
    return int(round(mm_v / 25.4 * dpi))


def ev_rect(box):
    """mm rectangle (x0, y0, x1, y1) of a drawn string from its registration box (x_left, baseline, width, font_pt)."""
    x, base, w, pt = box
    h = pt * PT_MM
    return (x, base - 0.85 * h, x + w, base + 0.2 * h)


def overlaps(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# ---------------------------------------------------------------- physical damage (page image at `dpi`)
def multiply(img: Image.Image, layer: Image.Image) -> Image.Image:
    """Ink over print: dark print stays dark under a translucent stamp (unlike alpha compositing)."""
    base = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    lay = np.asarray(layer).astype(np.float32) / 255
    a = lay[..., 3:4]
    tint = 1 - a * (1 - lay[..., :3])
    return Image.fromarray(np.clip(base * tint * 255, 0, 255).astype(np.uint8))


def stamp_over(img, dpi, rng, cx, cy, text, r_mm=8.0):
    h = RD.Hand(img.size, dpi, rng)
    h.stamp(cx, cy, text, r_mm, RD.INK_RED)
    return multiply(img, h.layer)


def sticky(img, dpi, rng, rect, text=None, color=(252, 236, 120)):
    """An opaque sticky note (paper) with a soft shadow and an optional handwritten memo on it."""
    x0, y0, x1, y1 = (px(v, dpi) for v in rect)
    out = img.convert("RGBA")
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((x0 + 6, y0 + 8, x1 + 6, y1 + 8), fill=(0, 0, 0, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    out.alpha_composite(sh)
    w, h = x1 - x0, y1 - y0
    note = np.zeros((h, w, 3), np.float32)
    grad = np.linspace(1.0, 0.93, h)[:, None, None]
    note[:] = np.array(color, np.float32)[None, None, :] * grad
    note += np.random.default_rng(rng.randrange(2**32)).normal(0, 2.5, note.shape)
    out.paste(Image.fromarray(np.clip(note, 0, 255).astype(np.uint8)).convert("RGBA"), (x0, y0))
    if text:
        hd = RD.Hand(out.size, dpi, rng)
        hd.write(rect[0] + 3, rect[1] + (rect[3] - rect[1]) * 0.62, text, 5.5, RD.INK_BLACK, font_idx=1)
        out.alpha_composite(hd.layer)
    return out.convert("RGB")


def punch_holes(img, dpi, ys_mm=(108.5, 188.5), x_mm=9.0, r_mm=3.0):
    d = ImageDraw.Draw(img)
    for y in ys_mm:
        cx, cy, r = px(x_mm, dpi), px(y, dpi), px(r_mm, dpi)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(52, 52, 55))
    return img


def staple(img, dpi, rng, x_mm=8.0, y_mm=8.0):
    d = ImageDraw.Draw(img)
    x, y, L = px(x_mm, dpi), px(y_mm, dpi), px(11, dpi)
    ang = math.radians(rng.uniform(30, 50))
    x2, y2 = x + int(L * math.cos(ang)), y + int(L * math.sin(ang))
    d.line((x + 3, y + 4, x2 + 3, y2 + 4), fill=(150, 150, 150), width=px(0.9, dpi))
    d.line((x, y, x2, y2), fill=(95, 95, 100), width=px(0.7, dpi))
    for k in (0, 1):
        d.ellipse((x - 2 + k * (x2 - x), y - 2 + k * (y2 - y), x + 2 + k * (x2 - x), y + 2 + k * (y2 - y)), fill=(60, 60, 60))
    return img


def fold(img, dpi, rng, y_mm):
    a = np.asarray(img).astype(np.float32)
    y = px(y_mm, dpi)
    band = px(2.2, dpi)
    for k in range(-band, band + 1):
        yy = y + k
        if 0 <= yy < a.shape[0]:
            a[yy] *= 1 - 0.13 * math.exp(-(k / (band / 2.5)) ** 2) * (1 if k < 0 else 0.4)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def stain(img, dpi, rng, cx_mm, cy_mm, r_mm=16):
    """A coffee-cup ring: a translucent brown ring (darker rim), multiplied over the print."""
    w, h = img.size
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    cx, cy, r = px(cx_mm, dpi), px(cy_mm, dpi), px(r_mm, dpi)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=170, width=px(1.6, dpi))
    d.ellipse((cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8), fill=28)
    m = m.filter(ImageFilter.GaussianBlur(px(0.6, dpi)))
    a = np.asarray(m).astype(np.float32) * np.random.default_rng(rng.randrange(2**32)).uniform(0.6, 1.0, (h, w))
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = (150, 100, 55)
    rgba[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
    return multiply(img, Image.fromarray(rgba))


# ---------------------------------------------------------------- transmission / capture
FAX_FONT = RD.FONT_FILES["G"]


def fax(img: Image.Image, rng: random.Random, header: str, dpi: int = 200) -> Image.Image:
    """Standard-resolution fax: 98 lines/inch vertically, 1 bit, noisy threshold, line dropouts and a header line."""
    g = np.asarray(img.convert("L")).astype(np.float32)
    h, w = g.shape
    hs = int(h * 98 / dpi)
    small = cv2.resize(g, (w, hs), interpolation=cv2.INTER_AREA)
    nr = np.random.default_rng(rng.randrange(2**32))
    small = small + nr.normal(0, 22, small.shape)
    bw = np.where(small > 150, 255, 0).astype(np.uint8)
    for _ in range(int(hs * 0.012)):                         # repeated / dropped scan lines
        r = rng.randrange(1, hs)
        bw[r] = bw[r - 1] if rng.random() < 0.6 else 255
    for _ in range(2):                                        # a dirty sensor element: a thin vertical streak
        c = rng.randrange(int(w * 0.2), int(w * 0.95))
        y0 = rng.randrange(0, hs // 2)
        bw[y0:y0 + rng.randrange(hs // 4, hs // 2), c:c + 2] = 0
    up = cv2.resize(bw, (w, h), interpolation=cv2.INTER_NEAREST)
    out = Image.fromarray(up).convert("L")
    d = ImageDraw.Draw(out)
    f = ImageFont.truetype(str(FAX_FONT), px(2.6, dpi))
    d.rectangle((0, 0, w, px(7.5, dpi)), fill=255)
    d.text((px(6, dpi), px(2.2, dpi)), header, font=f, fill=0)
    return out.convert("1")


def photo(img: Image.Image, rng: random.Random, dpi: int) -> Image.Image:
    """A phone photo of the sheet lying on a desk: perspective, vignetting, warm cast, slight blur and noise."""
    a = np.asarray(img.convert("RGB"))
    h, w = a.shape[:2]
    m = int(w * 0.07)
    W, H = w + 2 * m, h + 2 * m
    j = lambda s: rng.uniform(-s, s) * w  # noqa: E731
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[m + j(0.035), m + j(0.03)], [W - m + j(0.02), m + j(0.045)],
                      [W - m + j(0.035), H - m + j(0.02)], [m + j(0.02), H - m + j(0.035)]])
    M = cv2.getPerspectiveTransform(src, dst)
    desk = np.zeros((H, W, 3), np.uint8)
    desk[:] = (88, 70, 54)
    out = cv2.warpPerspective(a, M, (W, H), dst=desk, borderMode=cv2.BORDER_TRANSPARENT)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    lx, ly = rng.uniform(0.2, 0.8), rng.uniform(0.1, 0.4)
    light = 1.05 - 0.38 * ((xx / W - lx) ** 2 + (yy / H - ly) ** 2)
    # the phone's shadow on one side
    sx = rng.uniform(0.6, 0.9)
    light *= 1 - 0.22 / (1 + np.exp(-(xx / W - sx) * 25)) * np.exp(-((yy / H - 0.75) ** 2) * 6)
    o = out.astype(np.float32) * light[..., None] * np.array([1.0, 0.97, 0.9], np.float32)
    o += np.random.default_rng(rng.randrange(2**32)).normal(0, 4.5, o.shape)
    o = cv2.GaussianBlur(np.clip(o, 0, 255).astype(np.uint8), (0, 0), 0.9)
    return Image.fromarray(o)


def carbon(img: Image.Image, rng: random.Random) -> Image.Image:
    """A faint duplicate (carbon-copy style): ink becomes pale violet-blue on thin greyish paper."""
    g = np.asarray(img.convert("L")).astype(np.float32) / 255
    ink = 1 - g
    nr = np.random.default_rng(rng.randrange(2**32))
    ink *= nr.uniform(0.45, 0.75, ink.shape) * 0.85              # weak, uneven transfer
    ink = cv2.GaussianBlur(ink, (0, 0), 0.8)
    paper = np.array([236, 236, 230], np.float32)
    col = np.array([95, 90, 165], np.float32)
    o = paper[None, None, :] * (1 - ink[..., None]) + col[None, None, :] * ink[..., None]
    return Image.fromarray(np.clip(o, 0, 255).astype(np.uint8))
