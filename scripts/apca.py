#!/usr/bin/env python3
"""Color contrast calculator: WCAG 2.x ratio, APCA-W3 0.1.9 Lc, fontLookupAPCA.

For each text/background pair: the WCAG 2.x ratio with an AA reading, the
APCA Lc (apca-w3 0.1.9, base constants 0.0.98G-4g) with its Bronze role
level, and the fontLookupAPCA minimum size per weight. Also suggests the
nearest passing color (OKLCH lightness, hue kept) and audits Tailwind v4 /
shadcn themes. No external dependencies (Python stdlib only).

Reference:
  - https://github.com/Myndex/apca-w3 (APCA port; see NOTICE for its terms)
  - https://git.apcacontrast.com/documentation/WhyAPCA

Color formats supported:
  - Hex:           #fff, #ffffff, #fffffff0
  - rgb()/rgba():  rgb(255,255,255), rgb(255 255 255 / 50%)
  - hsl()/hsla():  hsl(0 0% 50%), hsla(120, 100%, 25%, 0.5)
  - oklch()/oklab: oklch(0.205 0 0), oklab(0.5 0.05 -0.1)
  - color():       color(srgb 1 0 0), color(display-p3 1 0 0),
                   color(rec2020 1 0 0), color(srgb-linear 0.5 0.5 0.5)
  - Named:         red, white, rebeccapurple, transparent, ...

Usage:
  apca.py <fg> <bg>                          Single pair
  apca.py --json <fg> <bg>                   Single pair, JSON
  apca.py --batch pairs.json                 Batch from JSON
  apca.py --from-tailwind globals.css        Extract tokens from Tailwind v4 CSS
  apca.py --reverse <bg> <target_lc>        Grey that reaches target |Lc|
  apca.py --suggest <fg> <bg> --size 14      Nearest passing color, hue kept
  apca.py --from-tailwind globals.css --suggest
                                             Audit plus a fix per failing pair
  apca.py --tokens theme.css --bg-token bg --batch pairs.json
                                             Pairs named by token, per mode
"""

import argparse
import json
import math
import os
import re
import sys
from typing import Optional, Tuple, List, Dict, Any

# Import the sibling _tables module by this file's location rather than relying
# on the script directory being on sys.path: `python3 -I` (isolated mode) drops
# it, and so do some launchers that exec the file from another working dir.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from _tables import (  # noqa: E402  (needs the sys.path entry above)
    CONTRAST_LEVELS,
    WEIGHTS,
    FONT_MATRIX_ASCEND,
    FONT_DELTA_ASCEND,
    NAMED_COLORS,
    P3_TO_SRGB_LINEAR,
    REC2020_TO_SRGB_LINEAR,
)


# ============================================================
# APCA-W3 v0.1.9 constants (base algorithm 0.0.98G-4g)
# ============================================================
MAIN_TRC = 2.4
S_RCO, S_GCO, S_BCO = 0.2126729, 0.7151522, 0.0721750
NORM_BG, NORM_TXT = 0.56, 0.57
REV_TXT, REV_BG = 0.62, 0.65
BLK_THRS, BLK_CLMP = 0.022, 1.414
SCALE_BOW, LO_BOW_OFFSET = 1.14, 0.027
SCALE_WOB, LO_WOB_OFFSET = 1.14, 0.027
DELTA_Y_MIN = 0.0005
LO_CLIP = 0.1


# ============================================================
# Color parsing
# ============================================================
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
RGB_RE = re.compile(
    r"^rgba?\(\s*([\d.]+%?)[,\s]+([\d.]+%?)[,\s]+([\d.]+%?)"
    r"(?:\s*[,/]\s*([\d.]+%?))?\s*\)$",
    re.IGNORECASE,
)
HSL_RE = re.compile(
    r"^hsla?\(\s*([\d.]+)(?:deg|rad|turn)?\s*[,\s]\s*([\d.]+)%\s*[,\s]\s*([\d.]+)%"
    r"(?:\s*[,/]\s*([\d.]+%?))?\s*\)$",
    re.IGNORECASE,
)
OKLCH_RE = re.compile(
    r"^oklch\(\s*([\d.]+%?)\s+([\d.]+%?)\s+(-?[\d.]+)(?:deg)?"
    r"(?:\s*/\s*([\d.]+%?))?\s*\)$",
    re.IGNORECASE,
)
OKLAB_RE = re.compile(
    r"^oklab\(\s*([\d.]+%?)\s+(-?[\d.]+%?)\s+(-?[\d.]+%?)"
    r"(?:\s*/\s*([\d.]+%?))?\s*\)$",
    re.IGNORECASE,
)
COLOR_FN_RE = re.compile(
    r"^color\(\s*([a-z0-9-]+)\s+(-?[\d.]+%?)\s+(-?[\d.]+%?)\s+(-?[\d.]+%?)"
    r"(?:\s*/\s*([\d.]+%?))?\s*\)$",
    re.IGNORECASE,
)


def _pct(v: str, base: float = 1.0) -> float:
    v = v.strip()
    if v.endswith("%"):
        return float(v[:-1]) / 100.0 * base
    return float(v)


def _rgb_component(v: str) -> int:
    """Accept '255' or '100%' (CSS rgb() channel)."""
    v = v.strip()
    if v.endswith("%"):
        return _clamp_byte(round(float(v[:-1]) / 100.0 * 255))
    # CSS: a plain number is on the 0–255 scale, so rgb(0.5 0.5 0.5) is near
    # black. For 0–1 channels write color(srgb 0.5 0.5 0.5).
    return _clamp_byte(math.floor(float(v) + 0.5))


def _clamp_byte(v: int) -> int:
    return max(0, min(255, int(v)))


def parse_color(s: str) -> Tuple[Tuple[int, int, int], float]:
    """Parse any supported color string → ((r, g, b), alpha) in 0–255 sRGB."""
    s = s.strip()
    s_lower = s.lower()

    # Named color
    if s_lower == "transparent":
        return (0, 0, 0), 0.0
    if s_lower in NAMED_COLORS:
        return NAMED_COLORS[s_lower], 1.0

    # Hex
    m = HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            return tuple(int(c * 2, 16) for c in h), 1.0  # type: ignore
        if len(h) == 4:
            r, g, b, a = (int(c * 2, 16) for c in h)
            return (r, g, b), a / 255.0
        if len(h) == 6:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)), 1.0
        if len(h) == 8:
            return (
                (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)),
                int(h[6:8], 16) / 255.0,
            )
        raise ValueError(f"Invalid hex: {s}")

    # rgb() / rgba()
    m = RGB_RE.match(s)
    if m:
        r, g, b = (_rgb_component(m.group(i)) for i in (1, 2, 3))
        a = _pct(m.group(4), 1.0) if m.group(4) else 1.0
        return (r, g, b), a

    # hsl() / hsla()
    m = HSL_RE.match(s)
    if m:
        h_raw = s_lower
        h_deg = _hue_to_deg(h_raw, float(m.group(1)))
        sat = float(m.group(2)) / 100.0
        lit = float(m.group(3)) / 100.0
        a = _pct(m.group(4), 1.0) if m.group(4) else 1.0
        return _hsl_to_srgb(h_deg, sat, lit), a

    # oklch()
    m = OKLCH_RE.match(s)
    if m:
        L = _pct(m.group(1), 1.0)
        C = _pct(m.group(2), 0.4)  # 100% chroma scale per CSS spec
        h = float(m.group(3))
        a = _pct(m.group(4), 1.0) if m.group(4) else 1.0
        return _oklch_to_srgb(L, C, h), a

    # oklab()
    m = OKLAB_RE.match(s)
    if m:
        L = _pct(m.group(1), 1.0)
        a_ = _pct(m.group(2), 0.4)
        b_ = _pct(m.group(3), 0.4)
        alpha = _pct(m.group(4), 1.0) if m.group(4) else 1.0
        return _oklab_to_srgb(L, a_, b_), alpha

    # color() function
    m = COLOR_FN_RE.match(s)
    if m:
        space = m.group(1).lower()
        c1 = _pct(m.group(2), 1.0)
        c2 = _pct(m.group(3), 1.0)
        c3 = _pct(m.group(4), 1.0)
        alpha = _pct(m.group(5), 1.0) if m.group(5) else 1.0
        return _color_fn_to_srgb(space, c1, c2, c3), alpha

    raise ValueError(f"Unsupported color: {s!r}")


def _hue_to_deg(raw: str, value: float) -> float:
    if "rad" in raw:
        return math.degrees(value)
    if "turn" in raw:
        return value * 360.0
    return value  # deg or unitless


# ----- HSL → sRGB -----
def _hsl_to_srgb(h_deg: float, s: float, l: float) -> Tuple[int, int, int]:
    h = (h_deg % 360.0) / 360.0
    if s == 0:
        v = round(l * 255)
        return (v, v, v)
    q = l + s - l * s if l >= 0.5 else l * (1 + s)
    p = 2 * l - q

    def to_rgb(t: float) -> int:
        if t < 0:
            t += 1
        if t > 1:
            t -= 1
        if t < 1 / 6:
            v = p + (q - p) * 6 * t
        elif t < 1 / 2:
            v = q
        elif t < 2 / 3:
            v = p + (q - p) * (2 / 3 - t) * 6
        else:
            v = p
        return _clamp_byte(round(v * 255))

    return (to_rgb(h + 1 / 3), to_rgb(h), to_rgb(h - 1 / 3))


# ----- Oklch / Oklab → sRGB -----
def _oklch_to_srgb(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    h_rad = math.radians(h_deg)
    return _oklab_to_srgb(L, C * math.cos(h_rad), C * math.sin(h_rad))


def _oklab_to_srgb(L: float, a: float, b: float) -> Tuple[int, int, int]:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r_lin = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g_lin = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_lin = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return tuple(_lin_to_srgb_byte(c) for c in (r_lin, g_lin, b_lin))  # type: ignore


# ----- color() function dispatch -----
def _color_fn_to_srgb(
    space: str, c1: float, c2: float, c3: float
) -> Tuple[int, int, int]:
    if space == "srgb":
        return tuple(_clamp_byte(round(c * 255)) for c in (c1, c2, c3))  # type: ignore
    if space == "srgb-linear":
        return tuple(_lin_to_srgb_byte(c) for c in (c1, c2, c3))  # type: ignore
    if space in ("display-p3", "p3"):
        return _wide_gamut_to_srgb((c1, c2, c3), P3_TO_SRGB_LINEAR, _srgb_to_linear)
    if space in ("rec2020", "rec.2020", "bt2020"):
        return _wide_gamut_to_srgb((c1, c2, c3), REC2020_TO_SRGB_LINEAR, _gamma24_to_linear)
    raise ValueError(f"Unsupported color() space: {space}")


def _wide_gamut_to_srgb(
    rgb: Tuple[float, float, float],
    matrix: Tuple[Tuple[float, float, float], ...],
    decode,
) -> Tuple[int, int, int]:
    # Decode with the space's own transfer function (CSS Color 4):
    # display-p3 uses the sRGB curve, rec2020 a pure 2.4 gamma (BT.1886,
    # CSS WG issue 12574), then convert linear light to sRGB and clip.
    lin = tuple(decode(c) for c in rgb)
    out = tuple(
        matrix[i][0] * lin[0] + matrix[i][1] * lin[1] + matrix[i][2] * lin[2]
        for i in range(3)
    )
    return tuple(_lin_to_srgb_byte(c) for c in out)  # type: ignore


def _gamma24_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return c ** 2.4


def _srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lin_to_srgb_byte(c: float) -> int:
    c = max(0.0, min(1.0, c))
    srgb = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
    return _clamp_byte(round(srgb * 255))


# ============================================================
# Alpha compositing (UNOFFICIAL extension)
# ============================================================
# Text alpha: blended over the background in gamma-encoded sRGB with
# JS-style rounding, the same way apca-w3's alphaBlend() does it.
# Translucent backgrounds: apca-w3 has no rule for them. This script blends
# them over the layer underneath (white for a single pair, the mode's page
# background in a Tailwind audit). That part is this script's assumption.

def composite(
    fg: Tuple[int, int, int], fg_alpha: float, bg: Tuple[int, int, int]
) -> Tuple[int, int, int]:
    if fg_alpha >= 1.0:
        return fg
    if fg_alpha <= 0.0:
        return bg
    return tuple(  # type: ignore
        min(255, int(math.floor(fg_alpha * fg[i] + (1 - fg_alpha) * bg[i] + 0.5)))
        for i in range(3)
    )


# ============================================================
# APCA core
# ============================================================
def srgb_to_y(rgb: Tuple[int, int, int]) -> float:
    r, g, b = (c / 255.0 for c in rgb)
    return S_RCO * (r ** MAIN_TRC) + S_GCO * (g ** MAIN_TRC) + S_BCO * (b ** MAIN_TRC)


def apca_lc(txt_rgb: Tuple[int, int, int], bg_rgb: Tuple[int, int, int]) -> float:
    """Signed Lc rounded to 0.1 for display. Use apca_lc_raw() for lookups."""
    return round(apca_lc_raw(txt_rgb, bg_rgb), 1)


def apca_lc_raw(txt_rgb: Tuple[int, int, int], bg_rgb: Tuple[int, int, int]) -> float:
    """Return signed Lc. Positive = dark text on light bg, negative = inverse."""
    txt_y = srgb_to_y(txt_rgb)
    bg_y = srgb_to_y(bg_rgb)

    if txt_y < BLK_THRS:
        txt_y = txt_y + (BLK_THRS - txt_y) ** BLK_CLMP
    if bg_y < BLK_THRS:
        bg_y = bg_y + (BLK_THRS - bg_y) ** BLK_CLMP

    if abs(bg_y - txt_y) < DELTA_Y_MIN:
        return 0.0

    if bg_y > txt_y:  # Dark text on light bg
        sapc = (bg_y ** NORM_BG - txt_y ** NORM_TXT) * SCALE_BOW
        out = 0.0 if sapc < LO_CLIP else (sapc - LO_BOW_OFFSET)
    else:  # Light text on dark bg
        sapc = (bg_y ** REV_BG - txt_y ** REV_TXT) * SCALE_WOB
        out = 0.0 if sapc > -LO_CLIP else (sapc + LO_WOB_OFFSET)

    return out * 100


def wcag2_ratio(a_rgb: Tuple[int, int, int], b_rgb: Tuple[int, int, int]) -> float:
    """WCAG 2.x contrast ratio, floored to 2 decimals (never rounds up to a pass).

    Legal regimes (ADA, Section 508, EN 301 549, KWCAG) still cite this, not
    APCA: AA = 4.5 for normal text, 3 for large text (18pt, or 14pt bold).
    3:1 for UI components and graphics is SC 1.4.11, added in WCAG 2.1.
    """
    def lum(rgb: Tuple[int, int, int]) -> float:
        lin = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            for c in (v / 255.0 for v in rgb)
        ]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    hi, lo = sorted((lum(a_rgb), lum(b_rgb)), reverse=True)
    return math.floor((hi + 0.05) / (lo + 0.05) * 100) / 100


# ============================================================
# fontLookupAPCA — port of apca-w3 0.1.9
# ============================================================
NON_TEXT, DO_NOT_USE = 777, 999


def font_lookup(lc: float) -> List[float]:
    """Port of apca-w3 0.1.9 fontLookupAPCA(): minimum px for weights 100..900.

    777 = non-text / spot text only, 999 = do not use. Pass the unrounded Lc:
    upstream interpolates within the 5-Lc row, so rounding first can shift
    a size by 0.5px at row edges.
    """
    c = abs(lc)
    # Upstream row index is floor(c/5) into a table whose row 0 is a header,
    # so the data row is index-1. For 0 < c < 5 upstream lands on the header
    # row and returns the weight labels (500..900) as "sizes"; treat as 999.
    index = 1 if c == 0 else int(c * 0.2)
    if index < 1:
        return [float(DO_NOT_USE)] * len(WEIGHTS)
    row = min(index - 1, len(CONTRAST_LEVELS) - 1)
    score_adj = (c - CONTRAST_LEVELS[row]) * 0.2
    sizes = []
    for cell, delta in zip(FONT_MATRIX_ASCEND[row], FONT_DELTA_ASCEND[row]):
        if cell > 400:  # sentinel kept as-is
            sizes.append(float(cell))
        elif c < 14.5:
            sizes.append(float(DO_NOT_USE))
        elif c < 29.5:
            sizes.append(float(NON_TEXT))
        elif cell > 24:  # whole px above 24px (JS Math.round: half rounds up)
            sizes.append(float(math.floor(cell - delta * score_adj + 0.5)))
        else:  # 0.5px steps at or below 24px
            sizes.append(cell - int(2.0 * delta * score_adj) * 0.5)
    return sizes


def font_min_size(lc: float, weight: int) -> Optional[float]:
    """Minimum font size (px) for this Lc and weight; None for 777/999."""
    if weight not in WEIGHTS:
        # Snap to nearest valid weight
        weight = min(WEIGHTS, key=lambda w: abs(w - weight))
    size = font_lookup(lc)[WEIGHTS.index(weight)]
    return None if size in (NON_TEXT, DO_NOT_USE) else size


def passes_at(lc: float, size_px: float, weight: int) -> bool:
    """Does this Lc / weight pass at requested font size?"""
    min_size = font_min_size(lc, weight)
    return min_size is not None and size_px >= min_size


# ============================================================
# Common-size matrix view
# ============================================================
TYPICAL_SIZES = [12, 14, 16, 18, 24, 32]
TYPICAL_WEIGHTS = [400, 500, 600, 700]


def size_weight_matrix(lc: float) -> List[Dict[str, Any]]:
    """For a given Lc, return pass/fail for typical (size, weight) cells."""
    rows = []
    for size in TYPICAL_SIZES:
        row: Dict[str, Any] = {"size_px": size}
        for w in TYPICAL_WEIGHTS:
            row[f"w{w}"] = "PASS" if passes_at(lc, size, w) else "fail"
        rows.append(row)
    return rows


# ============================================================
# Reverse APCA — find a foreground that hits target Lc on a given bg
# ============================================================
def reverse_apca(
    bg_rgb: Tuple[int, int, int], target_lc: float, polarity: str = "auto"
) -> Optional[Tuple[int, int, int]]:
    """Neutral grey foreground whose |Lc| on bg is the smallest value >= target.

    polarity:
      'auto' — dark text if bg luminance > 0.4, else light text; falls back
               to the other polarity when the preferred one cannot reach
      'BoW'  — force dark text (positive Lc)
      'WoB'  — force light text (negative Lc)

    Returns greyscale (v, v, v), or None if no grey reaches the target.
    """
    target = abs(target_lc)
    best: Dict[str, Tuple[float, Tuple[int, int, int]]] = {}
    for v in range(256):  # 256 candidates: exhaustive is cheaper than clever
        fg = (v, v, v)
        lc = apca_lc_raw(fg, bg_rgb)
        pol = "BoW" if lc > 0 else "WoB"
        if abs(lc) >= target and (pol not in best or abs(lc) < best[pol][0]):
            best[pol] = (abs(lc), fg)
    if polarity == "auto":
        preferred = "BoW" if srgb_to_y(bg_rgb) > 0.4 else "WoB"
        order = [preferred, "WoB" if preferred == "BoW" else "BoW"]
    else:
        order = [polarity]
    for pol in order:
        if pol in best:
            return best[pol][1]
    return None


def max_grey_lc(bg_rgb: Tuple[int, int, int]) -> float:
    """Largest |Lc| any neutral grey reaches on bg (black or white text)."""
    return max(abs(apca_lc_raw((v, v, v), bg_rgb)) for v in (0, 255))


# ============================================================
# WCAG 2.x AA and APCA Bronze readings (added in 2.0.0, additive)
# ============================================================
# WCAG 2.x "large text": at least 18pt, or 14pt bold. CSS px = pt * 4/3.
WCAG_LARGE_PX = 24.0
WCAG_LARGE_BOLD_PX = 18.66
# APCA Bronze simple mode (readtech.org ARC, draft/beta): minimum |Lc| per role.
BRONZE_LEVELS = [
    (90.0, "preferred body"),
    (75.0, "body"),
    (60.0, "content"),
    (45.0, "large"),
    (30.0, "spot"),
    (15.0, "non-text"),
]
ROLE_FLOOR = {"body": 75.0, "content": 60.0, "large": 45.0, "spot": 30.0}


def wcag_is_large(size_px: float, weight: int) -> bool:
    return size_px >= WCAG_LARGE_PX or (size_px >= WCAG_LARGE_BOLD_PX and weight >= 700)


def wcag_aa(ratio: float, size_px: Optional[float] = None, weight: int = 400) -> str:
    """AA reading. Without a size: 'text' (>=4.5), 'large only' (>=3), 'fail'.

    With a size and weight: 'pass' or 'fail' against 4.5 or 3 for that text.
    """
    if size_px is None:
        return "text" if ratio >= 4.5 else "large only" if ratio >= 3.0 else "fail"
    need = 3.0 if wcag_is_large(size_px, weight) else 4.5
    return "pass" if ratio >= need else "fail"


def bronze_level(lc: float) -> str:
    """Highest APCA Bronze role this |Lc| reaches, or 'none' below Lc 15."""
    for floor, name in BRONZE_LEVELS:
        if abs(lc) >= floor:
            return name
    return "none"


# ============================================================
# Suggest: nearest passing color, hue kept (added in 2.0.0)
# ============================================================
# Walk OKLCH lightness away from the original, keep hue, keep chroma unless the
# color leaves sRGB (then reduce chroma, as CSS Color 4 gamut mapping does),
# and re-measure the printed value after rounding. Smallest L change wins.

def srgb_to_oklch(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    lin = [_srgb_to_linear(c / 255.0) for c in rgb]
    l = 0.4122214708 * lin[0] + 0.5363325363 * lin[1] + 0.0514459929 * lin[2]
    m = 0.2119034982 * lin[0] + 0.6806995451 * lin[1] + 0.1073969566 * lin[2]
    s = 0.0883024619 * lin[0] + 0.2817188376 * lin[1] + 0.6299787005 * lin[2]
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def _oklch_linear(L: float, C: float, h: float) -> Tuple[float, float, float]:
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def _in_gamut(L: float, C: float, h: float) -> bool:
    return all(-1e-6 <= v <= 1 + 1e-6 for v in _oklch_linear(L, C, h))


def _map_chroma(L: float, C: float, h: float) -> float:
    """Largest chroma <= C that keeps (L, C, h) inside sRGB."""
    if _in_gamut(L, C, h):
        return C
    lo, hi = 0.0, C
    for _ in range(32):
        mid = (lo + hi) / 2
        if _in_gamut(L, mid, h):
            lo = mid
        else:
            hi = mid
    return lo


def _fmt_oklch(L: float, C: float, h: float) -> str:
    L = min(1.0, max(0.0, L)) + 0.0  # no "-0.000"
    if C < 0.0005:
        return f"oklch({L:.3f} 0 0)"
    return f"oklch({L:.3f} {C:.3f} {h:.1f})"


def suggest_color(
    fg_str: str,
    bg_str: str,
    *,
    size_px: float = 16.0,
    weight: int = 400,
    role: Optional[str] = None,
    target: str = "both",
    change: str = "fg",
    under: Tuple[int, int, int] = (255, 255, 255),
) -> Dict[str, Any]:
    """Nearest color for `change` ('fg' or 'bg') that meets `target`.

    target: 'wcag'   WCAG 2.x AA for this size/weight (4.5, or 3 for large text)
            'apca'   APCA Bronze floor for `role`
            'both'   both of the above (default)
            'lookup' fontLookupAPCA minimum for this size/weight (strict)
    role:   body 75, content 60, large 45, spot 30. Default: large if the text
            is WCAG large, else content.
    Translucent inputs are blended first (bg over `under`, fg over bg); the
    suggestion is an opaque color.
    """
    fg_rgb, fg_a = parse_color(fg_str)
    bg_rgb, bg_a = parse_color(bg_str)
    if bg_a < 1.0:
        bg_rgb = composite(bg_rgb, bg_a, under)
    if fg_a < 1.0:
        fg_rgb = composite(fg_rgb, fg_a, bg_rgb)
    if role is None:
        role = "large" if wcag_is_large(size_px, weight) else "content"
    if role not in ROLE_FLOOR:
        raise ValueError(f"role must be one of {', '.join(ROLE_FLOOR)}")
    if target not in ("wcag", "apca", "both", "lookup"):
        raise ValueError("target must be wcag, apca, both or lookup")
    wcag_need = 3.0 if wcag_is_large(size_px, weight) else 4.5
    floor = ROLE_FLOOR[role]

    def meets(f: Tuple[int, int, int], b: Tuple[int, int, int]) -> bool:
        lc = apca_lc_raw(f, b)
        ok = True
        if target in ("wcag", "both"):
            ok = ok and wcag2_ratio(f, b) >= wcag_need
        if target in ("apca", "both"):
            ok = ok and abs(lc) >= floor
        if target == "lookup":
            ok = ok and passes_at(lc, size_px, weight)
        return ok

    def pair(c: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        return (c, bg_rgb) if change == "fg" else (fg_rgb, c)

    wanted = {
        "wcag": f"WCAG {wcag_need:g}:1",
        "apca": f"APCA Bronze {role} Lc {floor:g}",
        "both": f"WCAG {wcag_need:g}:1 + APCA Bronze {role} Lc {floor:g}",
        "lookup": f"fontLookupAPCA {size_px:g}px @ {weight}",
    }[target]
    start = fg_rgb if change == "fg" else bg_rgb
    out: Dict[str, Any] = {
        "change": change,
        "target": wanted,
        "start_hex": "#{:02x}{:02x}{:02x}".format(*start),
        "already_meets": meets(*pair(start)),
    }
    L0, C0, h0 = srgb_to_oklch(start)
    if out["already_meets"]:
        f, b = pair(start)
        out.update({"found": True, "hex": out["start_hex"], "oklch": _fmt_oklch(L0, C0, h0),
                    "start_oklch": _fmt_oklch(L0, C0, h0), "chroma_reduced": False,
                    "lc": round(apca_lc_raw(f, b), 1), "wcag2_ratio": wcag2_ratio(f, b)})
        return out
    best = None
    for direction in (-1, 1):
        step = 0
        while True:
            L = round(L0 + direction * step * 0.0025, 4)
            if L < -1e-9 or L > 1 + 1e-9:
                break
            L = min(1.0, max(0.0, L))
            C = _map_chroma(L, C0, h0)
            text = _fmt_oklch(L, C, h0)
            rgb, _ = parse_color(text)  # re-measure what we will print
            if meets(*pair(rgb)):
                if best is None or abs(L - L0) < best[0]:
                    best = (abs(L - L0), text, rgb, C)
                break
            step += 1
    if best is None:
        out["found"] = False
        return out
    _, text, rgb, C = best
    f, b = pair(rgb)
    out.update({
        "found": True,
        "oklch": text,
        "hex": "#{:02x}{:02x}{:02x}".format(*rgb),
        "start_oklch": _fmt_oklch(L0, C0, h0),
        "chroma_reduced": C < C0 - 0.0005,
        "lc": round(apca_lc_raw(f, b), 1),
        "wcag2_ratio": wcag2_ratio(f, b),
    })
    return out


def format_suggestion(s: Dict[str, Any]) -> str:
    what = "text" if s["change"] == "fg" else "background"
    if s.get("already_meets"):
        return f"{what} {s['start_hex']} already meets {s['target']}"
    if not s.get("found"):
        return (f"no {what} color with this hue meets {s['target']}; "
                f"change the other color, the size or weight, or the target")
    note = ", chroma reduced to stay in sRGB" if s["chroma_reduced"] else ""
    return (f"{what} {s['start_hex']} → {s['oklch']} ({s['hex']}): "
            f"Lc {s['lc']:+.1f}, {s['wcag2_ratio']:.2f}:1, meets {s['target']}{note}")


# ============================================================
# Verdict (fontLookupAPCA at weight 400)
# ============================================================
def verdict_for(lc: float) -> str:
    """Human-readable verdict using fontLookupAPCA at weight=400.

    States only what the lookup says (a minimum size). Whether that size is
    fine for body text is a separate Bronze-level question (Lc 75 minimum).
    """
    size = font_lookup(lc)[WEIGHTS.index(400)]
    if size == DO_NOT_USE:
        return "Fail — too low for anything"
    if size == NON_TEXT:
        return "Fail for text — non-text / spot only"
    return f"Text ≥{size:g}px @ 400wt"


# ============================================================
# Single-pair evaluation
# ============================================================
def evaluate(
    fg_str: str,
    bg_str: str,
    *,
    matrix: bool = False,
    under: Tuple[int, int, int] = (255, 255, 255),
    size_px: Optional[float] = None,
    weight: int = 400,
) -> Dict[str, Any]:
    """Measure fg on bg. A translucent bg is blended over `under` (default white).

    With size_px, `wcag2_aa` is pass/fail for that text and `lookup_pass` says
    whether fontLookupAPCA passes it; without, `wcag2_aa` is text/large only/fail.
    """
    fg_rgb, fg_alpha = parse_color(fg_str)
    bg_rgb, bg_alpha = parse_color(bg_str)

    bg_composited = bg_alpha < 1.0
    if bg_composited:
        bg_rgb = composite(bg_rgb, bg_alpha, under)

    fg_composited = fg_alpha < 1.0
    composed_fg = composite(fg_rgb, fg_alpha, bg_rgb) if fg_composited else fg_rgb

    lc_raw = apca_lc_raw(composed_fg, bg_rgb)
    lc = round(lc_raw, 1)

    result = {
        "fg_input": fg_str,
        "bg_input": bg_str,
        "fg_alpha": fg_alpha,
        "bg_rgb": list(bg_rgb),
        "composed_fg_rgb": list(composed_fg),
        "lc": lc,
        "polarity": "BoW" if lc_raw > 0 else "WoB" if lc_raw < 0 else "none",
        "wcag2_ratio": wcag2_ratio(composed_fg, bg_rgb),
        "verdict": verdict_for(lc_raw),
        "min_size_per_weight": {
            f"w{w}": font_min_size(lc_raw, w) for w in TYPICAL_WEIGHTS
        },
        "alpha_compositing_used": fg_composited or bg_composited,
        "bg_alpha": bg_alpha,
        "wcag2_aa": None,
        "apca_bronze": bronze_level(lc_raw),
    }
    result["wcag2_aa"] = wcag_aa(result["wcag2_ratio"], size_px, weight)
    if size_px is not None:
        result["size_px"] = size_px
        result["weight"] = weight
        result["lookup_pass"] = passes_at(lc_raw, size_px, weight)
    if matrix:
        result["size_weight_matrix"] = size_weight_matrix(lc_raw)
    return result


# ============================================================
# Batch mode
# ============================================================
def load_batch(path: str) -> List[Dict[str, str]]:
    with open(path) as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "background" in data and "tokens" in data:
        bg = data["background"]
        return [{"name": k, "fg": v, "bg": bg} for k, v in data["tokens"].items()]
    raise ValueError("Batch file must be a list or {background, tokens}")


def evaluate_batch(
    pairs: List[Dict[str, str]], *, matrix: bool = False
) -> List[Dict[str, Any]]:
    results = []
    for pair in pairs:
        try:
            r = evaluate(pair["fg"], pair["bg"], matrix=matrix,
                         size_px=pair.get("size"), weight=int(pair.get("weight", 400)))
            r["name"] = pair.get("name", "")
            results.append(r)
        except Exception as e:
            results.append(
                {
                    "name": pair.get("name", ""),
                    "fg_input": pair.get("fg"),
                    "bg_input": pair.get("bg"),
                    "error": str(e),
                }
            )
    return results


# ============================================================
# Tailwind v4 / shadcn globals.css extractor
# ============================================================
# A small scanner rather than one regex: it strips comments, follows brace
# depth, and keeps the at-rule context of every block, so that
#   @media (prefers-color-scheme: dark) { :root { ... } }
# lands in dark mode instead of overwriting the light values, selector lists
# such as `:root, :host` are read, and nested blocks do not cut a block short.

LIGHT_SELECTORS = {":root", "html", ":host", "body", ".light", ":root.light", "html.light"}
DARK_SELECTOR_RE = re.compile(
    r"\.dark\b|\[data-(?:theme|mode|color-scheme|color-mode)\s*=\s*['\"]?dark['\"]?\s*\]",
    re.IGNORECASE,
)
LIGHT_ATTR_RE = re.compile(
    r"\[data-(?:theme|mode|color-scheme|color-mode)\s*=\s*['\"]?light['\"]?\s*\]",
    re.IGNORECASE,
)
DECL_RE = re.compile(r"--([A-Za-z0-9_-]+)\s*:\s*([^;]*)")
VAR_RE = re.compile(r"var\(\s*--([A-Za-z0-9_-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
# shadcn's Tailwind v3 themes store bare HSL channels: `--primary: 222.2 47.4% 11.2%`
HSL_CHANNELS_RE = re.compile(
    r"^\s*(-?[\d.]+)(?:deg)?\s+([\d.]+)%\s+([\d.]+)%\s*(?:/\s*([\d.]+%?))?\s*$"
)


def _scan_blocks(css: str) -> List[Tuple[List[str], str]]:
    """Return (preludes from outermost to this block, declarations text) per block."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    blocks: List[Tuple[List[str], str]] = []
    stack: List[Tuple[str, List[str]]] = []  # (prelude, own text pieces)
    buf: List[str] = []
    for ch in css:
        if ch == "{":
            prelude = "".join(buf).strip()
            # the prelude is what follows the last statement end in this block
            prelude = re.split(r"[;{}]", prelude)[-1].strip()
            if stack:
                stack[-1][1].append("".join(buf))
            stack.append((prelude, []))
            buf = []
        elif ch == "}":
            if not stack:
                buf = []
                continue
            prelude, pieces = stack.pop()
            pieces.append("".join(buf))
            blocks.append(([p for p, _ in stack] + [prelude], "".join(pieces)))
            buf = []
        else:
            buf.append(ch)
    return blocks


ROOT_SELECTORS = {":root", "html", ":host"}


def _specificity(sel: str) -> Tuple[int, int, int]:
    """Rough CSS specificity (ids, classes/attributes/pseudo-classes, types)."""
    s = re.sub(r"\[[^\]]*\]", " .a ", sel)
    ids = len(re.findall(r"#[\w-]+", s))
    cls = len(re.findall(r"\.[\w-]+|:(?!:)[\w-]+", s))
    typ = len(re.findall(r"(?:^|[\s>+~])[a-zA-Z][\w-]*", s))
    return (ids, cls, typ)


def _block_applies(preludes: List[str]) -> Dict[str, Tuple[int, int, int]]:
    """Which modes a block applies to on the root element, with its specificity.

    {'theme': ...} for Tailwind @theme blocks, {} for blocks that are not
    root-level token blocks. A :root block applies in dark mode too (the dark
    class or attribute sits on <html>), so a later :root rule of the same
    specificity overrides [data-theme=dark], exactly as the browser does.
    """
    *outer, own = preludes
    zero = (0, 0, 0)
    if own.lower().startswith("@theme"):
        return {"theme": zero}
    if own.startswith("@"):
        return {}
    media_dark = any(re.search(r"prefers-color-scheme\s*:\s*dark", p, re.I) for p in outer)
    media_light = any(re.search(r"prefers-color-scheme\s*:\s*light", p, re.I) for p in outer)
    out: Dict[str, Tuple[int, int, int]] = {}

    def put(mode: str, spec: Tuple[int, int, int]) -> None:
        if mode not in out or spec > out[mode]:
            out[mode] = spec

    for sel in (x.strip() for x in own.split(",")):
        if not sel:
            continue
        low = sel.lower()
        spec = _specificity(sel)
        if DARK_SELECTOR_RE.search(sel):
            put("dark", spec)
        elif low in ROOT_SELECTORS or low == "body":
            if not media_light:
                put("dark", spec)
            if not media_dark:
                put("light", spec)
        elif low in LIGHT_SELECTORS or LIGHT_ATTR_RE.search(sel):
            if not media_dark:
                put("light", spec)
    return out


def _find_tailwind_palette(css_path: str) -> Dict[str, str]:
    """Tailwind's default palette from the project's own node_modules, if present."""
    d = os.path.dirname(os.path.abspath(css_path))
    for _ in range(8):
        cand = os.path.join(d, "node_modules", "tailwindcss", "theme.css")
        if os.path.isfile(cand):
            with open(cand) as f:
                return {k: v.strip() for k, v in DECL_RE.findall(f.read())}
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return {}


def _resolve(value: str, scopes: List[Dict[str, str]], depth: int = 0) -> Optional[str]:
    """Inline var(--x[, fallback]) using the first scope that defines --x."""
    if depth > 10:
        return None
    m = VAR_RE.search(value)
    if not m:
        return value
    name, fallback = m.group(1), m.group(2)
    rep = next((s[name] for s in scopes if name in s), None)
    if rep is None:
        rep = fallback.strip() if fallback else None
    if rep is None:
        return None
    return _resolve(value[: m.start()] + rep + value[m.end():], scopes, depth + 1)


def extract_tailwind_tokens(css_path: str) -> Dict[str, Any]:
    """Parse a theme file into {'light': {...}, 'dark': {...}, 'notes': [...], ...}.

    Light comes from :root / html / :host / .light blocks; dark from .dark,
    [data-theme=dark], @media (prefers-color-scheme: dark) and the :root
    rules that also apply there. Each mode keeps the cascade winner
    (specificity, then source order). var() is resolved
    within the mode, then the file's @theme blocks, then Tailwind's default
    palette in the project's node_modules. Values that still are not a color
    this script can read are listed in 'skipped' instead of dropped silently.
    """
    with open(css_path) as f:
        css = f.read()
    # mode -> var -> ((specificity, source order), value); the cascade winner is kept
    won: Dict[str, Dict[str, Tuple[Tuple[Tuple[int, int, int], int], str]]] = {
        "light": {}, "dark": {}, "theme": {}
    }
    dark_sources = set()
    order = 0
    for preludes, body in _scan_blocks(css):
        applies = _block_applies(preludes)
        own = preludes[-1].lower()
        if "dark" in applies and (DARK_SELECTOR_RE.search(own) or any(
            re.search(r"prefers-color-scheme\s*:\s*dark", p, re.I) for p in preludes[:-1]
        )):
            dark_sources.add(" > ".join(p for p in preludes if p))
        for var, value in DECL_RE.findall(body):
            order += 1
            for mode, spec in applies.items():
                key = (spec, order)
                if var not in won[mode] or key >= won[mode][var][0]:
                    won[mode][var] = (key, value.strip())
    raw = {m: {k: v for k, (_, v) in won[m].items()} for m in won}
    has_dark = bool(dark_sources)
    palette = _find_tailwind_palette(css_path)
    notes: List[str] = []
    if palette:
        notes.append("var(--color-*) not defined in the file was read from node_modules/tailwindcss/theme.css")
    if dark_sources:
        notes.append("dark tokens from: " + "; ".join(sorted(dark_sources)))
    out: Dict[str, Any] = {"light": {}, "dark": {}, "skipped": {"light": {}, "dark": {}},
                           "has_dark": has_dark, "notes": notes}
    for mode in ("light", "dark"):
        merged = dict(raw[mode])
        scopes = [merged, raw["theme"], palette]
        for var, value in merged.items():
            resolved = _resolve(value, scopes)
            if resolved is None:
                if "var(" in value:
                    out["skipped"][mode][var] = f"{value} (unresolved)"
                continue
            m = HSL_CHANNELS_RE.match(resolved)
            if m:
                h, s, l, a = m.groups()
                resolved = f"hsl({h} {s}% {l}%" + (f" / {a})" if a else ")")
                if not any("HSL channels" in n for n in notes):
                    notes.append("bare HSL channels (shadcn Tailwind v3 format) read as hsl()")
            try:
                parse_color(resolved)
            except ValueError:
                if _looks_like_color(value):
                    out["skipped"][mode][var] = f"{value} (not a color this script reads)"
                continue
            out[mode][var] = resolved
    return out


def _looks_like_color(value: str) -> bool:
    v = value.strip().lower()
    return bool(
        re.match(r"^(#|rgb|hsl|hwb|lab|lch|oklab|oklch|color\(|color-mix|light-dark|var\()", v)
        or v in NAMED_COLORS
    )


# Tokens drawn straight on the page background (links, errors, hint text).
ON_BACKGROUND_TOKENS = ["foreground", "muted-foreground", "primary", "destructive"]
# Non-text tokens: reported, but not judged with the text lookup.
NON_TEXT_TOKENS = ["border", "input", "ring"]
# Of those, the ones that can be the only visual cue of a control (an input's
# outline, a focus ring): their ratio is shown against WCAG 1.4.11's 3:1.
UI_CUE_TOKENS = ["input", "ring"]
# Surfaces muted text is commonly placed on besides the page background.
MUTED_SURFACES = ["card", "popover", "secondary", "accent"]


def tailwind_pairs(tokens: Dict[str, str], bg_token: str) -> List[Tuple[str, str]]:
    """(fg, bg) token pairs to audit in one mode.

    1. ON_BACKGROUND_TOKENS and NON_TEXT_TOKENS on bg_token.
    2. Every X-foreground on X (shadcn's surface convention: primary-foreground
       on primary, muted-foreground on muted, sidebar-foreground on sidebar...).
    3. muted-foreground on the other surfaces it is commonly placed on
       (card, popover, secondary, accent), when they differ from bg_token.
    """
    pairs = [(fg, bg_token) for fg in ON_BACKGROUND_TOKENS + NON_TEXT_TOKENS if fg in tokens]
    for name in tokens:
        surface = name[: -len("-foreground")] if name.endswith("-foreground") else None
        if surface and surface in tokens and (name, surface) not in pairs:
            pairs.append((name, surface))
    if "muted-foreground" in tokens:
        seen = {tokens[bg].strip() for fg, bg in pairs if fg == "muted-foreground"}
        for surface in MUTED_SURFACES:
            if surface in tokens and tokens[surface].strip() not in seen:
                seen.add(tokens[surface].strip())
                pairs.append(("muted-foreground", surface))
    return pairs


def audit_tailwind(
    css_path: str, bg_token: str = "background", suggest: bool = False
) -> Dict[str, Any]:
    """Audit a theme: every pair from tailwind_pairs(), in each mode present.

    A translucent surface (e.g. dark `--muted: oklch(1 0 0 / 5%)`) is blended
    over that mode's page background, not over white.
    """
    ex = extract_tailwind_tokens(css_path)
    audit: Dict[str, Any] = {"notes": list(ex["notes"]), "skipped": ex["skipped"]}
    modes = ["light", "dark"] if ex["has_dark"] else ["light"]
    if not ex["has_dark"]:
        audit["notes"].append(
            "no dark tokens found (.dark, [data-theme=dark] or prefers-color-scheme: dark): dark mode not audited"
        )
    for mode in modes:
        tokens = ex[mode]
        if bg_token not in tokens:
            names = ", ".join(sorted(tokens)) or "none"
            audit[mode] = [{
                "error": f"--{bg_token} not found in {mode}; color tokens read: {names}. "
                "Pick the page background with --bg-token, other pairs with --batch"
            }]
            continue
        page_rgb, page_alpha = parse_color(tokens[bg_token])
        if page_alpha < 1.0:
            page_rgb = composite(page_rgb, page_alpha, (255, 255, 255))
        rows = []
        for fg_name, bg_name in tailwind_pairs(tokens, bg_token):
            try:
                r = evaluate(tokens[fg_name], tokens[bg_name], under=page_rgb)
                r["name"] = f"{fg_name} on {bg_name}"
                if fg_name in NON_TEXT_TOKENS:
                    r["non_text"] = True
                    r["wcag2_aa"] = None
                    r["apca_bronze"] = None
                    if fg_name in UI_CUE_TOKENS:
                        ok = r["wcag2_ratio"] >= 3.0
                        r["verdict"] = (
                            "non-text: meets 3:1" if ok else
                            "non-text: below 3:1 (fails 1.4.11 only if it is the control's only cue)"
                        )
                    else:
                        r["verdict"] = "non-text (decorative, not judged)"
                rows.append(r)
            except Exception as e:
                rows.append({"name": f"{fg_name} on {bg_name}", "error": str(e)})
        audit[mode] = rows
        if suggest:
            audit.setdefault("suggestions", {})[mode] = _suggest_for_tokens(
                tokens, [r for r in rows if "error" not in r and not r.get("non_text")],
                page_rgb)
    return audit


def _suggest_for_tokens(
    tokens: Dict[str, str], rows: List[Dict[str, Any]], page_rgb: Tuple[int, int, int]
) -> List[Dict[str, Any]]:
    """One suggestion per text token that fails on any surface it was measured on.

    Assumes normal-size text (WCAG 4.5:1). Role: body for `foreground`, content
    (Lc 60) for the rest. The suggested value is checked on every surface of
    that token; the most demanding surface decides it.
    """
    by_fg: Dict[str, List[str]] = {}
    for r in rows:
        fg, bg = r["name"].split(" on ", 1)
        by_fg.setdefault(fg, []).append(bg)
    out = []
    for fg, surfaces in by_fg.items():
        role = "body" if fg == "foreground" else "content"
        tries = [suggest_color(tokens[fg], tokens[bg], role=role, under=page_rgb)
                 for bg in surfaces]
        failing = [(bg, t) for bg, t in zip(surfaces, tries) if not t["already_meets"]]
        if not failing:
            continue
        found = [t for _, t in failing if t["found"]]
        best = None
        for cand in sorted(found, key=lambda t: -abs(
                srgb_to_oklch(parse_color(t["oklch"])[0])[0]
                - srgb_to_oklch(parse_color(tokens[fg])[0])[0])):
            if all(suggest_color(cand["oklch"], tokens[bg], role=role, under=page_rgb)
                   ["already_meets"] for bg in surfaces):
                best = cand
                break
        out.append({
            "token": fg,
            "failing_on": [bg for bg, _ in failing],
            "suggestion": best,
            "target": failing[0][1]["target"],
        })
    return out


def evaluate_with_tokens(
    pairs: List[Dict[str, str]], css_path: str, bg_token: str, matrix: bool = False
) -> Dict[str, Any]:
    """Batch where fg/bg may name theme tokens (`--text-muted` or `var(--text-muted)`).

    Each pair is measured in every mode the file defines. A translucent bg is
    blended over that mode's `--<bg_token>`, not over white.
    """
    ex = extract_tailwind_tokens(css_path)
    out: Dict[str, Any] = {"notes": list(ex["notes"]), "skipped": ex["skipped"]}
    modes = ["light", "dark"] if ex["has_dark"] else ["light"]

    def look(v: str, tokens: Dict[str, str]) -> str:
        m = re.match(r"^\s*(?:var\(\s*)?--([A-Za-z0-9_-]+)\s*\)?\s*$", v)
        if not m:
            return v
        if m.group(1) not in tokens:
            raise ValueError(f"token --{m.group(1)} not found")
        return tokens[m.group(1)]

    for mode in modes:
        tokens = ex[mode]
        under = (255, 255, 255)
        if bg_token in tokens:
            under, a = parse_color(tokens[bg_token])
            if a < 1.0:
                under = composite(under, a, (255, 255, 255))
        rows = []
        for pair in pairs:
            try:
                r = evaluate(look(pair["fg"], tokens), look(pair["bg"], tokens),
                             matrix=matrix, under=under)
                r["name"] = pair.get("name") or f"{pair['fg']} on {pair['bg']}"
                rows.append(r)
            except Exception as e:
                rows.append({"name": pair.get("name", ""), "error": str(e)})
        out[mode] = rows
    return out


# ============================================================
# Output formatting
# ============================================================
def format_single(r: Dict[str, Any]) -> str:
    fg_hex = "#{:02x}{:02x}{:02x}".format(*r["composed_fg_rgb"])
    bg_hex = "#{:02x}{:02x}{:02x}".format(*r["bg_rgb"])
    lines = [
        f"Text:       {r['fg_input']}  →  {fg_hex} (alpha={r['fg_alpha']:.2f})",
        f"Background: {r['bg_input']}  →  {bg_hex}",
        f"Lc:         {r['lc']:+.1f}  ({r['polarity']})",
        f"Verdict:    {r['verdict']}",
        f"WCAG 2.x:   {r['wcag2_ratio']:.2f}:1  (AA: 4.5 text, 3 large text; UI 3:1 is WCAG 2.1+)",
        f"WCAG AA:    {_aa_text(r)}",
        f"APCA Bronze: {_bronze_text(r)}",
        "",
        "Min font size (px) per weight:",
    ]
    for w in TYPICAL_WEIGHTS:
        v = r["min_size_per_weight"].get(f"w{w}")
        cell = f"{v:g}" if isinstance(v, (int, float)) else "—"
        lines.append(f"  {w}wt: {cell}")
    if r.get("alpha_compositing_used"):
        lines.append("")
        lines.append("⚠ Alpha blended: text alpha as apca-w3 alphaBlend(); a translucent background is this script's assumption (see the measured-as hex)")
    if "size_weight_matrix" in r:
        lines.append("")
        lines.append(_format_matrix(r["size_weight_matrix"]))
    return "\n".join(lines)


def _aa_text(r: Dict[str, Any]) -> str:
    aa = r.get("wcag2_aa")
    if "size_px" in r:
        large = wcag_is_large(r["size_px"], r.get("weight", 400))
        need = "3:1, large text" if large else "4.5:1"
        return f"{aa} at {r['size_px']:g}px @ {r.get('weight', 400)} (needs {need})"
    return {"text": "pass for all text (>= 4.5:1)",
            "large only": "large text only (>= 3:1; large = 24px, or 18.66px bold)",
            "fail": "fail (< 3:1)"}.get(aa, "—")


def _bronze_text(r: Dict[str, Any]) -> str:
    lvl = r.get("apca_bronze")
    floors = {"preferred body": 90, "body": 75, "content": 60, "large": 45,
              "spot": 30, "non-text": 15}
    if lvl in (None, "none"):
        return "below Lc 15 (invisible to many readers)"
    return f"Lc {abs(r['lc']):.1f} reaches '{lvl}' (Lc {floors[lvl]}); body 75 · content 60 · large 45 · spot 30"


def _format_matrix(rows: List[Dict[str, Any]]) -> str:
    header = f"{'size':>6} | " + " | ".join(f"{w}wt" for w in TYPICAL_WEIGHTS)
    sep = "-" * len(header)
    out = [header, sep]
    for row in rows:
        cells = [f"{row[f'w{w}']:^4}" for w in TYPICAL_WEIGHTS]
        out.append(f"{row['size_px']:>5}px | " + " | ".join(cells))
    return "\n".join(out)


def format_batch_table(results: List[Dict[str, Any]]) -> str:
    if not results:
        return "(no pairs)"
    name_w = max(len(r.get("name") or "") for r in results)
    name_w = max(name_w, 4)
    header = (f"| {'Name'.ljust(name_w)} | {'Lc':>6} | {'WCAG2':>7} | {'AA':<10} "
              f"| {'Bronze':<14} | Verdict (fontLookupAPCA)")
    sep = (f"|{'-' * (name_w + 2)}|{'-' * 8}|{'-' * 9}|{'-' * 12}|{'-' * 16}|" + "-" * 40)
    rows = [header, sep]
    for r in results:
        name = (r.get("name") or "").ljust(name_w)
        if "error" in r:
            rows.append(f"| {name} | {'ERR':>6} | {'':>7} | {'':<10} | {'':<14} | {r['error']}")
            continue
        ratio = f"{r['wcag2_ratio']:.2f}:1"
        verdict = r["verdict"]
        if r.get("bg_alpha", 1.0) < 1.0:
            bg_hex = "#{:02x}{:02x}{:02x}".format(*r["bg_rgb"])
            verdict += f"  (translucent bg, measured as {bg_hex})"
        elif r.get("fg_alpha", 1.0) < 1.0:
            fg_hex = "#{:02x}{:02x}{:02x}".format(*r["composed_fg_rgb"])
            verdict += f"  (translucent fg, measured as {fg_hex})"
        aa = r.get("wcag2_aa") or "—"
        bz = r.get("apca_bronze") or "—"
        rows.append(f"| {name} | {r['lc']:+6.1f} | {ratio:>7} | {aa:<10} | {bz:<14} | {verdict}")
    return "\n".join(rows)


def format_tailwind_audit(audit: Dict[str, Any]) -> str:
    out = []
    for mode in ("light", "dark"):
        if mode not in audit:
            continue
        out.append(f"## {mode.upper()} mode")
        out.append(format_batch_table(audit[mode]))
        for sg in audit.get("suggestions", {}).get(mode, []):
            where = ", ".join(sg["failing_on"])
            if sg["suggestion"] is None:
                out.append(f"suggest: --{sg['token']}: no value with this hue meets "
                           f"{sg['target']} on {where}; change a surface instead")
            else:
                s2 = sg["suggestion"]
                out.append(f"suggest: --{sg['token']}: {s2['oklch']} ({s2['hex']}) "
                           f"meets {sg['target']} on every surface measured "
                           f"(was failing on {where})")
        out.append("")
    for mode, items in audit.get("skipped", {}).items():
        for name, why in items.items():
            out.append(f"skipped ({mode}): --{name}: {why}")
    for note in audit.get("notes", []):
        out.append(f"note: {note}")
    return "\n".join(out).rstrip() + "\n"


# ============================================================
# CLI
# ============================================================
def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description="Color contrast: WCAG 2.x ratio, APCA-W3 0.1.9 Lc, fontLookupAPCA",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("fg", nargs="?", help="Foreground (text) color")
    p.add_argument("bg", nargs="?", help="Background color")
    p.add_argument("--batch", help="Path to JSON batch file")
    p.add_argument(
        "--from-tailwind",
        help="Path to Tailwind v4 globals.css — extract :root + .dark blocks",
    )
    p.add_argument(
        "--bg-token",
        default="background",
        help="Background token name when using --from-tailwind (default: background)",
    )
    p.add_argument(
        "--reverse",
        nargs=2,
        metavar=("BG", "TARGET_LC"),
        help="Find a grey foreground that hits target |Lc| on given bg",
    )
    p.add_argument(
        "--tokens",
        metavar="CSS",
        help="Theme file whose tokens --batch / the pair may name (--x or var(--x)), "
        "measured in each mode it defines",
    )
    p.add_argument(
        "--suggest",
        action="store_true",
        help="Nearest color (hue kept, OKLCH lightness moved) that meets --target; "
        "with --from-tailwind, a suggestion under each failing text pair",
    )
    p.add_argument("--size", type=float, help="Text size in px (WCAG AA pass/fail, lookup, --suggest)")
    p.add_argument("--weight", type=int, default=400, help="Font weight (default 400)")
    p.add_argument("--role", choices=sorted(ROLE_FLOOR), help="APCA Bronze role for --suggest "
                   "(default: large for WCAG large text, else content)")
    p.add_argument("--target", default="both", choices=["both", "wcag", "apca", "lookup"],
                   help="What --suggest must meet (default both: WCAG AA + APCA Bronze)")
    p.add_argument("--change", default="fg", choices=["fg", "bg"],
                   help="Which color --suggest moves (default fg)")
    p.add_argument("--matrix", action="store_true", help="Show size×weight matrix")
    p.add_argument("--json", action="store_true", help="JSON output")
    args = p.parse_args(argv)

    if args.reverse:
        bg_str, target = args.reverse
        bg_rgb, bg_alpha = parse_color(bg_str)
        if bg_alpha < 1.0:  # same rule as a single pair: blend over white
            bg_rgb = composite(bg_rgb, bg_alpha, (255, 255, 255))
            print(
                "note: translucent background measured over white as "
                + "#{:02x}{:02x}{:02x}".format(*bg_rgb),
                file=sys.stderr,
            )
        fg = reverse_apca(bg_rgb, float(target))
        if fg is None:
            print(
                f"No grey reaches |Lc| {target} on {bg_str}; "
                f"the most any grey gets is {max_grey_lc(bg_rgb):.1f}",
                file=sys.stderr,
            )
            return 1
        lc = apca_lc(fg, bg_rgb)
        fg_hex = "#{:02x}{:02x}{:02x}".format(*fg)
        result = {
            "background": bg_str,
            "target_lc": float(target),
            "found_fg_hex": fg_hex,
            "actual_lc": lc,
        }
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"For bg {bg_str}, target |Lc|={target}: "
                f"use {fg_hex} (actual Lc {lc:+.1f})"
            )
        return 0

    if args.from_tailwind:
        audit = audit_tailwind(args.from_tailwind, bg_token=args.bg_token, suggest=args.suggest)
        if args.json:
            print(json.dumps(audit, indent=2))
        else:
            print(format_tailwind_audit(audit))
        measured = [
            r for m in ("light", "dark") for r in audit.get(m, []) if "error" not in r
        ]
        return 0 if measured else 1

    if args.tokens:
        if args.batch:
            pairs = load_batch(args.batch)
        elif args.fg and args.bg:
            pairs = [{"name": f"{args.fg} on {args.bg}", "fg": args.fg, "bg": args.bg}]
        else:
            p.error("--tokens needs <fg> <bg> or --batch")
        res = evaluate_with_tokens(pairs, args.tokens, args.bg_token, matrix=args.matrix)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(format_tailwind_audit(res))
        return 0

    if args.batch:
        pairs = load_batch(args.batch)
        results = evaluate_batch(pairs, matrix=args.matrix)
        if args.json:
            print(json.dumps(results, indent=2))
        else:
            print(format_batch_table(results))
        return 0

    if not args.fg or not args.bg:
        p.error("Provide <fg> <bg>, --batch, --from-tailwind, or --reverse")

    if args.suggest:
        kw = dict(size_px=args.size or 16.0, weight=args.weight, role=args.role,
                  target=args.target)
        sg = suggest_color(args.fg, args.bg, change=args.change, **kw)
        alt = None
        if not sg["found"]:  # the other side may still work (white text on orange)
            alt = suggest_color(args.fg, args.bg,
                                change="bg" if args.change == "fg" else "fg", **kw)
        if args.json:
            print(json.dumps({"suggestion": sg, "alternative": alt}, indent=2))
        else:
            if args.size is None:
                print("note: no --size given, assumed 16px")
            print(format_suggestion(sg))
            if alt is not None:
                print("instead: " + format_suggestion(alt))
        return 0 if sg["found"] or (alt and alt["found"]) else 1

    result = evaluate(args.fg, args.bg, matrix=args.matrix,
                      size_px=args.size, weight=args.weight)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_single(result))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as e:  # bad color / unreadable file: no traceback
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
