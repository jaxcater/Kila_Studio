"""
Official Soft Rounded-Geometric Vietnamese Typography, Callout Note Box & Watermark Engine
for `Edit-2d-animation` (FreeType/Pillow 2x Supersampled -> Cached PyCairo Surfaces).

Why FreeType + Bundled `Nunito` TTFs (`references/fonts/Nunito-*.ttf`):
  - Replaces rigid system `Segoe UI` / `Consolas` permanently across ALL future videos.
  - Delivers soft, full-bodied, warmly rounded Vietnamese typography with full native
    diacritics across exact weights (500 Medium, 600 SemiBold, 700 Bold, 800 ExtraBold, 900 Black).
  - Exact baseline alignment (`anchor="ls"`) so mixed body + larger highlighted keywords
    line up seamlessly with zero vertical jitter.
  - Built-in surface caching keeps 30fps video renders blazingly fast.
"""

import os
import math
import struct
import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from environment_engine import W, H, hex_rgb, rounded_rect, rgba_f32_to_cairo_surface

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
_REFS_DIR = os.path.abspath(os.path.join(_SCRIPTS_DIR, "..", "references"))
FONTS_DIR = os.path.join(_REFS_DIR, "fonts")
BRAND_DIR = os.path.join(_REFS_DIR, "brand")

# Default soft, full-bodied Vietnamese house font family
DEFAULT_FONT_FAMILY = "Nunito"

_FONT_CACHE = {}
_CMAP_CACHE = {}
_TEXT_SURFACE_CACHE = {}
_WATERMARK_CACHE = {}

# Last-resort ASCII/clean replacements ONLY if a character is absent from primary AND all fallback fonts
_SAFE_CHAR_FALLBACKS = {
    "\u2192": "->",   # →
    "\u2190": "<-",   # ←
    "\u2194": "<->",  # ↔
    "\u21d2": "=>",   # ⇒
    "\u21d0": "<=",   # ⇐
    "\u21d4": "<=>",  # ⇔
    "\u2191": "^",    # ↑
    "\u2193": "v",    # ↓
    "\u2713": "v",    # ✓
    "\u2714": "v",    # ✔
    "\u2717": "x",    # ✗
    "\u2718": "x",    # ✘
    "\u2715": "x",    # ✕
    "\u2022": "-",    # •
    "\u25cf": "*",    # ●
    "\u25cb": "o",    # ○
    "\u2605": "*",    # ★
    "\u2606": "*",    # ☆
    "\u2014": "-",    # —
    "\u2013": "-",    # –
    "\u2026": "...",  # …
    "\u2248": "~=",   # ≈
    "\u2260": "!=",   # ≠
    "\u2264": "<=",   # ≤
    "\u2265": ">=",   # ≥
}


def _read_ttf_codepoints(ttf_path: str) -> frozenset:
    """Parse TrueType/OpenType `cmap` subtables (format 4 & 12) in pure Python — zero external deps."""
    cached = _CMAP_CACHE.get(ttf_path)
    if cached is not None:
        return cached
    codepoints = set()
    try:
        with open(ttf_path, "rb") as f:
            data = f.read()
        num_tables = struct.unpack(">H", data[4:6])[0]
        cmap_off = None
        for i in range(num_tables):
            rec = data[12 + i * 16 : 28 + i * 16]
            if len(rec) < 16:
                break
            tag, _, off, _ = struct.unpack(">4sIII", rec)
            if tag == b"cmap":
                cmap_off = off
                break
        if cmap_off is not None and cmap_off + 4 <= len(data):
            num_sub = struct.unpack(">H", data[cmap_off + 2 : cmap_off + 4])[0]
            for i in range(num_sub):
                sub_hdr = data[cmap_off + 4 + i * 8 : cmap_off + 12 + i * 8]
                if len(sub_hdr) < 8:
                    break
                _, _, sub_rel = struct.unpack(">HHI", sub_hdr)
                sub = cmap_off + sub_rel
                if sub + 4 > len(data):
                    continue
                fmt = struct.unpack(">H", data[sub : sub + 2])[0]
                if fmt == 4 and sub + 16 <= len(data):
                    seg_count = struct.unpack(">H", data[sub + 6 : sub + 8])[0] // 2
                    end_pos = sub + 14
                    start_pos = sub + 16 + seg_count * 2
                    if start_pos + seg_count * 2 <= len(data):
                        end_codes = struct.unpack(f">{seg_count}H", data[end_pos : end_pos + seg_count * 2])
                        start_codes = struct.unpack(f">{seg_count}H", data[start_pos : start_pos + seg_count * 2])
                        for s, e in zip(start_codes, end_codes):
                            if s != 0xFFFF and e >= s:
                                codepoints.update(range(s, e + 1))
                elif fmt == 12 and sub + 16 <= len(data):
                    n_groups = struct.unpack(">I", data[sub + 12 : sub + 16])[0]
                    for g in range(n_groups):
                        g_off = sub + 16 + g * 12
                        if g_off + 12 > len(data):
                            break
                        s, e, _ = struct.unpack(">III", data[g_off : g_off + 12])
                        if e >= s and (e - s) < 65536:
                            codepoints.update(range(s, e + 1))
    except Exception:
        pass
    res = frozenset(codepoints)
    _CMAP_CACHE[ttf_path] = res
    return res


def _get_fallback_font_paths(weight: int = 700):
    """Ordered fallback system fonts covering arrows (→←↑↓↔⇒), math/Greek, checkmarks (✓✗), etc."""
    win_fonts = r"C:\Windows\Fonts"
    if int(weight) >= 700:
        names = ["segoeuib.ttf", "seguisym.ttf", "arialbd.ttf", "segoeui.ttf", "arial.ttf"]
    else:
        names = ["segoeui.ttf", "seguisym.ttf", "arial.ttf", "segoeuib.ttf", "arialbd.ttf"]
    return [os.path.join(win_fonts, n) for n in names if os.path.exists(os.path.join(win_fonts, n))]


def _resolve_font_path(family: str = DEFAULT_FONT_FAMILY, weight: int = 700) -> str:
    """Resolve bundled static TTF path for exact weight (500..900) inside references/fonts/."""
    avail = {
        "Nunito": [500, 600, 700, 800, 900],
        "Baloo2": [500, 600, 700, 800],
        "Quicksand": [600, 700],
    }
    fam = family if family in avail else "Nunito"
    weights = avail[fam]
    nearest = min(weights, key=lambda w: abs(w - int(weight)))
    p = os.path.join(FONTS_DIR, f"{fam}-{nearest}.ttf")
    if os.path.exists(p):
        return p
    # Fallback to Nunito-700 inside bundle
    fallback = os.path.join(FONTS_DIR, "Nunito-700.ttf")
    if os.path.exists(fallback):
        return fallback
    raise FileNotFoundError(f"Bundled font not found in {FONTS_DIR}")


def get_truetype_font_by_path(path: str, size_px: float) -> ImageFont.FreeTypeFont:
    key = (path, int(round(size_px)))
    f = _FONT_CACHE.get(key)
    if f is None:
        f = ImageFont.truetype(path, max(8, int(round(size_px))))
        _FONT_CACHE[key] = f
    return f


def get_truetype_font(size_px: float, weight: int = 700, family: str = DEFAULT_FONT_FAMILY) -> ImageFont.FreeTypeFont:
    path = _resolve_font_path(family, weight)
    return get_truetype_font_by_path(path, size_px)


def _split_font_runs(text: str, size_px: float, weight: int = 700, family: str = DEFAULT_FONT_FAMILY):
    """
    Split `text` into contiguous `(substring, ImageFont)` runs so primary `Nunito` renders
    all supported Vietnamese/Latin glyphs, while any missing symbol (e.g. `→`, `←`, `✓`, `α`)
    seamlessly falls back to a system font whose `cmap` contains it — ZERO tofu `□` boxes!
    """
    if not text:
        return []
    primary_path = _resolve_font_path(family, weight)
    primary_cp = _read_ttf_codepoints(primary_path)
    fb_paths = _get_fallback_font_paths(weight)
    fb_cmaps = [(p, _read_ttf_codepoints(p)) for p in fb_paths]

    runs = []
    cur_path = primary_path
    cur_buf = []

    def _flush():
        nonlocal cur_buf
        if cur_buf:
            runs.append(("".join(cur_buf), get_truetype_font_by_path(cur_path, size_px)))
            cur_buf = []

    for ch in text:
        cp = ord(ch)
        chosen_path = None
        chosen_str = ch

        if cp < 32 or cp == 0xFE0F or cp == 0xFE0E:
            # Skip control/variation selectors that some fonts render as empty boxes
            continue

        if (not primary_cp) or (cp in primary_cp) or ch.isspace():
            chosen_path = primary_path
        else:
            for fp, fcp in fb_cmaps:
                if cp in fcp:
                    chosen_path = fp
                    break
            if chosen_path is None:
                # Last-resort ASCII safe substitution so a □ tofu box NEVER appears
                rep = _SAFE_CHAR_FALLBACKS.get(ch)
                if rep is not None:
                    chosen_str = rep
                    chosen_path = primary_path
                else:
                    # Drop unrenderable emoji/private-use glyph cleanly instead of drawing □
                    continue

        if chosen_path != cur_path:
            _flush()
            cur_path = chosen_path
        cur_buf.append(chosen_str)

    _flush()
    return runs


def measure_ft_text(text: str, size: float, weight: int = 700, family: str = DEFAULT_FONT_FAMILY):
    """Return `(advance_w, ascent, descent)` in logical 1x pixels across all fallback font runs."""
    ss = 2
    primary_font = get_truetype_font(size * ss, weight=weight, family=family)
    ascent, descent = primary_font.getmetrics()
    runs = _split_font_runs(text, size * ss, weight=weight, family=family)
    if not runs:
        return 0.0, float(ascent) / ss, float(descent) / ss
    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    adv = sum(dummy.textlength(sub, font=fnt) for sub, fnt in runs) / ss
    return float(adv), float(ascent) / ss, float(descent) / ss


def _render_cached_text_surface(
    text: str,
    size: float,
    weight: int,
    color_hex: str,
    family: str = DEFAULT_FONT_FAMILY,
    shadow_alpha: float = 0.64,
    shadow_dx: float = 2.0,
    shadow_dy: float = 2.8,
    shadow_blur: float = 3.2,
    stroke_width: float = 0.0,
    stroke_hex: str = "#0B0E14",
):
    """
    Render crisp 2x-supersampled FreeType text with automatic per-glyph cmap fallback
    (eliminating □ missing-glyph tofu boxes) and soft Gaussian drop shadow into a
    cached premultiplied Cairo ImageSurface, returning `(surf, backing_buf, ox, oy, adv_w)`.
    """
    key = (
        text, round(size, 1), int(weight), color_hex, family,
        round(shadow_alpha, 2), round(shadow_dx, 1), round(shadow_dy, 1),
        round(shadow_blur, 1), round(stroke_width, 1), stroke_hex,
    )
    cached = _TEXT_SURFACE_CACHE.get(key)
    if cached is not None:
        return cached

    ss = 2
    runs = _split_font_runs(text, size * ss, weight=weight, family=family)
    if not runs:
        runs = [(text or " ", get_truetype_font(size * ss, weight=weight, family=family))]

    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    sw_ss = int(round(stroke_width * ss))

    # Measure combined bounding box across all font runs along shared baseline y=0
    cur_x = 0.0
    min_l, min_t, max_r, max_b = 0.0, -size * ss, 0.0, size * ss * 0.35
    placed = []
    for sub, fnt in runs:
        adv_sub = dummy.textlength(sub, font=fnt)
        l, t, r, b = dummy.textbbox((cur_x, 0), sub, font=fnt, anchor="ls", stroke_width=sw_ss)
        min_l = min(min_l, l)
        min_t = min(min_t, t)
        max_r = max(max_r, r, cur_x + adv_sub)
        max_b = max(max_b, b)
        placed.append((cur_x, sub, fnt))
        cur_x += adv_sub
    adv_ss = cur_x

    pad = int(math.ceil((max(abs(shadow_dx), abs(shadow_dy)) + shadow_blur * 2.5 + 8) * ss))
    w_ss = max(8, int(math.ceil(max_r - min_l)) + pad * 2)
    h_ss = max(8, int(math.ceil(max_b - min_t)) + pad * 2)
    w_ss += w_ss % 2
    h_ss += h_ss % 2

    bx_ss = pad - min_l
    by_ss = pad - min_t

    canvas = Image.new("RGBA", (w_ss, h_ss), (0, 0, 0, 0))

    # 1. Soft Gaussian drop shadow pass
    if shadow_alpha > 0.01:
        sh_img = Image.new("RGBA", (w_ss, h_ss), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(sh_img)
        sh_col = (0, 0, 0, int(round(255 * min(1.0, shadow_alpha))))
        for rx, sub, fnt in placed:
            sh_draw.text(
                (bx_ss + rx + shadow_dx * ss, by_ss + shadow_dy * ss),
                sub,
                font=fnt,
                fill=sh_col,
                anchor="ls",
                stroke_width=sw_ss,
                stroke_fill=sh_col,
            )
        if shadow_blur > 0.2:
            sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=shadow_blur * ss))
        canvas = Image.alpha_composite(canvas, sh_img)

    # 2. Main crisp text pass
    fg_img = Image.new("RGBA", (w_ss, h_ss), (0, 0, 0, 0))
    fg_draw = ImageDraw.Draw(fg_img)
    rgb = hex_rgb(color_hex)
    fill_rgba = (int(round(rgb[0] * 255)), int(round(rgb[1] * 255)), int(round(rgb[2] * 255)), 255)
    srgb = hex_rgb(stroke_hex)
    stroke_rgba = (int(round(srgb[0] * 255)), int(round(srgb[1] * 255)), int(round(srgb[2] * 255)), 255)
    for rx, sub, fnt in placed:
        fg_draw.text(
            (bx_ss + rx, by_ss),
            sub,
            font=fnt,
            fill=fill_rgba,
            anchor="ls",
            stroke_width=sw_ss,
            stroke_fill=stroke_rgba if stroke_width > 0 else None,
        )
    canvas = Image.alpha_composite(canvas, fg_img)

    # Downsample 2x -> 1x with Lanczos for silky-smooth rounded glyphs!
    final_img = canvas.resize((w_ss // 2, h_ss // 2), Image.Resampling.LANCZOS)
    arr = np.asarray(final_img, dtype=np.float32) / 255.0
    surf, buf = rgba_f32_to_cairo_surface(arr, is_premultiplied=False)

    entry = (surf, buf, bx_ss / 2.0, by_ss / 2.0, adv_ss / 2.0)
    _TEXT_SURFACE_CACHE[key] = entry
    return entry


def draw_ft_text(
    ctx: cairo.Context,
    text: str,
    x: float,
    baseline_y: float,
    size: float = 36.0,
    weight: int = 700,
    color_hex: str = "#F5F8FA",
    family: str = DEFAULT_FONT_FAMILY,
    align: str = "left",
    alpha: float = 1.0,
    shadow_alpha: float = 0.62,
    shadow_dx: float = 2.0,
    shadow_dy: float = 2.8,
    shadow_blur: float = 2.8,
    stroke_width: float = 0.0,
    stroke_hex: str = "#0B0E14",
):
    """Draw soft rounded FreeType text aligned cleanly on `(x, baseline_y)`."""
    if not text or alpha <= 0.01:
        return 0.0
    surf, _buf, ox, oy, adv_w = _render_cached_text_surface(
        text, size, weight, color_hex, family=family,
        shadow_alpha=shadow_alpha, shadow_dx=shadow_dx, shadow_dy=shadow_dy,
        shadow_blur=shadow_blur, stroke_width=stroke_width, stroke_hex=stroke_hex,
    )
    dx = x - adv_w * 0.5 if align == "center" else (x - adv_w if align == "right" else x)
    ctx.save()
    ctx.set_source_surface(surf, dx - ox, baseline_y - oy)
    ctx.paint_with_alpha(alpha)
    ctx.restore()
    return adv_w


def draw_kinetic_caption(
    ctx: cairo.Context,
    tokens,
    t: float = None,
    t_start: float = 0.0,
    word_step: float = 0.11,
    anim_dur: float = 0.20,
    base_y: float = 1030.0,
    base_size: float = 38.0,
    key_scale: float = 1.24,
    body_weight: int = 600,
    key_weight: int = 900,
    font_family: str = DEFAULT_FONT_FAMILY,
    grad_rgb=(0.04, 0.03, 0.04),
    grad_alpha: float = 0.50,
):
    """
    Official soft, full-bodied Vietnamese floating kinetic caption (Nunito 600 + Nunito 900).
    - Pass `t=None` for full-visibility static storyboard/keyframe preview.
    - Pass `t=<seconds>` during 30fps video rendering for smooth word-by-word kinetic reveal!
    - Always sits unobstructed in the lower safe strip (`y ~ 985..1080`) with zero opaque box.
    """
    lg = cairo.LinearGradient(0, H - 150, 0, H)
    lg.add_color_stop_rgba(0.00, grad_rgb[0], grad_rgb[1], grad_rgb[2], 0.0)
    lg.add_color_stop_rgba(0.55, grad_rgb[0], grad_rgb[1], grad_rgb[2], grad_alpha * 0.58)
    lg.add_color_stop_rgba(1.00, grad_rgb[0], grad_rgb[1], grad_rgb[2], grad_alpha)
    ctx.set_source(lg)
    ctx.rectangle(0, H - 150, W, 150)
    ctx.fill()

    # Split multi-word tokens cleanly if t is animated, or keep phrase tokens intact for crisp kerning
    items = []
    space_w_body, _, _ = measure_ft_text(" ", base_size, body_weight, font_family)
    total_w = 0.0

    for tok in tokens:
        phrase = tok[0]
        is_key = tok[1] if len(tok) > 1 else False
        col_hex = tok[2] if len(tok) > 2 else ("#F5B841" if is_key else "#F4F7FA")
        wt = key_weight if is_key else body_weight
        sz = base_size * (key_scale if is_key else 1.0)
        parts = phrase.split(" ") if t is not None else [phrase]
        for part in parts:
            if not part:
                continue
            adv, _, _ = measure_ft_text(part, sz, wt, font_family)
            items.append((part, is_key, col_hex, wt, sz, adv))
            total_w += adv + space_w_body * (1.12 if is_key else 1.0)

    if items:
        total_w -= space_w_body * (1.12 if items[-1][1] else 1.0)

    cur_x = (W - total_w) * 0.5
    for idx, (word, is_key, col_hex, wt, sz, adv) in enumerate(items):
        gap = space_w_body * (1.12 if is_key else 1.0)
        if t is not None:
            tw = t_start + idx * word_step
            if t < tw:
                cur_x += adv + gap
                continue
            p = min(1.0, max(0.0, (t - tw) / max(0.01, anim_dur)))
            ease = 1.0 - (1.0 - p) ** 3
            dy = (1.0 - ease) * 14.0
            sc = 0.94 + 0.06 * ease
            alpha = ease
        else:
            dy, sc, alpha = 0.0, 1.0, 1.0

        ctx.save()
        ctx.translate(cur_x + adv * 0.5, base_y + dy)
        ctx.scale(sc, sc)
        draw_ft_text(
            ctx,
            word,
            x=-adv * 0.5,
            baseline_y=0.0,
            size=sz,
            weight=wt,
            color_hex=col_hex,
            family=font_family,
            align="left",
            alpha=alpha,
            shadow_alpha=0.72,
            shadow_dx=2.0,
            shadow_dy=3.0,
            shadow_blur=3.4,
        )
        ctx.restore()
        cur_x += adv + gap


def draw_callout_note(
    ctx: cairo.Context,
    target_x: float,
    target_y: float,
    anchor_x: float,
    anchor_y: float,
    title: str,
    subtitle: str = "",
    accent_hex: str = "#8CEEFF",
    title_size: float = 26.0,
    sub_size: float = 20.0,
    font_family: str = DEFAULT_FONT_FAMILY,
    bg_rgba=(0.07, 0.10, 0.16, 0.68),
    side: str = "auto",
    alpha: float = 1.0,
):
    """
    Official Soft, Plump & Generously-Scaled Documentary Callout / Story-Beat Note Box.
    - Uses bundled `Nunito 800` (title) + `Nunito 600` (subtitle) — soft, full-bodied, ZERO rigid Consolas!
    - Auto-sizes smoothly to fit enlarged text with generous padding, subtle glowing left accent pill,
      soft frosted backdrop, and clean angled leader line + target reticle.
    """
    col = hex_rgb(accent_hex)
    t_w, t_asc, t_desc = measure_ft_text(title, title_size, weight=800, family=font_family)
    if subtitle:
        s_w, s_asc, s_desc = measure_ft_text(subtitle, sub_size, weight=600, family=font_family)
    else:
        s_w, s_asc, s_desc = 0.0, 0.0, 0.0

    pad_l = 24.0
    pad_r = 22.0
    pad_t = 14.0
    pad_b = 14.0
    line_gap = 8.0 if subtitle else 0.0

    content_w = max(t_w, s_w)
    pill_w = content_w + pad_l + pad_r
    title_h = t_asc + t_desc * 0.55
    sub_h = (s_asc + s_desc * 0.55) if subtitle else 0.0
    pill_h = pad_t + title_h + line_gap + sub_h + pad_b

    place_right = (anchor_x >= target_x) if side == "auto" else (side == "right")
    pill_x = anchor_x + 10.0 if place_right else (anchor_x - 10.0 - pill_w)
    # Clamp cleanly inside 1920px safe frame margin (40px from screen edge)
    pill_x = max(40.0, min(W - 40.0 - pill_w, pill_x))
    pill_y = anchor_y - pill_h * 0.5
    pill_y = max(36.0, min(H - 165.0 - pill_h, pill_y))

    # Recompute exact anchor point on nearest box edge
    edge_x = pill_x if place_right else (pill_x + pill_w)
    edge_y = pill_y + pill_h * 0.5

    # 1. Target reticle + smooth angled leader line
    ctx.save()
    ctx.set_source_rgba(col[0], col[1], col[2], 0.90 * alpha)
    ctx.set_line_width(2.2)
    ctx.arc(target_x, target_y, 8.5, 0, 2 * math.pi)
    ctx.stroke()
    ctx.arc(target_x, target_y, 3.2, 0, 2 * math.pi)
    ctx.fill()

    # Elbow connecting target point cleanly to box edge
    elbow_x = target_x + (edge_x - target_x) * 0.42
    ctx.new_path()
    ctx.move_to(target_x + (9.0 if edge_x >= target_x else -9.0), target_y)
    ctx.line_to(elbow_x, edge_y)
    ctx.line_to(edge_x, edge_y)
    ctx.set_source_rgba(col[0], col[1], col[2], 0.80 * alpha)
    ctx.set_line_width(2.2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()

    # 2. Soft drop shadow + frosted glass rounded pill
    rounded_rect(ctx, pill_x + 4.0, pill_y + 6.0, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.34 * alpha)
    ctx.fill()

    rounded_rect(ctx, pill_x, pill_y, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(bg_rgba[0], bg_rgba[1], bg_rgba[2], bg_rgba[3] * alpha)
    ctx.fill()

    # Soft luminous rim border
    rounded_rect(ctx, pill_x, pill_y, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(col[0], col[1], col[2], 0.72 * alpha)
    ctx.set_line_width(1.8)
    ctx.stroke()

    # Soft vertical accent bar inside left edge of pill
    rounded_rect(ctx, pill_x + 9.0, pill_y + 12.0, 5.0, pill_h - 24.0, 2.5)
    ctx.set_source_rgba(col[0], col[1], col[2], 0.95 * alpha)
    ctx.fill()
    ctx.restore()

    # 3. Soft, plump, full-bodied Nunito title & subtitle
    tx = pill_x + pad_l
    t_base_y = pill_y + pad_t + t_asc * 0.88
    draw_ft_text(
        ctx,
        title,
        x=tx,
        baseline_y=t_base_y,
        size=title_size,
        weight=800,
        color_hex=accent_hex,
        family=font_family,
        alpha=alpha,
        shadow_alpha=0.50,
        shadow_dx=1.2,
        shadow_dy=1.8,
        shadow_blur=2.0,
    )
    if subtitle:
        s_base_y = t_base_y + t_desc * 0.48 + line_gap + s_asc * 0.86
        draw_ft_text(
            ctx,
            subtitle,
            x=tx,
            baseline_y=s_base_y,
            size=sub_size,
            weight=600,
            color_hex="#F2F6FA",
            family=font_family,
            alpha=0.95 * alpha,
            shadow_alpha=0.45,
            shadow_dx=1.0,
            shadow_dy=1.5,
            shadow_blur=1.6,
        )


def draw_badge_label(
    ctx: cairo.Context,
    right_x: float,
    center_y: float,
    text: str,
    dot_hex: str = None,
    bg_hex: str = "#212B32",
    text_hex: str = "#F5F8FA",
    size: float = 17.0,
    weight: int = 700,
    font_family: str = DEFAULT_FONT_FAMILY,
    align: str = "right",
    alpha: float = 1.0,
):
    """Clean rounded pill badge (e.g., REC 00:59, year stamps) in soft full-bodied Nunito."""
    tw, asc, desc = measure_ft_text(text, size, weight=weight, family=font_family)
    dot_space = 22.0 if dot_hex else 0.0
    pad_x = 14.0
    bw = tw + dot_space + pad_x * 2
    bh = max(28.0, asc + desc + 10.0)
    bx = (right_x - bw) if align == "right" else (right_x - bw * 0.5 if align == "center" else right_x)
    by = center_y - bh * 0.5

    rounded_rect(ctx, bx, by, bw, bh, 8.0)
    ctx.set_source_rgba(*hex_rgb(bg_hex), 0.92 * alpha)
    ctx.fill()

    dot_cx = None
    if dot_hex:
        dot_cx = bx + pad_x + 5.0
        ctx.set_source_rgba(*hex_rgb(dot_hex), alpha)
        ctx.arc(dot_cx, center_y, 5.0, 0, 2 * math.pi)
        ctx.fill()

    tx = bx + pad_x + dot_space
    base_y = center_y + (asc - desc) * 0.36
    draw_ft_text(
        ctx, text, x=tx, baseline_y=base_y, size=size, weight=weight,
        color_hex=text_hex, family=font_family, alpha=alpha,
        shadow_alpha=0.35, shadow_dx=0.8, shadow_dy=1.0, shadow_blur=1.2,
    )
    return bx, by, bw, bh, dot_cx


def draw_kila_watermark(
    ctx: cairo.Context,
    corner: str = "top_right",
    target_h: float = 46.0,
    margin_x: float = 38.0,
    margin_y: float = 30.0,
    alpha: float = 0.24,
):
    """Overlay the official KÌ LẠ transparent lockup watermark small & subtle in screen space."""
    wm_path = os.path.join(BRAND_DIR, "watermark_kila_lockup.png")
    if not os.path.exists(wm_path):
        return
    cached = _WATERMARK_CACHE.get(wm_path)
    if cached is None:
        img = Image.open(wm_path).convert("RGBA")
        arr = np.asarray(img, dtype=np.float32) / 255.0
        surf, buf = rgba_f32_to_cairo_surface(arr, is_premultiplied=False)
        cached = (surf, buf, img.size[0], img.size[1])
        _WATERMARK_CACHE[wm_path] = cached
    surf, _buf, sw, sh = cached
    s = target_h / max(1.0, float(sh))
    dw, dh = sw * s, sh * s
    x = (W - dw - margin_x) if "right" in corner else margin_x
    y = (H - dh - margin_y) if "bottom" in corner else margin_y
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_surface(surf, 0, 0)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


def draw_kila_outro_card(
    ctx: cairo.Context,
    tagline: str = "BÍ ẨN  •  TÂM LÝ  •  HIỆN TƯỢNG",
    subtitle: str = "Hẹn gặp lại bạn trong tập tiếp theo",
    lockup_h: float = 176.0,
    alpha: float = 1.0,
):
    """
    MANDATORY Official KÌ LẠ Closing End Screen:
      - Pure deep black background (#000000) for maximum cinematic contrast
      - Crisp pure-white KÌ LẠ lockup watermark (watermark_kila_lockup.png, alpha=1.0) centered cleanly
      - Minimal, razor-sharp tagline & closing line underneath (ZERO bright/washed-out backdrop glow!)
    """
    ctx.save()
    ctx.identity_matrix()
    ctx.set_source_rgb(0.0, 0.0, 0.0)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    wm_path = os.path.join(BRAND_DIR, "watermark_kila_lockup.png")
    if os.path.exists(wm_path):
        cached = _WATERMARK_CACHE.get(wm_path)
        if cached is None:
            img = Image.open(wm_path).convert("RGBA")
            arr = np.asarray(img, dtype=np.float32) / 255.0
            surf, buf = rgba_f32_to_cairo_surface(arr, is_premultiplied=False)
            cached = (surf, buf, img.size[0], img.size[1])
            _WATERMARK_CACHE[wm_path] = cached
        surf, _buf, sw, sh = cached
        sc = lockup_h / max(1.0, float(sh))
        dw, dh = sw * sc, sh * sc
        ctx.save()
        ctx.translate((W - dw) * 0.5, 435.0 - dh * 0.5)
        ctx.scale(sc, sc)
        ctx.set_source_surface(surf, 0, 0)
        ctx.paint_with_alpha(alpha)
        ctx.restore()

    if tagline:
        draw_ft_text(
            ctx, tagline, x=W * 0.5, baseline_y=592.0, size=29.0, weight=700,
            color_hex="#F5C242", align="center", alpha=alpha, shadow_alpha=0.0,
        )
    if subtitle:
        draw_ft_text(
            ctx, subtitle, x=W * 0.5, baseline_y=654.0, size=25.0, weight=600,
            color_hex="#E6ECF2", align="center", alpha=0.88 * alpha, shadow_alpha=0.0,
        )
    ctx.restore()
