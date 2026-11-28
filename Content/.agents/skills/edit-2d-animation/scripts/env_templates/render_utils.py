"""Shared procedural 2D illustration & atmospheric compositing utilities (PyCairo + Pillow + NumPy)."""

import math
import cairo
import numpy as np
from PIL import Image, ImageFilter

W, H = 1920, 1080


def hex_rgb(h: str):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def hex_rgba(h: str, a: float = 1.0):
    r, g, b = hex_rgb(h)
    return (r, g, b, a)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def lerp_rgb(c1, c2, t: float):
    t = clamp(t)
    return (c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t)


def adjust_rgb(c, factor: float):
    return (clamp(c[0] * factor), clamp(c[1] * factor), clamp(c[2] * factor))


def make_surface(w: int = W, h: int = H):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    return surf, ctx


def surface_to_premul_rgba_f32(surf: cairo.ImageSurface) -> np.ndarray:
    """Return float32 (H, W, 4) in [0, 1] premultiplied RGBA order."""
    w, h = surf.get_width(), surf.get_height()
    surf.flush()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((h, w, 4))
    rgba = buf[:, :, [2, 1, 0, 3]].astype(np.float32) / 255.0
    return rgba


def blur_rgba_f32(arr_f32: np.ndarray, radius: float) -> np.ndarray:
    """Gaussian blur a float32 (H, W, 4) or (H, W, 3) array via Pillow."""
    if radius <= 0.1:
        return arr_f32
    u8 = np.clip(arr_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    img = Image.fromarray(u8).filter(ImageFilter.GaussianBlur(radius=radius))
    return np.asarray(img, dtype=np.float32) / 255.0


def add_bloom(base_rgb: np.ndarray, glow_surf: cairo.ImageSurface, layers=((6.0, 0.55), (20.0, 0.45), (52.0, 0.32)), mode="screen") -> np.ndarray:
    """Composite multi-radius bloom from a transparent premultiplied Cairo glow surface onto opaque base_rgb (H,W,3)."""
    glow_pre = surface_to_premul_rgba_f32(glow_surf)[:, :, :3]
    accum = np.zeros_like(base_rgb)
    for radius, strength in layers:
        blurred = blur_rgba_f32(glow_pre, radius)
        accum += blurred * strength
    if mode == "screen":
        accum_c = np.clip(accum, 0.0, 1.0)
        out = 1.0 - (1.0 - base_rgb) * (1.0 - accum_c)
        # Extra gentle hot-core add for brightest spots
        out = np.clip(out + np.maximum(0.0, accum - 0.85) * 0.45, 0.0, 1.0)
        return out
    return np.clip(base_rgb + accum, 0.0, 1.0)


def composite_premul_over(base_rgb: np.ndarray, fg_surf: cairo.ImageSurface, blur_radius: float = 0.0, opacity: float = 1.0) -> np.ndarray:
    """Alpha-over composite a premultiplied foreground Cairo surface (with optional DOF blur) onto opaque base_rgb."""
    fg = surface_to_premul_rgba_f32(fg_surf)
    if blur_radius > 0.1:
        fg = blur_rgba_f32(fg, blur_radius)
    if opacity < 1.0:
        fg = fg * opacity
    fg_rgb = fg[:, :, :3]
    fg_a = fg[:, :, 3:4]
    return np.clip(fg_rgb + base_rgb * (1.0 - fg_a), 0.0, 1.0)


def apply_film_grade(
    rgb: np.ndarray,
    vignette_strength: float = 0.28,
    grain_sigma: float = 0.008,
    contrast: float = 1.04,
    saturation: float = 1.06,
    warm_highlights: tuple = (1.02, 1.00, 0.97),
    cool_shadows: tuple = (0.97, 0.99, 1.03),
    seed: int = 42,
) -> np.ndarray:
    """Cinematic post-processing: split-tone, gentle S-curve contrast, saturation, vignette, and organic grain."""
    h, w, _ = rgb.shape
    out = np.clip(rgb, 0.0, 1.0).astype(np.float32)

    # Split-tone shadows vs highlights
    luma = 0.2126 * out[:, :, 0:1] + 0.7152 * out[:, :, 1:2] + 0.0722 * out[:, :, 2:3]
    hi_w = np.clip((luma - 0.35) / 0.65, 0.0, 1.0)
    lo_w = 1.0 - hi_w
    hi_tint = np.array(warm_highlights, dtype=np.float32).reshape((1, 1, 3))
    lo_tint = np.array(cool_shadows, dtype=np.float32).reshape((1, 1, 3))
    out = out * (lo_w * lo_tint + hi_w * hi_tint)

    # Gentle S-curve contrast around 0.5
    out = np.clip((out - 0.5) * contrast + 0.5, 0.0, 1.0)

    # Saturation boost around luminance
    luma2 = 0.2126 * out[:, :, 0:1] + 0.7152 * out[:, :, 1:2] + 0.0722 * out[:, :, 2:3]
    out = np.clip(luma2 + (out - luma2) * saturation, 0.0, 1.0)

    # Radial elliptical vignette
    if vignette_strength > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx / w - 0.5) * 2.0
        ny = (yy / h - 0.5) * 2.0
        r2 = nx * nx * 0.85 + ny * ny * 1.05
        vig = 1.0 - vignette_strength * np.clip((r2 - 0.35) / 1.35, 0.0, 1.0) ** 1.6
        out *= vig[:, :, None]

    # Subtle luminance film grain (eliminates gradient banding & adds painterly tooth)
    if grain_sigma > 0:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0, grain_sigma, size=(h, w, 1)).astype(np.float32)
        out = np.clip(out + noise, 0.0, 1.0)

    return out


def save_rgb_png(rgb_f32: np.ndarray, path: str):
    u8 = np.clip(rgb_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8).save(path, format="PNG", optimize=True)


def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float):
    r = min(r, abs(w) * 0.5, abs(h) * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_soft_glow_circle(ctx: cairo.Context, cx: float, cy: float, radius: float, rgb, alpha: float = 1.0, inner_ratio: float = 0.0):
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
        if len(color) == 4:
            ctx.set_source_rgba(*color)
        else:
            ctx.set_source_rgba(color[0], color[1], color[2], alpha)
        ctx.fill()


def stroke_poly(ctx: cairo.Context, pts, color, lw: float = 2.0, alpha: float = 1.0, closed: bool = False):
    if not pts:
        return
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


def draw_cloud_bank(ctx: cairo.Context, cx: float, cy: float, width: float, height: float, top_rgb, bot_rgb, alpha: float = 0.85, rng=None):
    """Painterly multi-puff sunset/morning cloud bank with sunlit underside or rim."""
    ctx.save()
    n_puffs = 9
    puffs = []
    for i in range(n_puffs):
        u = (i / (n_puffs - 1)) - 0.5
        px = cx + u * width * 0.82 + (rng.uniform(-width * 0.04, width * 0.04) if rng else 0)
        arch = math.cos(u * math.pi * 0.92)
        rx = width * (0.14 + 0.13 * arch) * (rng.uniform(0.88, 1.15) if rng else 1.0)
        ry = height * (0.34 + 0.42 * arch) * (rng.uniform(0.88, 1.15) if rng else 1.0)
        py = cy - arch * height * 0.25 + (rng.uniform(-height * 0.08, height * 0.08) if rng else 0)
        puffs.append((px, py, rx, ry))

    # Build unified clip-free soft cloud shape using layered ellipses with vertical gradient
    g = cairo.LinearGradient(cx, cy - height * 0.85, cx, cy + height * 0.45)
    g.add_color_stop_rgba(0.0, top_rgb[0], top_rgb[1], top_rgb[2], alpha)
    g.add_color_stop_rgba(0.62, *lerp_rgb(top_rgb, bot_rgb, 0.55), alpha * 0.92)
    g.add_color_stop_rgba(1.0, bot_rgb[0], bot_rgb[1], bot_rgb[2], alpha * 0.85)

    ctx.new_path()
    for px, py, rx, ry in puffs:
        ctx.save()
        ctx.translate(px, py)
        ctx.scale(rx, ry)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
    ctx.set_source(g)
    ctx.fill()
    ctx.restore()
