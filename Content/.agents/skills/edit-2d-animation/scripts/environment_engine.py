"""
Official Cinematic Multi-Pass 2D Environment & Atmospheric Compositing Engine
for `Edit-2d-animation` (PyCairo + Pillow + NumPy).

Quality Benchmark Plates (1920x1080):
  - references/environments/env_city_twilight.png
  - references/environments/env_forest_morning.png
  - references/environments/env_interior_golden_hour.png

Provides:
  1. Multi-pass surface compositing: multi-radius Gaussian screen bloom (`add_bloom`),
     fringe-free premultiplied DOF overlay (`composite_premul_over`), split-tone
     film grading with organic micro-grain (`apply_film_grade`), and cached
     NumPy->Cairo surface conversion (`rgba_f32_to_cairo_surface`) for fast 30fps
     video rendering of pre-rendered high-craft environment plates.
  2. Physically-inspired animated water reflections (`synthesize_water_reflection`).
  3. Exact 1-point architectural room perspective (`persp_ray`).
  4. High-craft painterly organic primitives (ZERO lollipop circles or rigid triangles):
     stratocumulus cloud ribbons, clean OPERATOR_CLEAR crescent moon, multi-leaf
     painterly canopies, feathery organic conifers, detailed fern fronds, craggy
     faceted mossy boulders, fenestrated Monstera leaves, volumetric sunbeams,
     drifting golden dust/pollen motes, and character limb-contrast lighting pools.
"""

import math
import random
import cairo
import numpy as np
from PIL import Image, ImageFilter

W, H = 1920, 1080

# Keeps NumPy backing buffers alive for cached cairo.ImageSurface objects created via create_for_data.
_SURFACE_BUFFER_CACHE = {}


# ------------------------------------------------------------------------------
# Color & Math Utilities
# ------------------------------------------------------------------------------

def hex_rgb(h):
    if not isinstance(h, str):
        return h
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def hex_rgba(h, a: float = 1.0):
    r, g, b = hex_rgb(h)
    return (r, g, b, a)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def lerp_rgb(c1, c2, t: float):
    c1, c2 = hex_rgb(c1), hex_rgb(c2)
    t = clamp(t)
    return (c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t)


def adjust_rgb(c, factor: float):
    r, g, b = hex_rgb(c)
    return (clamp(r * factor), clamp(g * factor), clamp(b * factor))


def persp_ray(bx: float, by: float, scale: float, vp_x: float = 960.0, vp_y: float = 500.0):
    """Project a back-wall point forward toward camera along exact 1-point perspective ray."""
    return (vp_x + (bx - vp_x) * scale, vp_y + (by - vp_y) * scale)


# ------------------------------------------------------------------------------
# Multi-Pass Cairo / NumPy / Pillow Compositing & 30fps Plate Caching
# ------------------------------------------------------------------------------

def make_surface(w: int = W, h: int = H):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    return surf, ctx


def surface_to_premul_rgba_f32(surf: cairo.ImageSurface) -> np.ndarray:
    """Extract float32 (H, W, 4) in [0, 1] premultiplied RGBA order from a Cairo ARGB32 surface."""
    w, h = surf.get_width(), surf.get_height()
    surf.flush()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((h, w, 4))
    return buf[:, :, [2, 1, 0, 3]].astype(np.float32) / 255.0


def rgba_f32_to_cairo_surface(arr_f32: np.ndarray, cache_key: str = None, is_premultiplied: bool = False):
    """
    Convert an (H, W, 3) opaque RGB or (H, W, 4) RGBA float32 [0..1] image into a
    PyCairo FORMAT_ARGB32 ImageSurface ready for fast 30fps blitting (`ctx.set_source_surface`).

    Returns `(surf, bgra_buf)`. If `cache_key` is provided, stores `(surf, bgra_buf)`
    internally so the backing NumPy buffer is never garbage-collected prematurely.
    """
    h, w, c = arr_f32.shape
    if c == 3:
        rgb_u8 = np.clip(arr_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        bgra[:, :, 0] = rgb_u8[:, :, 2]
        bgra[:, :, 1] = rgb_u8[:, :, 1]
        bgra[:, :, 2] = rgb_u8[:, :, 0]
        bgra[:, :, 3] = 255
    else:
        rgba = np.clip(arr_f32, 0.0, 1.0)
        if not is_premultiplied:
            rgb_pre = rgba[:, :, :3] * rgba[:, :, 3:4]
        else:
            rgb_pre = rgba[:, :, :3]
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        bgra[:, :, 0] = np.clip(rgb_pre[:, :, 2] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        bgra[:, :, 1] = np.clip(rgb_pre[:, :, 1] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        bgra[:, :, 2] = np.clip(rgb_pre[:, :, 0] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        bgra[:, :, 3] = np.clip(rgba[:, :, 3] * 255.0 + 0.5, 0, 255).astype(np.uint8)

    bgra = np.ascontiguousarray(bgra)
    surf = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, w, h, w * 4)
    if cache_key is not None:
        _SURFACE_BUFFER_CACHE[cache_key] = (surf, bgra)
    return surf, bgra


def clear_surface_cache():
    _SURFACE_BUFFER_CACHE.clear()


def blur_rgba_f32(arr_f32: np.ndarray, radius: float) -> np.ndarray:
    if radius <= 0.1:
        return arr_f32
    u8 = np.clip(arr_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    img = Image.fromarray(u8).filter(ImageFilter.GaussianBlur(radius=radius))
    return np.asarray(img, dtype=np.float32) / 255.0


def add_bloom(
    base_rgb: np.ndarray,
    glow_surf: cairo.ImageSurface,
    layers=((6.0, 0.48), (20.0, 0.40), (52.0, 0.30)),
    mode: str = "screen",
) -> np.ndarray:
    """Composite multi-radius atmospheric bloom from a transparent emissive Cairo surface onto base_rgb."""
    glow_pre = surface_to_premul_rgba_f32(glow_surf)[:, :, :3]
    accum = np.zeros_like(base_rgb)
    for radius, strength in layers:
        accum += blur_rgba_f32(glow_pre, radius) * strength
    if mode == "screen":
        accum_c = np.clip(accum, 0.0, 1.0)
        out = 1.0 - (1.0 - base_rgb) * (1.0 - accum_c)
        out = np.clip(out + np.maximum(0.0, accum - 0.85) * 0.45, 0.0, 1.0)
        return out
    return np.clip(base_rgb + accum, 0.0, 1.0)


def composite_premul_over(
    base_rgb: np.ndarray,
    fg_surf: cairo.ImageSurface,
    blur_radius: float = 0.0,
    opacity: float = 1.0,
) -> np.ndarray:
    """Fringe-free Porter-Duff OVER composite of a premultiplied Cairo layer (with optional DOF blur)."""
    fg = surface_to_premul_rgba_f32(fg_surf)
    if blur_radius > 0.1:
        fg = blur_rgba_f32(fg, blur_radius)
    if opacity < 1.0:
        fg = fg * opacity
    return np.clip(fg[:, :, :3] + base_rgb * (1.0 - fg[:, :, 3:4]), 0.0, 1.0)


def apply_film_grade(
    rgb: np.ndarray,
    vignette_strength: float = 0.24,
    grain_sigma: float = 0.007,
    contrast: float = 1.05,
    saturation: float = 1.07,
    warm_highlights=(1.03, 1.00, 0.96),
    cool_shadows=(0.96, 0.99, 1.03),
    seed: int = 42,
) -> np.ndarray:
    """Cinematic split-tone color grade, subtle S-curve contrast, vignette, and zero-banding organic film grain."""
    h, w, _ = rgb.shape
    out = np.clip(rgb, 0.0, 1.0).astype(np.float32)

    luma = 0.2126 * out[:, :, 0:1] + 0.7152 * out[:, :, 1:2] + 0.0722 * out[:, :, 2:3]
    hi_w = np.clip((luma - 0.35) / 0.65, 0.0, 1.0)
    lo_w = 1.0 - hi_w
    hi_tint = np.array(warm_highlights, dtype=np.float32).reshape((1, 1, 3))
    lo_tint = np.array(cool_shadows, dtype=np.float32).reshape((1, 1, 3))
    out = out * (lo_w * lo_tint + hi_w * hi_tint)

    out = np.clip((out - 0.5) * contrast + 0.5, 0.0, 1.0)
    luma2 = 0.2126 * out[:, :, 0:1] + 0.7152 * out[:, :, 1:2] + 0.0722 * out[:, :, 2:3]
    out = np.clip(luma2 + (out - luma2) * saturation, 0.0, 1.0)

    if vignette_strength > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx / w - 0.5) * 2.0
        ny = (yy / h - 0.5) * 2.0
        r2 = nx * nx * 0.85 + ny * ny * 1.05
        vig = 1.0 - vignette_strength * np.clip((r2 - 0.35) / 1.35, 0.0, 1.0) ** 1.6
        out *= vig[:, :, None]

    if grain_sigma > 0:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0, grain_sigma, size=(h, w, 1)).astype(np.float32)
        out = np.clip(out + noise, 0.0, 1.0)

    return out


def save_rgb_png(rgb_f32: np.ndarray, path: str):
    u8 = np.clip(rgb_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8).save(path, format="PNG", optimize=True)


def synthesize_water_reflection(
    sky_scene_rgb: np.ndarray,
    water_y: int,
    sun_x: float = 690.0,
    t: float = 0.0,
    near_hex: str = "#071226",
    far_hex: str = "#1C2748",
    shimmer_hex: str = "#FFCE82",
) -> np.ndarray:
    """
    Physically-inspired rippled water reflection below `water_y`.
    Pass live time `t` to animate gentle scrolling wave distortion & shimmering highlights!
    """
    out = sky_scene_rgb.copy()
    h, w, _ = out.shape
    water_h = h - water_y
    if water_h <= 0:
        return out

    ys = np.arange(water_h, dtype=np.float32)
    t_depth = ys / max(1.0, float(water_h - 1))
    src_y_base = water_y - 1.0 - ys * (0.92 + 0.14 * t_depth)
    xx = np.arange(w, dtype=np.float32)[None, :]
    yy = ys[:, None]

    amp_x = 1.6 + 10.5 * (t_depth[:, None] ** 1.25)
    ripple_x = (
        np.sin(yy * 0.34 + xx * 0.014 + t * 2.2) * 0.55
        + np.sin(yy * 0.72 - xx * 0.029 + 1.4 - t * 3.1) * 0.30
        + np.sin(yy * 1.45 + xx * 0.055 + 2.7 + t * 4.0) * 0.15
    ) * amp_x

    amp_y = 0.7 + 4.0 * (t_depth[:, None] ** 1.1)
    ripple_y = np.sin(yy * 0.52 + xx * 0.021 + t * 1.8) * amp_y

    sample_x = np.clip((xx + ripple_x).astype(np.int32), 0, w - 1)
    sample_y = np.clip((src_y_base[:, None] + ripple_y).astype(np.int32), 0, water_y - 1)

    refl = sky_scene_rgb[sample_y, sample_x]
    refl_blur = blur_rgba_f32(refl, radius=2.4)
    refl = refl * 0.55 + refl_blur * 0.45

    near_col = np.array(hex_rgb(near_hex), dtype=np.float32)
    far_col = np.array(hex_rgb(far_hex), dtype=np.float32)
    base_water = far_col[None, None, :] * (1.0 - t_depth[:, None, None]) + near_col[None, None, :] * t_depth[:, None, None]

    luma = 0.299 * refl[:, :, 0:1] + 0.587 * refl[:, :, 1:2] + 0.114 * refl[:, :, 2:3]
    refl_strength = 0.68 * (1.0 - 0.32 * t_depth[:, None, None]) + 0.30 * np.clip((luma - 0.42) * 2.2, 0.0, 1.0)
    water = base_water * (1.0 - refl_strength) + refl * refl_strength * 0.96

    crest = np.maximum(
        0.0,
        np.sin(yy * 0.48 + np.sin(xx * 0.018 + t * 1.3) * 3.5 + t * 2.0)
        * np.sin(yy * 0.19 - xx * 0.008 - t * 1.1),
    )[:, :, None]
    sun_band = np.exp(-((xx - sun_x) / 240.0) ** 2) * (1.0 - 0.55 * t_depth[:, None])
    sun_shimmer = (crest ** 3.0) * sun_band[:, :, None] * np.array(hex_rgb(shimmer_hex), dtype=np.float32) * 0.68
    light_shimmer = (crest ** 2.2) * np.clip((luma - 0.48) * 2.5, 0.0, 1.0) * refl * 0.62

    water = np.clip(water + sun_shimmer + light_shimmer, 0.0, 1.0)
    shore_fade = np.clip(ys / 10.0, 0.0, 1.0)[:, None, None]
    water = water * (0.45 + 0.55 * shore_fade)

    out[water_y:, :, :] = water
    return out


# ------------------------------------------------------------------------------
# Core Vector Shapes & Lighting Helpers
# ------------------------------------------------------------------------------

def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float):
    r = min(r, abs(w) * 0.5, abs(h) * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_soft_glow_circle(ctx: cairo.Context, cx: float, cy: float, radius: float, rgb, alpha: float = 1.0, inner_ratio: float = 0.0):
    rgb = hex_rgb(rgb)
    g = cairo.RadialGradient(cx, cy, radius * inner_ratio, cx, cy, radius)
    g.add_color_stop_rgba(0.0, rgb[0], rgb[1], rgb[2], alpha)
    g.add_color_stop_rgba(0.38, rgb[0], rgb[1], rgb[2], alpha * 0.45)
    g.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
    ctx.set_source(g)
    ctx.arc(cx, cy, radius, 0, 2 * math.pi)
    ctx.fill()


def fill_poly(ctx: cairo.Context, pts, color=None, alpha: float = 1.0):
    if not pts:
        return
    ctx.new_path()
    ctx.move_to(pts[0][0], pts[0][1])
    for px, py in pts[1:]:
        ctx.line_to(px, py)
    ctx.close_path()
    if color is not None:
        if isinstance(color, str):
            color = hex_rgb(color)
        if len(color) == 4:
            ctx.set_source_rgba(*color)
        else:
            ctx.set_source_rgba(color[0], color[1], color[2], alpha)
        ctx.fill()


def stroke_poly(ctx: cairo.Context, pts, color, lw: float = 2.0, alpha: float = 1.0, closed: bool = False):
    if not pts:
        return
    color = hex_rgb(color)
    ctx.new_path()
    ctx.move_to(pts[0][0], pts[0][1])
    for px, py in pts[1:]:
        ctx.line_to(px, py)
    if closed:
        ctx.close_path()
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    ctx.set_line_width(lw)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def draw_character_contrast_pool(
    ctx: cairo.Context,
    cx: float,
    foot_y: float,
    radius_x: float = 210.0,
    radius_y: float = 250.0,
    col_hex: str = "#FFE5A8",
    alpha: float = 0.34,
):
    """
    Carve a subtle atmospheric light pool / doorway glow / spotlight directly behind
    a canonical 2D character in moody night, twilight, or forest scenes so solid-black
    stick arms, legs, and oval hands/feet ALWAYS remain 100% sharp and readable!
    """
    rgb = hex_rgb(col_hex)
    ctx.save()
    ctx.translate(cx, foot_y - radius_y * 0.45)
    ctx.scale(1.0, radius_y / max(1.0, radius_x))
    g = cairo.RadialGradient(0, 0, radius_x * 0.08, 0, 0, radius_x)
    g.add_color_stop_rgba(0.00, rgb[0], rgb[1], rgb[2], alpha)
    g.add_color_stop_rgba(0.55, rgb[0], rgb[1], rgb[2], alpha * 0.42)
    g.add_color_stop_rgba(1.00, rgb[0], rgb[1], rgb[2], 0.0)
    ctx.set_source(g)
    ctx.arc(0, 0, radius_x, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


# ------------------------------------------------------------------------------
# Painterly Sky, Nature & Botanical Primitives (ZERO Geometric Lollipops!)
# ------------------------------------------------------------------------------

def draw_painterly_cloud_ribbon(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    width: float,
    height: float,
    top_rgb,
    bot_rgb,
    rim_rgb,
    alpha: float = 0.78,
    rng: random.Random = None,
):
    """Sculpted stratocumulus cloud ribbon. Best rendered to a separate surface & blurred ~4-6px."""
    top_rgb, bot_rgb, rim_rgb = hex_rgb(top_rgb), hex_rgb(bot_rgb), hex_rgb(rim_rgb)
    x0, x1 = cx - width * 0.5, cx + width * 0.5
    steps = 11
    top_pts, bot_pts = [], []
    for i in range(steps + 1):
        u = i / steps
        px = lerp(x0, x1, u)
        env = math.sin(u * math.pi) ** 0.72
        jitter = rng.uniform(-0.3, 0.3) if rng else 0.0
        billow = 0.55 + 0.28 * math.sin(u * math.pi * 4.0 + jitter) + 0.17 * math.cos(u * math.pi * 7.0)
        top_pts.append((px, cy - height * env * max(0.25, billow)))
    for i in range(steps, -1, -1):
        u = i / steps
        px = lerp(x0, x1, u)
        env = math.sin(u * math.pi) ** 0.55
        bot_pts.append((px, cy + height * 0.14 * env + math.sin(u * math.pi * 3.0) * 3.0))

    ctx.new_path()
    ctx.move_to(*top_pts[0])
    for i in range(len(top_pts) - 1):
        p0, p1 = top_pts[i], top_pts[i + 1]
        mx = (p0[0] + p1[0]) * 0.5
        my = min(p0[1], p1[1]) - height * 0.08 * math.sin((i + 0.5) / steps * math.pi)
        ctx.curve_to(lerp(p0[0], mx, 0.65), p0[1], lerp(mx, p1[0], 0.35), my, p1[0], p1[1])
    for p in bot_pts:
        ctx.line_to(*p)
    ctx.close_path()

    g = cairo.LinearGradient(cx, cy - height * 1.15, cx, cy + height * 0.22)
    g.add_color_stop_rgba(0.00, top_rgb[0], top_rgb[1], top_rgb[2], alpha * 0.92)
    g.add_color_stop_rgba(0.68, bot_rgb[0], bot_rgb[1], bot_rgb[2], alpha * 0.96)
    g.add_color_stop_rgba(0.92, rim_rgb[0], rim_rgb[1], rim_rgb[2], alpha)
    g.add_color_stop_rgba(1.00, rim_rgb[0], rim_rgb[1], rim_rgb[2], alpha * 0.45)
    ctx.set_source(g)
    ctx.fill()


def draw_clean_crescent_moon(ctx: cairo.Context, gctx: cairo.Context, mx: float, my: float, mr: float = 30.0):
    """Crisp artifact-free crescent moon using OPERATOR_CLEAR on a local scratch patch + bloom halo."""
    if gctx is not None:
        draw_soft_glow_circle(gctx, mx, my, mr * 4.3, hex_rgb("#CFE3FF"), 0.22)
        draw_soft_glow_circle(gctx, mx, my, mr * 1.55, hex_rgb("#FFF8DE"), 0.50)

    sz = int(mr * 4) + 8
    moon_surf, mctx = make_surface(sz, sz)
    mcx = mcy = sz * 0.5
    mctx.set_source_rgb(*hex_rgb("#FFF8DF"))
    mctx.arc(mcx, mcy, mr, 0, 2 * math.pi)
    mctx.fill()
    mctx.set_operator(cairo.OPERATOR_CLEAR)
    mctx.arc(mcx - mr * 0.38, mcy - mr * 0.22, mr * 0.94, 0, 2 * math.pi)
    mctx.fill()
    mctx.set_operator(cairo.OPERATOR_DEST_OVER)
    mctx.set_source_rgba(*hex_rgb("#88A3D8"), 0.14)
    mctx.arc(mcx, mcy, mr * 0.98, 0, 2 * math.pi)
    mctx.fill()
    ctx.set_source_surface(moon_surf, mx - mcx, my - mcy)
    ctx.paint()


def draw_pine_silhouette(ctx: cairo.Context, x: float, base_y: float, height: float, width: float, col, alpha: float, rng: random.Random):
    """Feathery irregular conifer/pine tree with drooping natural boughs (ZERO rigid triangles!)."""
    col = hex_rgb(col)
    ctx.save()
    tw = max(3.0, width * 0.085)
    fill_poly(ctx, [
        (x - tw * 0.9, base_y + 10), (x - tw * 0.25, base_y - height * 0.85),
        (x + tw * 0.25, base_y - height * 0.85), (x + tw * 0.9, base_y + 10),
    ], col, alpha)
    n_tiers = int(height / 22) + 6
    for i in range(n_tiers):
        u = i / max(1, n_tiers - 1)
        ty = base_y - height + u * height * 0.80
        tier_w = width * (0.12 + 0.88 * (u ** 0.78)) * rng.uniform(0.82, 1.18)
        droop = 10.0 + u * 24.0
        for side in (-1, 1):
            sw = tier_w * 0.52 * rng.uniform(0.82, 1.15)
            ctx.new_path()
            ctx.move_to(x, ty - 6)
            ctx.curve_to(x + side * sw * 0.42, ty + droop * 0.2, x + side * sw * 0.85, ty + droop * 0.85, x + side * sw, ty + droop * rng.uniform(0.75, 1.15))
            ctx.curve_to(x + side * sw * 0.65, ty + droop * 1.15, x + side * sw * 0.28, ty + droop * 0.95, x, ty + droop * 0.55)
            ctx.close_path()
            ctx.set_source_rgba(col[0], col[1], col[2], alpha)
            ctx.fill()
    ctx.restore()


def draw_painterly_foliage_bough(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    shadow_col,
    mid_col,
    lit_col,
    rng: random.Random,
    sun_dir=(-0.65, -0.75),
):
    """Organic multi-tone canopy built from angled overlapping almond-leaf strokes (ZERO circle lollipops!)."""
    shadow_col, mid_col, lit_col = hex_rgb(shadow_col), hex_rgb(mid_col), hex_rgb(lit_col)

    def _leaf_pass(n_leaves, scale_r, col, bx, by, a_lo, a_hi, sun_only=False):
        for _ in range(n_leaves):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.random() ** 0.62
            nx, ny = math.cos(ang) * dist, math.sin(ang) * dist
            if sun_only and (nx * sun_dir[0] + ny * sun_dir[1]) < -0.10:
                continue
            px, py = cx + nx * rx + bx, cy + ny * ry + by
            l_len = rng.uniform(14.0, 30.0) * scale_r
            l_wid = l_len * rng.uniform(0.36, 0.54)
            rot = math.atan2(ny, nx) + rng.uniform(-0.75, 0.75)
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(rot)
            ctx.new_path()
            ctx.move_to(-l_len * 0.55, 0)
            ctx.curve_to(-l_len * 0.15, -l_wid, l_len * 0.25, -l_wid * 0.85, l_len * 0.60, 0)
            ctx.curve_to(l_len * 0.25, l_wid * 0.85, -l_len * 0.15, l_wid, -l_len * 0.55, 0)
            ctx.close_path()
            cv = adjust_rgb(col, rng.uniform(0.92, 1.09))
            ctx.set_source_rgba(cv[0], cv[1], cv[2], rng.uniform(a_lo, a_hi))
            ctx.fill()
            ctx.restore()

    sc = clamp(min(rx, ry) / 85.0, 0.55, 1.55)
    _leaf_pass(int(68 * sc), sc * 1.15, shadow_col, -sun_dir[0] * 14, -sun_dir[1] * 14, 0.85, 0.98)
    _leaf_pass(int(76 * sc), sc * 0.98, mid_col, 0, 0, 0.82, 0.96)
    _leaf_pass(int(58 * sc), sc * 0.82, lit_col, sun_dir[0] * 14, sun_dir[1] * 14, 0.65, 0.94, sun_only=True)


def draw_fern(ctx: cairo.Context, ox: float, oy: float, length: float, angle_deg: float, droop: float, col_base, col_tip):
    """Botanical fern frond with curving central rachis and paired tapered leaflets."""
    col_base, col_tip = hex_rgb(col_base), hex_rgb(col_tip)
    ang = math.radians(angle_deg)
    steps = 16
    pts = [(ox + math.cos(ang) * length * (i / steps), oy + math.sin(ang) * length * (i / steps) + droop * ((i / steps) ** 1.9)) for i in range(steps + 1)]
    stroke_poly(ctx, pts, adjust_rgb(col_base, 0.85), lw=max(1.5, length * 0.018), alpha=0.95)
    for i in range(1, steps):
        u = i / steps
        px, py = pts[i]
        tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        tlen = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tlen, tx / tlen
        leaf_len = length * 0.23 * math.sin(u * math.pi * 0.92) * (1.05 - 0.35 * u)
        leaf_w = max(2.0, leaf_len * 0.24)
        lcol = lerp_rgb(col_base, col_tip, u)
        for side in (-1, 1):
            ex = px + (nx * side * 0.88 + (tx / tlen) * 0.38) * leaf_len
            ey = py + (ny * side * 0.88 + (ty / tlen) * 0.38) * leaf_len
            mx, my = (px + ex) * 0.5, (py + ey) * 0.5
            ctx.new_path()
            ctx.move_to(px, py)
            ctx.curve_to(mx - ny * side * leaf_w, my + nx * side * leaf_w, ex, ey, ex, ey)
            ctx.curve_to(mx + ny * side * leaf_w, my - nx * side * leaf_w, px, py, px, py)
            ctx.close_path()
            ctx.set_source_rgba(lcol[0], lcol[1], lcol[2], 0.94)
            ctx.fill()


def draw_craggy_moss_boulder(ctx: cairo.Context, cx: float, cy: float, rx: float, ry: float, rng: random.Random):
    """Faceted granite boulder with angular shadow planes and irregular sunlit moss cushions."""
    ctx.save()
    ctx.translate(cx + rx * 0.16, cy + ry * 0.56)
    ctx.scale(rx * 1.15, ry * 0.42)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.03, 0.09, 0.08, 0.48)
    ctx.fill()

    j = lambda k: rng.uniform(-k, k)
    pts = [
        (cx - rx * (0.98 + j(0.08)), cy + ry * (0.36 + j(0.08))),
        (cx - rx * (0.86 + j(0.10)), cy - ry * (0.28 + j(0.12))),
        (cx - rx * (0.42 + j(0.10)), cy - ry * (0.84 + j(0.12))),
        (cx + rx * (0.14 + j(0.12)), cy - ry * (0.92 + j(0.10))),
        (cx + rx * (0.68 + j(0.10)), cy - ry * (0.58 + j(0.12))),
        (cx + rx * (1.02 + j(0.08)), cy + ry * (0.04 + j(0.10))),
        (cx + rx * (0.88 + j(0.08)), cy + ry * (0.54 + j(0.08))),
        (cx + rx * (0.15 + j(0.10)), cy + ry * (0.68 + j(0.06))),
        (cx - rx * (0.58 + j(0.10)), cy + ry * (0.62 + j(0.08))),
    ]

    def trace_rock():
        ctx.new_path()
        ctx.move_to(*pts[0])
        for i in range(len(pts)):
            p0, p1 = pts[i], pts[(i + 1) % len(pts)]
            mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            ctx.curve_to(lerp(p0[0], mx, 0.7), lerp(p0[1], my, 0.7), lerp(mx, p1[0], 0.3), lerp(my, p1[1], 0.3), p1[0], p1[1])
        ctx.close_path()

    rg = cairo.LinearGradient(cx - rx * 0.7, cy - ry, cx + rx * 0.8, cy + ry * 0.7)
    rg.add_color_stop_rgb(0.0, *hex_rgb("#7C8F87"))
    rg.add_color_stop_rgb(0.45, *hex_rgb("#4A5D58"))
    rg.add_color_stop_rgb(1.0, *hex_rgb("#213230"))
    trace_rock()
    ctx.set_source(rg)
    ctx.fill()

    ctx.save()
    trace_rock()
    ctx.clip()
    fill_poly(ctx, [(cx + rx * 0.05, cy - ry * 0.15), (cx + rx * 1.2, cy - ry * 0.65), (cx + rx * 1.2, cy + ry * 0.9), (cx - rx * 0.3, cy + ry * 0.9)], hex_rgb("#1E2E2D"), alpha=0.45)
    for _ in range(18):
        mx = cx + rng.uniform(-rx * 0.75, rx * 0.55)
        my = cy - ry * rng.uniform(0.15, 0.88)
        mr = rng.uniform(rx * 0.12, rx * 0.28)
        t_sun = clamp(0.6 - (mx - cx) / max(1, rx) * 0.5 - (my - cy) / max(1, ry) * 0.4)
        mc = lerp_rgb("#356A3C", "#AED660", t_sun)
        ctx.save()
        ctx.translate(mx, my)
        ctx.scale(1.25, 0.72)
        ctx.arc(0, 0, mr, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(mc[0], mc[1], mc[2], 0.88)
        ctx.fill()
    ctx.restore()


def draw_monstera_leaf(ctx: cairo.Context, lx: float, ly: float, rot: float, rx: float, ry: float, dark_hex: str = "#285B3A", lit_hex: str = "#76AF5E"):
    """Authentic fenestrated Monstera deliciosa leaf with carved side splits & central ribs."""
    ctx.save()
    ctx.translate(lx, ly)
    ctx.rotate(rot)
    lg = cairo.LinearGradient(-rx, -ry, rx, ry)
    lg.add_color_stop_rgb(0.0, *hex_rgb(lit_hex))
    lg.add_color_stop_rgb(1.0, *hex_rgb(dark_hex))
    ctx.new_path()
    ctx.move_to(0, -ry)
    ctx.curve_to(rx * 0.55, -ry * 0.90, rx * 0.96, -ry * 0.62, rx * 0.98, -ry * 0.36)
    ctx.line_to(rx * 0.36, -ry * 0.24)
    ctx.line_to(rx * 1.02, -ry * 0.14)
    ctx.curve_to(rx * 1.08, ry * 0.04, rx * 1.02, ry * 0.22, rx * 0.92, ry * 0.34)
    ctx.line_to(rx * 0.32, ry * 0.24)
    ctx.line_to(rx * 0.84, ry * 0.46)
    ctx.curve_to(rx * 0.72, ry * 0.76, rx * 0.34, ry * 0.94, 0, ry * 0.76)
    ctx.curve_to(-rx * 0.34, ry * 0.94, -rx * 0.72, ry * 0.76, -rx * 0.84, ry * 0.46)
    ctx.line_to(-rx * 0.32, ry * 0.24)
    ctx.line_to(-rx * 0.92, ry * 0.34)
    ctx.curve_to(-rx * 1.02, ry * 0.22, -rx * 1.08, ry * 0.04, -rx * 1.02, -ry * 0.14)
    ctx.line_to(-rx * 0.36, -ry * 0.24)
    ctx.line_to(-rx * 0.98, -ry * 0.36)
    ctx.curve_to(-rx * 0.96, -ry * 0.62, -rx * 0.55, -ry * 0.90, 0, -ry)
    ctx.close_path()
    ctx.set_source(lg)
    ctx.fill()

    ctx.set_source_rgba(*hex_rgb("#B8DF8E"), 0.50)
    ctx.set_line_width(1.8)
    ctx.move_to(0, -ry * 0.84)
    ctx.line_to(0, ry * 0.74)
    for vy, vx in [(-0.48, 0.62), (0.04, 0.74), (0.50, 0.56)]:
        ctx.move_to(0, ry * vy)
        ctx.line_to(rx * vx, ry * (vy - 0.10))
        ctx.move_to(0, ry * vy)
        ctx.line_to(-rx * vx, ry * (vy - 0.10))
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# Live 30fps Animated Atmospheric Overlays (God-Rays & Floating Motes)
# ------------------------------------------------------------------------------

def draw_animated_god_rays(
    ctx: cairo.Context,
    t: float = 0.0,
    rays=None,
    slope: float = 470.0,
    col_top: str = "#FFF6C9",
    col_mid: str = "#F5E29B",
):
    """Smoothly swaying diagonal volumetric light shafts for 30fps living atmospheres."""
    if rays is None:
        rays = [(380, 0, 145, 340, 0.14), (560, 0, 195, 440, 0.18), (820, 0, 165, 390, 0.15), (1050, 0, 130, 300, 0.11)]
    ct, cm = hex_rgb(col_top), hex_rgb(col_mid)
    for i, (rx, ry, top_w, bot_w, op) in enumerate(rays):
        sway = math.sin(t * 0.55 + i * 1.4) * 26.0
        pulse = 0.88 + 0.12 * math.sin(t * 0.85 + i * 0.9)
        rg = cairo.LinearGradient(rx + sway * 0.4, ry, rx + slope + sway, H)
        rg.add_color_stop_rgba(0.00, ct[0], ct[1], ct[2], op * 1.15 * pulse)
        rg.add_color_stop_rgba(0.55, cm[0], cm[1], cm[2], op * 0.68 * pulse)
        rg.add_color_stop_rgba(1.00, cm[0], cm[1], cm[2], 0.0)
        ctx.new_path()
        ctx.move_to(rx - top_w * 0.5 + sway * 0.4, ry)
        ctx.line_to(rx + top_w * 0.5 + sway * 0.4, ry)
        ctx.line_to(rx + slope + bot_w * 0.5 + sway, H)
        ctx.line_to(rx + slope - bot_w * 0.5 + sway, H)
        ctx.close_path()
        ctx.set_source(rg)
        ctx.fill()


def draw_animated_dust_motes(
    ctx: cairo.Context,
    t: float = 0.0,
    count: int = 55,
    x_range=(280, 1640),
    y_range=(120, 960),
    col_hex: str = "#FFF5C2",
    seed: int = 777,
):
    """Silky-smooth floating dust/pollen/firefly particles drifting continuously at 30fps."""
    rng = random.Random(seed)
    rgb = hex_rgb(col_hex)
    for i in range(count):
        bx = rng.uniform(*x_range)
        by = rng.uniform(*y_range)
        rad = rng.uniform(1.4, 3.6)
        spd = rng.uniform(0.35, 0.85)
        phase = rng.uniform(0, 2 * math.pi)
        mx = bx + math.sin(t * spd + phase) * 28.0 + t * rng.uniform(-6.0, 9.0)
        my = by + math.cos(t * spd * 0.8 + phase) * 18.0 - (t * rng.uniform(4.0, 12.0))
        # Wrap cleanly within range
        mx = x_range[0] + (mx - x_range[0]) % max(1.0, x_range[1] - x_range[0])
        my = y_range[0] + (my - y_range[0]) % max(1.0, y_range[1] - y_range[0])
        twinkle = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 2.1 + phase))
        a = rng.uniform(0.35, 0.85) * twinkle
        draw_soft_glow_circle(ctx, mx, my, rad * 3.8, rgb, a * 0.45)
        ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], a)
        ctx.arc(mx, my, rad, 0, 2 * math.pi)
        ctx.fill()


# ------------------------------------------------------------------------------
# Mandatory Cinematic Video Fade-In & Fade-Out Overlay (Synced to Audio & Voice)
# ------------------------------------------------------------------------------

def compute_video_fade_alpha(
    t: float,
    total_dur: float,
    fade_in_sec: float = 2.5,
    fade_out_sec: float = 3.0,
) -> float:
    """
    Compute smooth black-veil opacity in [0.0, 1.0] for mandatory video Fade-In / Fade-Out:
      - During [0, fade_in_sec]: fades smoothly from 1.0 (pure black) -> 0.0 (100% clear)
        using a silky cosine-squared curve; voiceover starts right when t == fade_in_sec!
      - During [fade_in_sec, total_dur - fade_out_sec]: 0.0 (100% crystal clear).
      - During [total_dur - fade_out_sec, total_dur]: fades smoothly from 0.0 -> 1.0 (pure black)
        synchronized with the background audio fade-out.
    """
    black_alpha = 0.0
    if fade_in_sec > 0.0 and t < fade_in_sec:
        u = max(0.0, min(1.0, t / fade_in_sec))
        vis = math.sin(u * 0.5 * math.pi) ** 2  # 0 -> 1 smoothly
        black_alpha = max(black_alpha, 1.0 - vis)
    if fade_out_sec > 0.0 and t > (total_dur - fade_out_sec):
        rem = max(0.0, min(1.0, (total_dur - t) / fade_out_sec))
        vis = math.sin(rem * 0.5 * math.pi) ** 2  # 1 -> 0 smoothly
        black_alpha = max(black_alpha, 1.0 - vis)
    return max(0.0, min(1.0, black_alpha))


def apply_video_fade_in_out(
    ctx: cairo.Context,
    t: float,
    total_dur: float,
    fade_in_sec: float = 2.5,
    fade_out_sec: float = 3.0,
    width: int = W,
    height: int = H,
) -> float:
    """
    Draw the mandatory screen-space cinematic Fade-In (start) and Fade-Out (end) veil
    as the VERY LAST draw call of every frame (after characters, subtitles, and watermark).
    Returns the applied black overlay alpha [0.0..1.0].
    """
    a = compute_video_fade_alpha(t, total_dur, fade_in_sec=fade_in_sec, fade_out_sec=fade_out_sec)
    if a > 1e-4:
        ctx.save()
        ctx.identity_matrix()
        ctx.set_source_rgba(0.0, 0.0, 0.0, a)
        ctx.rectangle(0, 0, width, height)
        ctx.fill()
        ctx.restore()
    return a
