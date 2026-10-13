"""Image generation for the motor corpus (Pillow only — no external services).

Three jobs:

* **Portraits** — an obviously synthetic ID-style portrait so the ID card renders with a photo.
* **Evidence photos** — vehicle-damage "photographs" for each claim, captioned with the claim id
  so OCR over an image can be reconciled with the claim record.
* **Scan variants** — degrade a born-digital PDF into a JPEG that looks like it came off a flat
  bed / phone camera, so the OCR and tampering pipelines have non-born-digital input.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

_CAR_COLOURS = {
    "white": (232, 233, 235), "silver": (198, 202, 208), "black": (38, 40, 44),
    "grey": (120, 124, 130), "red": (150, 42, 40), "blue": (44, 78, 132),
    "green": (48, 96, 62), "orange": (170, 96, 32),
}
_FONT_CANDIDATES = (
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/verdana.ttf",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _rng(seed: str):
    """Deterministic RNG from a string, independent of Python's salted hash."""
    n = int(hashlib.sha256(seed.encode()).hexdigest()[:16], 16)
    return n


def _rand(seed: str, salt: int = 0):
    """A tiny deterministic PRNG returning a callable in [0,1)."""
    state = _rng(seed) ^ (salt * 0x9E3779B97F4A7C15)

    def nxt() -> float:
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return ((state >> 11) & ((1 << 53) - 1)) / float(1 << 53)

    return nxt


# --------------------------------------------------------------------------- #
# Portraits
# --------------------------------------------------------------------------- #
def render_portrait(seed: str, out: Path, size: tuple[int, int] = (300, 380)) -> Path:
    """A clearly synthetic flat-illustration portrait (not a photo of anyone)."""
    w, h = size
    nxt = _rand(seed)
    bg = (int(205 + nxt() * 25), int(212 + nxt() * 22), int(220 + nxt() * 20))
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)

    # Subtle studio backdrop gradient.
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(bg[0] - 22 * t), int(bg[1] - 20 * t), int(bg[2] - 16 * t)))

    skin = (int(196 + nxt() * 40), int(164 + nxt() * 38), int(140 + nxt() * 34))
    shirt = (int(60 + nxt() * 90), int(70 + nxt() * 80), int(110 + nxt() * 90))
    hair = (int(28 + nxt() * 46), int(24 + nxt() * 36), int(22 + nxt() * 30))

    cx = w // 2
    # Shoulders / torso.
    d.ellipse([cx - int(w * 0.40), int(h * 0.62), cx + int(w * 0.40), h + int(h * 0.45)], fill=shirt)
    # Neck.
    d.rectangle([cx - int(w * 0.10), int(h * 0.52), cx + int(w * 0.10), int(h * 0.68)], fill=skin)
    # Head.
    hw, hh = int(w * 0.23), int(h * 0.28)
    d.ellipse([cx - hw, int(h * 0.16) - hh // 2, cx + hw, int(h * 0.16) + hh], fill=skin)
    # Hair cap.
    d.chord([cx - hw, int(h * 0.16) - hh // 2 - 8, cx + hw, int(h * 0.16) + hh // 2 + 10],
            180, 360, fill=hair)
    # Eyes + brow (abstract, not a likeness).
    ey = int(h * 0.20)
    for sx in (-1, 1):
        ex = cx + sx * int(hw * 0.40)
        d.ellipse([ex - 7, ey - 4, ex + 7, ey + 4], fill=hair)
        d.arc([ex - 11, ey - 18, ex + 11, ey - 6], 200, 340, fill=hair, width=2)
    # Nose + mouth.
    d.line([cx, ey + 8, cx - 3, ey + 24], fill=tuple(max(0, c - 30) for c in skin), width=2)
    d.arc([cx - 16, ey + 24, cx + 16, ey + 44], 10, 170, fill=tuple(max(0, c - 55) for c in skin), width=2)

    # "SYNTHETIC" watermark so it can never be mistaken for a real portrait.
    wm = Image.new("RGBA", size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wd.text((6, h - 18), "SYNTHETIC PORTRAIT", font=_font(11), fill=(200, 40, 40, 190))
    img = Image.alpha_composite(img.convert("RGBA"), wm).convert("RGB")

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    return out


# --------------------------------------------------------------------------- #
# Evidence / damage photos
# --------------------------------------------------------------------------- #
DAMAGE_ART = {
    "rear_end_collision": "Rear bumper and boot lid deformed from a rear-end impact",
    "single_vehicle": "Wheel, alloy and suspension damage from a skid",
    "hail": "Roof and bonnet hail dimpling",
    "theft": "Vehicle not recovered — recovery-yard photograph",
    "water_ingress": "Engine bay water ingress damage",
}


def render_damage_photo(claim, cust, out: Path, index: int = 1, total: int = 3) -> Path:
    """A synthetic 'photograph' of vehicle damage, captioned for OCR reconciliation."""
    nxt = _rand(f"{claim.claim_id}:{index}")
    w, h = 900, 640

    # Outdoor-ish background.
    sky_top = (int(170 + nxt() * 40), int(190 + nxt() * 35), int(212 + nxt() * 30))
    img = Image.new("RGB", (w, h), sky_top)
    d = ImageDraw.Draw(img)
    horizon = int(h * 0.46)
    for y in range(horizon):
        t = y / horizon
        d.line([(0, y), (w, y)], fill=(int(sky_top[0] + 20 * t), int(sky_top[1] + 18 * t), int(sky_top[2] + 12 * t)))
    ground = (int(96 + nxt() * 40), int(98 + nxt() * 36), int(100 + nxt() * 30))
    d.rectangle([0, horizon, w, h], fill=ground)
    for _ in range(220):  # asphalt speckle
        x, y = int(nxt() * w), horizon + int(nxt() * (h - horizon))
        g = max(0, min(255, int(sum(ground) / 3) + int((nxt() - 0.5) * 70)))
        d.point((x, y), fill=(g, g, g))

    # Vehicle body silhouette.
    body = _CAR_COLOURS.get(cust.vehicle_colour.lower(), (140, 145, 152))
    cx, cy = w // 2, horizon + int(h * 0.20)
    bw, bh = int(w * 0.62), int(h * 0.20)
    stolen = claim.incident == "theft"

    if stolen:
        # Recovery yard: no vehicle present, just the yard and a notice board.
        wall = (int(150 + nxt() * 40), int(150 + nxt() * 36), int(146 + nxt() * 30))
        d.rectangle([0, horizon + int((h - horizon) * 0.45), w, h], fill=wall)
        for x in range(0, w, 46):  # brickwork
            d.line([(x, horizon + int((h - horizon) * 0.45)), (x, h)],
                   fill=tuple(max(0, c - 18) for c in wall), width=1)
        bx0, by0, bx1, by1 = cx - int(bw * 0.26), cy - int(bh * 0.9), cx + int(bw * 0.26), cy - int(bh * 0.1)
        d.rectangle([bx0 - 6, cy + int(bh * 0.5), bx0 - 2, cy + int(bh * 1.5)], fill=(78, 74, 68))
        d.rectangle([bx1 + 2, cy + int(bh * 0.5), bx1 + 6, cy + int(bh * 1.5)], fill=(78, 74, 68))
        d.rectangle([bx0, by0, bx1, by1], fill=(246, 246, 242), outline=(60, 60, 64), width=3)
        d.text((bx0 + 14, by0 + 14), "NO VEHICLE", font=_font(26), fill=(150, 32, 28))
        d.text((bx0 + 14, by0 + 50), "RECOVERED", font=_font(26), fill=(150, 32, 28))
        d.text((bx0 + 14, by1 - 34), f"Reg. {cust.registration_number}", font=_font(15), fill=(70, 70, 74))
    else:
        d.rounded_rectangle([cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2],
                            radius=int(bh * 0.35), fill=body, outline=(30, 32, 36), width=3)
        cab_w, cab_h = int(bw * 0.52), int(bh * 0.85)
        d.rounded_rectangle([cx - cab_w // 2, cy - bh // 2 - cab_h + 8, cx + cab_w // 2, cy - bh // 2 + 10],
                            radius=int(cab_h * 0.35), fill=body, outline=(30, 32, 36), width=3)
        # Glass.
        glass = (int(120 + nxt() * 40), int(140 + nxt() * 40), int(160 + nxt() * 40))
        d.rounded_rectangle([cx - cab_w // 2 + 14, cy - bh // 2 - cab_h + 20,
                             cx + cab_w // 2 - 14, cy - bh // 2 + 2], radius=8, fill=glass)
        # Wheels.
        for sx in (-1, 1):
            wx = cx + sx * int(bw * 0.32)
            wy = cy + int(bh * 0.46)
            d.ellipse([wx - 34, wy - 34, wx + 34, wy + 34], fill=(28, 28, 30), outline=(90, 90, 94), width=3)
            d.ellipse([wx - 15, wy - 15, wx + 15, wy + 15], fill=(150, 152, 156))

    # Damage overlay, keyed to the incident type.
    damage = DAMAGE_ART.get(claim.incident, DAMAGE_ART["single_vehicle"])
    area = claim.scenario_code
    dark = tuple(max(0, c - 55) for c in body)
    crack = (30, 30, 32)
    if area in ("REAR_END_OD",):
        for _ in range(9):
            rx = cx + int(bw * 0.22) + int(nxt() * 60)
            ry = cy + int((nxt() - 0.5) * bh * 0.7)
            d.ellipse([rx, ry, rx + int(18 + nxt() * 26), ry + int(10 + nxt() * 18)], fill=dark)
        for _ in range(6):  # radiating cracks
            x0 = cx + int(bw * 0.40)
            y0 = cy + int((nxt() - 0.5) * 20)
            pts = [(x0, y0)]
            for k in range(4):
                pts.append((x0 + int((nxt() - 0.3) * 50), y0 + int((nxt() - 0.5) * 40)))
            d.line(pts, fill=crack, width=2)
    elif area in ("OWN_DAMAGE_SKID",):
        wx = cx - int(bw * 0.32)
        wy = cy + int(bh * 0.46)
        d.ellipse([wx - 34, wy - 34, wx + 34, wy + 34], fill=(60, 58, 56), outline=crack, width=3)
        for _ in range(7):
            d.line([(wx - 30, wy + int((nxt() - 0.5) * 60)), (wx + 30, wy + int((nxt() - 0.5) * 60))],
                   fill=(24, 24, 26), width=2)
    elif area in ("HAIL_DENT",):
        for _ in range(26):
            hx = cx + int((nxt() - 0.5) * bw * 0.92)
            hy = cy - bh // 2 - int(nxt() * cab_h * 0.8)
            rr = int(4 + nxt() * 9)
            d.ellipse([hx, hy, hx + rr, hy + rr], fill=dark, outline=(18, 18, 20))
    elif area in ("THEFT_VEHICLE",):
        pass  # recovery-yard scene already drawn above; no vehicle damage to overlay
    elif area in ("WATER_INGRESS",):
        d.rounded_rectangle([cx - int(bw * 0.20), cy - bh // 2, cx + int(bw * 0.22), cy + bh // 2],
                            radius=8, fill=(70, 70, 74), outline=crack, width=3)
        for _ in range(14):
            wx = cx - int(bw * 0.18) + int(nxt() * bw * 0.36)
            wy = cy - bh // 2 + int(nxt() * bh)
            d.ellipse([wx, wy, wx + 8, wy + 10], fill=(120, 170, 200))

    # Photo caption strip: claim id + registration, so OCR has a join target.
    strip = Image.new("RGB", (w, 64), (18, 18, 20))
    d2 = ImageDraw.Draw(strip)
    d2.text((14, 10), f"{claim.claim_id}  |  {cust.registration_number}", font=_font(18), fill=(240, 240, 240))
    d2.text((14, 36), f"Photo {index} of {total} — {damage[:64]}", font=_font(13), fill=(190, 190, 190))
    img.paste(strip, (0, h - 64))

    img = img.filter(ImageFilter.SMOOTH)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=88)
    return out


def render_odometer_photo(claim, cust, out: Path) -> Path:
    """Close-up of the odometer reading — a classic claim-verification shot."""
    nxt = _rand(f"{claim.claim_id}:odo")
    w, h = 720, 300
    img = Image.new("RGB", (w, h), (34, 34, 36))
    d = ImageDraw.Draw(img)
    for _ in range(140):  # dashboard grain
        x, y = int(nxt() * w), int(nxt() * h)
        v = int(40 + nxt() * 40)
        d.point((x, y), fill=(v, v, v))
    reading = 12000 + _rng(claim.claim_id) % 90000
    d.rounded_rectangle([40, 60, w - 40, h - 60], radius=18, fill=(16, 16, 18), outline=(90, 90, 96), width=4)
    d.text((70, 96), f"{reading:,} km", font=_font(64), fill=(238, 238, 230))
    d.text((70, 190), f"Claim {claim.claim_id} · {cust.vehicle_make} {cust.vehicle_model}",
           font=_font(16), fill=(160, 160, 160))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=90)
    return out


# --------------------------------------------------------------------------- #
# Scan degradation: born-digital PDF -> "photographed" JPEG
# --------------------------------------------------------------------------- #
def degrade_to_scan(pdf_path: Path, out: Path, seed: str, scale: float = 1.6,
                    max_w: int = 1240) -> Path:
    """Rasterise a PDF and apply a scanner/phone look: skew, grey wash, noise, JPEG artefacts."""
    import pypdfium2 as pdfium

    nxt = _rand(seed)
    pdf = pdfium.PdfDocument(str(pdf_path))
    page = pdf[0]
    img = page.render(scale=scale).to_pil().convert("RGB")
    pdf.close()

    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)), Image.LANCZOS)

    # Slight rotation (as if placed on a flat bed askew).
    angle = (nxt() - 0.5) * 1.6
    img = img.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(238, 238, 236))

    # Uneven illumination wash + paper tone.
    wash = Image.new("L", img.size, 0)
    wd = ImageDraw.Draw(wash)
    cx, cy = img.width * (0.3 + nxt() * 0.4), img.height * (0.3 + nxt() * 0.4)
    steps = 26
    for i in range(steps, 0, -1):
        r = int(max(img.width, img.height) * 0.85 * i / steps)
        v = int(215 - 46 * (i / steps) ** 2)
        wd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=v)
    wash = wash.filter(ImageFilter.GaussianBlur(40))
    img = Image.composite(img, Image.new("RGB", img.size, (226, 226, 222)), wash.point(lambda p: 255 if p > 96 else 255))

    # Grey it down a touch (scanner output is not saturated).
    grey = img.convert("L").convert("RGB")
    img = Image.blend(img, grey, 0.55)

    # Sensor noise.
    px = img.load()
    for _ in range(int(img.width * img.height * 0.02)):
        x, y = int(nxt() * img.width), int(nxt() * img.height)
        r, g, b = px[x, y]
        k = int((nxt() - 0.5) * 46)
        px[x, y] = (max(0, min(255, r + k)), max(0, min(255, g + k)), max(0, min(255, b + k)))

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=int(58 + nxt() * 22))
    return out
