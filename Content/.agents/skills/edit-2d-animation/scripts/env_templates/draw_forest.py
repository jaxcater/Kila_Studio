"""Procedural 1920x1080 illustration: Sunlit Ancient Mist Forest with Crystal Stream (Khu Rung) — Refined Edition."""

import math
import os
import random
import cairo
import numpy as np

from render_utils import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, adjust_rgb,
    make_surface, surface_to_premul_rgba_f32,
    add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    draw_soft_glow_circle, fill_poly, stroke_poly,
)


def draw_forest_sky_and_mist(ctx: cairo.Context, gctx: cairo.Context):
    sky = cairo.LinearGradient(360, 0, 1280, H * 0.72)
    sky.add_color_stop_rgb(0.00, *hex_rgb("#FFF5CF"))
    sky.add_color_stop_rgb(0.22, *hex_rgb("#DFF0CA"))
    sky.add_color_stop_rgb(0.50, *hex_rgb("#A9D3BA"))
    sky.add_color_stop_rgb(0.80, *hex_rgb("#6EA096"))
    sky.add_color_stop_rgb(1.00, *hex_rgb("#3C6D68"))
    ctx.rectangle(0, 0, W, H)
    ctx.set_source(sky)
    ctx.fill()

    sun_x, sun_y = 540.0, 130.0
    rg = cairo.RadialGradient(sun_x, sun_y, 15, sun_x, sun_y, 760)
    rg.add_color_stop_rgba(0.00, *hex_rgb("#FFFBE2"), 0.96)
    rg.add_color_stop_rgba(0.24, *hex_rgb("#F9E7A8"), 0.62)
    rg.add_color_stop_rgba(0.55, *hex_rgb("#BCE0B8"), 0.24)
    rg.add_color_stop_rgba(1.00, *hex_rgb("#6EA096"), 0.0)
    ctx.set_source(rg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    draw_soft_glow_circle(gctx, sun_x, sun_y, 380, hex_rgb("#FFF0B8"), 0.55)


def draw_pine_silhouette(ctx: cairo.Context, x: float, base_y: float, height: float, width: float, col, alpha: float, rng: random.Random):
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
            ctx.curve_to(
                x + side * sw * 0.42, ty + droop * 0.2,
                x + side * sw * 0.85, ty + droop * 0.85,
                x + side * sw, ty + droop * rng.uniform(0.75, 1.15),
            )
            ctx.curve_to(
                x + side * sw * 0.65, ty + droop * 1.15,
                x + side * sw * 0.28, ty + droop * 0.95,
                x, ty + droop * 0.55,
            )
            ctx.close_path()
            ctx.set_source_rgba(col[0], col[1], col[2], alpha)
            ctx.fill()
    ctx.restore()


def draw_painterly_foliage_bough(ctx: cairo.Context, cx: float, cy: float, rx: float, ry: float, shadow_col, mid_col, lit_col, rng: random.Random, sun_dir=(-0.65, -0.75)):
    """Organic painterly woodland canopy composed of hundreds of angled overlapping leaf strokes (ZERO geometric circles!)."""
    # 1. Soft scalloped base silhouette so no sky holes peek awkwardly through the core
    def draw_leaf_pass(n_leaves, scale_r, col, bias_x, bias_y, alpha_lo, alpha_hi, only_sun_side=False):
        for _ in range(n_leaves):
            ang = rng.uniform(0, 2 * math.pi)
            dist = (rng.random() ** 0.62)
            nx = math.cos(ang) * dist
            ny = math.sin(ang) * dist
            if only_sun_side:
                dot = nx * sun_dir[0] + ny * sun_dir[1]
                if dot < -0.10:
                    continue
            px = cx + nx * rx + bias_x
            py = cy + ny * ry + bias_y
            l_len = rng.uniform(14.0, 30.0) * scale_r
            l_wid = l_len * rng.uniform(0.36, 0.54)
            rot = math.atan2(ny, nx) + rng.uniform(-0.75, 0.75)
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(rot)
            # Pointed organic almond leaf path
            ctx.new_path()
            ctx.move_to(-l_len * 0.55, 0)
            ctx.curve_to(-l_len * 0.15, -l_wid, l_len * 0.25, -l_wid * 0.85, l_len * 0.60, 0)
            ctx.curve_to(l_len * 0.25, l_wid * 0.85, -l_len * 0.15, l_wid, -l_len * 0.55, 0)
            ctx.close_path()
            c_var = adjust_rgb(col, rng.uniform(0.92, 1.09))
            ctx.set_source_rgba(c_var[0], c_var[1], c_var[2], rng.uniform(alpha_lo, alpha_hi))
            ctx.fill()
            ctx.restore()

    sc = clamp(min(rx, ry) / 85.0, 0.55, 1.55)
    # Deep shadow underside foliage strokes
    draw_leaf_pass(int(68 * sc), sc * 1.15, shadow_col, -sun_dir[0] * 14, -sun_dir[1] * 14, 0.85, 0.98)
    # Rich midtone emerald leaf layer
    draw_leaf_pass(int(76 * sc), sc * 0.98, mid_col, 0, 0, 0.82, 0.96)
    # Warm sunlit chartreuse-gold leaf highlights along upper-left crown
    draw_leaf_pass(int(58 * sc), sc * 0.82, lit_col, sun_dir[0] * 14, sun_dir[1] * 14, 0.65, 0.94, only_sun_side=True)


def draw_hero_ancient_tree(ctx: cairo.Context, base_x: float, base_y: float, trunk_w: float, height: float, lean: float, depth_tint: float, rng: random.Random):
    """Ancient cedar/oak with curved gnarled buttress roots, subtle textured moss crevices, and natural branching canopy."""
    bark_dark = lerp_rgb(hex_rgb("#192926"), hex_rgb("#3C5D58"), depth_tint)
    bark_mid = lerp_rgb(hex_rgb("#344238"), hex_rgb("#58786E"), depth_tint)
    bark_rim = lerp_rgb(hex_rgb("#C9D685"), hex_rgb("#B7D8AA"), depth_tint)
    moss_col = lerp_rgb(hex_rgb("#5B8E44"), hex_rgb("#79A978"), depth_tint)

    top_x = base_x + lean
    top_y = base_y - height

    def spine(u):
        sx = lerp(base_x, top_x, u) + math.sin(u * math.pi) * lean * 0.25
        sy = lerp(base_y, top_y, u)
        hw = trunk_w * (0.50 * (1.0 - 0.54 * u) + 0.52 * ((1.0 - u) ** 4.5))
        return sx, sy, hw

    # Grounded mossy soil mound & shadow under roots
    ctx.save()
    ctx.translate(base_x + trunk_w * 0.12, base_y + 16)
    ctx.scale(trunk_w * 2.2, 26.0)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.05, 0.14, 0.11, 0.45)
    ctx.fill()

    steps = 20
    left_pts, right_pts = [], []
    for i in range(steps + 1):
        u = i / steps
        sx, sy, hw = spine(u)
        left_pts.append((sx - hw, sy))
        right_pts.append((sx + hw, sy))

    # Build smooth organic curved trunk + flared root contour
    def trace_trunk():
        ctx.new_path()
        ctx.move_to(base_x - trunk_w * 1.55, base_y + 18)
        ctx.curve_to(base_x - trunk_w * 1.15, base_y + 6, base_x - trunk_w * 0.88, base_y - 18, left_pts[2][0], left_pts[2][1])
        for p in left_pts[3:]:
            ctx.line_to(*p)
        for p in reversed(right_pts[2:]):
            ctx.line_to(*p)
        ctx.curve_to(base_x + trunk_w * 0.90, base_y - 16, base_x + trunk_w * 1.18, base_y + 8, base_x + trunk_w * 1.62, base_y + 20)
        ctx.curve_to(base_x + trunk_w * 0.72, base_y + 10, base_x + trunk_w * 0.25, base_y + 24, base_x - trunk_w * 0.18, base_y + 22)
        ctx.curve_to(base_x - trunk_w * 0.68, base_y + 20, base_x - trunk_w * 1.05, base_y + 12, base_x - trunk_w * 1.55, base_y + 18)
        ctx.close_path()

    tg = cairo.LinearGradient(base_x - trunk_w * 0.85, 0, base_x + trunk_w * 0.85, 0)
    tg.add_color_stop_rgb(0.00, *bark_rim)
    tg.add_color_stop_rgb(0.18, *bark_mid)
    tg.add_color_stop_rgb(0.65, *bark_dark)
    tg.add_color_stop_rgb(1.00, *adjust_rgb(bark_dark, 0.62))
    trace_trunk()
    ctx.set_source(tg)
    ctx.fill()

    # Clip bark ridges & irregular creeping moss stripes strictly inside the trunk silhouette!
    ctx.save()
    trace_trunk()
    ctx.clip()

    for bi in range(8):
        f = lerp(-0.72, 0.72, bi / 7.0)
        ctx.new_path()
        for i in range(steps):
            u = i / steps
            sx, sy, hw = spine(u)
            bx = sx + f * hw * 0.82 + math.sin(u * 14 + bi) * 2.5
            if i == 0:
                ctx.move_to(bx, sy)
            else:
                ctx.line_to(bx, sy)
        ctx.set_source_rgba(bark_dark[0] * 0.5, bark_dark[1] * 0.5, bark_dark[2] * 0.5, 0.45)
        ctx.set_line_width(max(1.2, trunk_w * 0.045))
        ctx.stroke()

    # Natural textured moss draping gently around the lower sunlit base & roots (tiny brushed tufts, NOT giant ovals!)
    for _ in range(38):
        u = rng.uniform(0.0, 0.26)
        sx, sy, hw = spine(u)
        mx = sx - hw * rng.uniform(0.15, 0.98)
        my = sy + rng.uniform(-6, 12)
        mr = rng.uniform(3.5, 9.5) * (1.15 - u * 2.2)
        mc = lerp_rgb(moss_col, hex_rgb("#9CC857"), rng.uniform(0.0, 0.5))
        ctx.set_source_rgba(mc[0], mc[1], mc[2], rng.uniform(0.42, 0.78))
        ctx.arc(mx, my, max(2.0, mr), 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()

    # Natural tapering spreading limbs & organic multi-leaf boughs
    fol_shadow = lerp_rgb(hex_rgb("#112F2A"), hex_rgb("#315D55"), depth_tint)
    fol_mid = lerp_rgb(hex_rgb("#2A5E42"), hex_rgb("#50846A"), depth_tint)
    fol_lit = lerp_rgb(hex_rgb("#A1CD5B"), hex_rgb("#AACF8E"), depth_tint)

    for b_idx in range(4):
        u = 0.58 + b_idx * 0.095 + rng.uniform(-0.02, 0.02)
        sx, sy, hw = spine(u)
        side = -1 if (b_idx % 2 == 0) else 1
        blen = trunk_w * rng.uniform(3.4, 5.6)
        ex = sx + side * blen
        ey = sy - blen * rng.uniform(0.15, 0.42)
        # Tapered organic curved limb (thick at trunk, thin at tip)
        w0 = max(5.0, hw * 0.56)
        w1 = max(2.0, w0 * 0.28)
        ctx.new_path()
        ctx.move_to(sx, sy - w0 * 0.5)
        ctx.curve_to(sx + side * blen * 0.42, sy - w0 * 0.4 - 8, sx + side * blen * 0.72, ey - w1 + 12, ex, ey - w1 * 0.5)
        ctx.line_to(ex, ey + w1 * 0.5)
        ctx.curve_to(sx + side * blen * 0.72, ey + w1 + 16, sx + side * blen * 0.42, sy + w0 * 0.5 - 4, sx, sy + w0 * 0.5)
        ctx.close_path()
        ctx.set_source_rgb(*bark_dark)
        ctx.fill()
        # Painterly multi-leaf bough cluster
        draw_painterly_foliage_bough(ctx, ex, ey - 10, blen * 0.66, blen * 0.36, fol_shadow, fol_mid, fol_lit, rng)


def draw_fern(ctx: cairo.Context, ox: float, oy: float, length: float, angle_deg: float, droop: float, col_base, col_tip):
    ang = math.radians(angle_deg)
    steps = 16
    pts = []
    for i in range(steps + 1):
        u = i / steps
        px = ox + math.cos(ang) * length * u
        py = oy + math.sin(ang) * length * u + droop * (u ** 1.9)
        pts.append((px, py))

    stroke_poly(ctx, pts, adjust_rgb(col_base, 0.85), lw=max(1.5, length * 0.018), alpha=0.95)
    for i in range(1, steps):
        u = i / steps
        px, py = pts[i]
        tx = pts[i + 1][0] - pts[i - 1][0]
        ty = pts[i + 1][1] - pts[i - 1][1]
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
    """Natural faceted forest granite boulder with angular planes, shadow crevices & irregular sunlit moss cushions."""
    # Ground/water ambient shadow
    ctx.save()
    ctx.translate(cx + rx * 0.16, cy + ry * 0.56)
    ctx.scale(rx * 1.15, ry * 0.42)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.03, 0.09, 0.08, 0.48)
    ctx.fill()

    # Unique craggy polygon silhouette (irregular natural granite)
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
            p_cur = pts[i]
            p_nxt = pts[(i + 1) % len(pts)]
            mx, my = (p_cur[0] + p_nxt[0]) * 0.5, (p_cur[1] + p_nxt[1]) * 0.5
            ctx.curve_to(lerp(p_cur[0], mx, 0.7), lerp(p_cur[1], my, 0.7), lerp(mx, p_nxt[0], 0.3), lerp(my, p_nxt[1], 0.3), p_nxt[0], p_nxt[1])
        ctx.close_path()

    rg = cairo.LinearGradient(cx - rx * 0.7, cy - ry, cx + rx * 0.8, cy + ry * 0.7)
    rg.add_color_stop_rgb(0.0, *hex_rgb("#7C8F87"))
    rg.add_color_stop_rgb(0.45, *hex_rgb("#4A5D58"))
    rg.add_color_stop_rgb(1.0, *hex_rgb("#213230"))
    trace_rock()
    ctx.set_source(rg)
    ctx.fill()

    # Faceted dark right/bottom shadow plane + crisp ridge highlight
    ctx.save()
    trace_rock()
    ctx.clip()
    fill_poly(ctx, [
        (cx + rx * 0.05, cy - ry * 0.15),
        (cx + rx * 1.2, cy - ry * 0.65),
        (cx + rx * 1.2, cy + ry * 0.9),
        (cx - rx * 0.3, cy + ry * 0.9),
    ], hex_rgb("#1E2E2D"), alpha=0.45)

    # Irregular lumpy sunlit moss cap draped naturally over upper-left rock facets
    for _ in range(18):
        mx = cx + rng.uniform(-rx * 0.75, rx * 0.55)
        my = cy - ry * rng.uniform(0.15, 0.88)
        mr = rng.uniform(rx * 0.12, rx * 0.28)
        t_sun = clamp(0.6 - (mx - cx) / max(1, rx) * 0.5 - (my - cy) / max(1, ry) * 0.4)
        mc = lerp_rgb(hex_rgb("#356A3C"), hex_rgb("#AED660"), t_sun)
        ctx.save()
        ctx.translate(mx, my)
        ctx.scale(1.25, 0.72)
        ctx.arc(0, 0, mr, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(mc[0], mc[1], mc[2], 0.88)
        ctx.fill()
    ctx.restore()


def draw_deer_silhouette(ctx: cairo.Context, x: float, y: float, sc: float = 1.0):
    """Anatomically graceful sunlit-rimmed forest stag standing calmly in misty meadow grass."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sc, sc)
    body_col = hex_rgb("#233A36")
    rim_col = hex_rgb("#F7E6A4")

    # Natural jointed legs (tapered knees & ankles, slightly stepped stance)
    ctx.set_source_rgb(*body_col)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    # Back hind leg
    ctx.set_line_width(4.8)
    ctx.move_to(-26, -46)
    ctx.line_to(-32, -24)
    ctx.line_to(-27, 0)
    ctx.stroke()
    # Near hind leg (slight bend)
    ctx.set_line_width(5.2)
    ctx.move_to(-18, -46)
    ctx.line_to(-22, -23)
    ctx.line_to(-13, 0)
    ctx.stroke()
    # Far front leg
    ctx.set_line_width(4.3)
    ctx.move_to(16, -48)
    ctx.line_to(14, -24)
    ctx.line_to(11, 0)
    ctx.stroke()
    # Near front leg (delicate forward poise)
    ctx.set_line_width(4.7)
    ctx.move_to(24, -48)
    ctx.line_to(28, -24)
    ctx.line_to(26, 0)
    ctx.stroke()

    # Graceful curved torso, chest, arched neck & alert head
    ctx.new_path()
    ctx.move_to(-34, -52)
    ctx.curve_to(-36, -68, -20, -76, -2, -72)
    ctx.curve_to(10, -70, 18, -74, 24, -84)
    ctx.curve_to(30, -95, 34, -108, 39, -114)
    ctx.curve_to(48, -117, 58, -111, 61, -106)
    ctx.curve_to(54, -100, 46, -99, 42, -95)
    ctx.curve_to(39, -78, 36, -58, 28, -46)
    ctx.curve_to(12, -40, -14, -42, -28, -44)
    ctx.curve_to(-33, -45, -34, -48, -34, -52)
    ctx.close_path()
    ctx.set_source_rgb(*body_col)
    ctx.fill()

    # Small tucked tail
    fill_poly(ctx, [(-34, -56), (-41, -50), (-34, -47)], body_col)
    # Alert ears & branching antlers
    fill_poly(ctx, [(34, -113), (27, -124), (38, -117)], body_col)
    ctx.set_source_rgb(*body_col)
    ctx.set_line_width(2.2)
    ctx.move_to(39, -113)
    ctx.curve_to(38, -128, 46, -138, 55, -145)
    ctx.move_to(42, -126)
    ctx.line_to(52, -131)
    ctx.move_to(37, -114)
    ctx.curve_to(29, -126, 24, -135, 27, -144)
    ctx.move_to(31, -126)
    ctx.line_to(21, -130)
    ctx.stroke()

    # Sunlit golden rim light along back & neck
    ctx.set_source_rgba(rim_col[0], rim_col[1], rim_col[2], 0.72)
    ctx.set_line_width(2.0)
    ctx.move_to(-32, -58)
    ctx.curve_to(-22, -74, 4, -74, 20, -76)
    ctx.curve_to(28, -88, 34, -106, 39, -114)
    ctx.stroke()

    # Soft grass tufts tucking around the deer's hooves so it's grounded!
    ctx.set_source_rgb(*hex_rgb("#3C6D49"))
    ctx.set_line_width(2.2)
    for gx in range(-36, 36, 7):
        ctx.move_to(gx, 4)
        ctx.line_to(gx + (gx % 5 - 2), -10 - (abs(gx) % 6))
        ctx.stroke()
    ctx.restore()


def draw_forest_stream(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    def stream_geom(y):
        u = clamp((y - 655.0) / (H - 655.0))
        cx = 920.0 + math.sin(u * 4.2 + 0.5) * (95.0 + 145.0 * u) - 110.0 * (u ** 1.4)
        hw = 28.0 + 285.0 * (u ** 1.55)
        return cx, hw

    floor_g = cairo.LinearGradient(0, 635, 0, H)
    floor_g.add_color_stop_rgb(0.00, *hex_rgb("#5B8E67"))
    floor_g.add_color_stop_rgb(0.28, *hex_rgb("#3B6E4A"))
    floor_g.add_color_stop_rgb(0.65, *hex_rgb("#214B36"))
    floor_g.add_color_stop_rgb(1.00, *hex_rgb("#102B22"))

    ctx.new_path()
    ctx.move_to(0, H)
    ctx.line_to(0, 668)
    ctx.curve_to(380, 622, 680, 662, 955, 654)
    ctx.curve_to(1250, 646, 1560, 616, W, 658)
    ctx.line_to(W, H)
    ctx.close_path()
    ctx.set_source(floor_g)
    ctx.fill()

    for gx, gy, grx, gry, ga in [
        (760, 725, 290, 68, 0.58), (1140, 755, 240, 56, 0.42),
        (560, 815, 260, 65, 0.35), (1060, 890, 310, 75, 0.32),
    ]:
        pg = cairo.RadialGradient(gx, gy, 10, gx, gy, grx)
        pg.add_color_stop_rgba(0.0, *hex_rgb("#C9DF77"), ga)
        pg.add_color_stop_rgba(0.6, *hex_rgb("#6BA252"), ga * 0.45)
        pg.add_color_stop_rgba(1.0, *hex_rgb("#2B5C3E"), 0.0)
        ctx.save()
        ctx.translate(gx, gy)
        ctx.scale(1.0, gry / grx)
        ctx.arc(0, 0, grx, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source(pg)
        ctx.fill()

    left_edge, right_edge = [], []
    for y in range(656, H + 12, 10):
        cx, hw = stream_geom(y)
        left_edge.append((cx - hw, y))
        right_edge.append((cx + hw, y))
    stream_pts = left_edge + list(reversed(right_edge))

    # Overhanging bank shadow
    ctx.save()
    ctx.new_path()
    ctx.move_to(left_edge[0][0] - 8, left_edge[0][1])
    for px, py in left_edge[1:]:
        ctx.line_to(px - 10, py + 4)
    for px, py in reversed(right_edge):
        ctx.line_to(px + 10, py + 4)
    ctx.close_path()
    ctx.set_source_rgba(*hex_rgb("#142C21"), 0.72)
    ctx.fill()
    ctx.restore()

    # Main crystal stream water
    ctx.save()
    ctx.new_path()
    ctx.move_to(*stream_pts[0])
    for p in stream_pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.clip()

    wg = cairo.LinearGradient(0, 655, 0, H)
    wg.add_color_stop_rgb(0.00, *hex_rgb("#C8E7CE"))
    wg.add_color_stop_rgb(0.28, *hex_rgb("#6DB4A5"))
    wg.add_color_stop_rgb(0.65, *hex_rgb("#2B6E6E"))
    wg.add_color_stop_rgb(1.00, *hex_rgb("#153D45"))
    ctx.set_source(wg)
    ctx.rectangle(0, 655, W, H - 655)
    ctx.fill()

    # Submerged smooth pebbles
    for _ in range(95):
        py = rng.uniform(710, H - 10)
        cx, hw = stream_geom(py)
        px = cx + rng.uniform(-hw * 0.92, hw * 0.92)
        prx = rng.uniform(8, 28) * (0.45 + 0.85 * (py - 655) / (H - 655))
        pry = prx * rng.uniform(0.35, 0.55)
        pcol = rng.choice([hex_rgb("#2C504F"), hex_rgb("#48685B"), hex_rgb("#687A5A"), hex_rgb("#1F3F44")])
        ctx.save()
        ctx.translate(px, py)
        ctx.scale(prx, pry)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(pcol[0], pcol[1], pcol[2], rng.uniform(0.28, 0.55))
        ctx.fill()

    # Smooth flowing S-curved reflection ribbon (organic liquid current instead of stiff bars!)
    for ribbon_i, (r_off, r_w, r_a) in enumerate([(-0.18, 0.26, 0.20), (0.04, 0.34, 0.28), (0.24, 0.18, 0.16)]):
        ctx.new_path()
        for idx, y in enumerate(range(658, H + 12, 12)):
            cx, hw = stream_geom(y)
            px = cx + hw * (r_off + 0.08 * math.sin(y * 0.03 + ribbon_i))
            if idx == 0:
                ctx.move_to(px - hw * r_w, y)
            else:
                ctx.line_to(px - hw * r_w, y)
        for y in range(H + 12, 656, -12):
            cx, hw = stream_geom(y)
            px = cx + hw * (r_off + 0.08 * math.sin(y * 0.03 + ribbon_i))
            ctx.line_to(px + hw * r_w, y)
        ctx.close_path()
        rg_w = cairo.LinearGradient(0, 658, 0, H)
        rg_w.add_color_stop_rgba(0.0, *hex_rgb("#FFF6CF"), r_a * 1.4)
        rg_w.add_color_stop_rgba(0.6, *hex_rgb("#BBEAD8"), r_a)
        rg_w.add_color_stop_rgba(1.0, *hex_rgb("#6BB5B5"), r_a * 0.4)
        ctx.set_source(rg_w)
        ctx.fill()

    # Delicate organic curved surface ripples & sunlit water glints
    for _ in range(75):
        ry = rng.uniform(675, H - 15)
        u = (ry - 655.0) / (H - 655.0)
        cx, hw = stream_geom(ry)
        rx = cx + rng.uniform(-hw * 0.65, hw * 0.65)
        rlen = rng.uniform(14, 48) * (0.4 + 0.9 * u)
        ctx.set_source_rgba(0.95, 0.99, 0.90, rng.uniform(0.18, 0.45) * (1.0 - 0.3 * u))
        ctx.set_line_width(1.2 + u * 1.3)
        ctx.move_to(rx - rlen * 0.5, ry)
        ctx.curve_to(rx - rlen * 0.15, ry - 2.0, rx + rlen * 0.15, ry + 2.0, rx + rlen * 0.5, ry)
        ctx.stroke()
        if rng.random() < 0.22 and 715 < ry < 980:
            ctx.set_source_rgba(1.0, 0.98, 0.84, 0.85)
            ctx.arc(rx, ry, 1.8 + u * 1.4, 0, 2 * math.pi)
            ctx.fill()
            draw_soft_glow_circle(gctx, rx, ry, 12.0, hex_rgb("#FFF0B0"), 0.48)
    ctx.restore()

    # Organic curved mossy fallen cedar bridge log anchored solidly into both stream banks!
    def trace_log():
        ctx.new_path()
        ctx.move_to(575, 832)
        ctx.curve_to(725, 804, 910, 772, 1178, 768)
        ctx.curve_to(1188, 776, 1186, 796, 1172, 804)
        ctx.curve_to(915, 808, 735, 840, 588, 876)
        ctx.curve_to(574, 862, 570, 845, 575, 832)
        ctx.close_path()

    # Cast shadow on stream underneath log
    ctx.save()
    ctx.translate(6, 22)
    trace_log()
    ctx.set_source_rgba(*hex_rgb("#081B1D"), 0.42)
    ctx.fill()
    ctx.restore()

    lg = cairo.LinearGradient(880, 768, 895, 862)
    lg.add_color_stop_rgb(0.00, *hex_rgb("#7B9E4E"))
    lg.add_color_stop_rgb(0.30, *hex_rgb("#5A4A38"))
    lg.add_color_stop_rgb(0.70, *hex_rgb("#362B22"))
    lg.add_color_stop_rgb(1.00, *hex_rgb("#1E1C19"))
    trace_log()
    ctx.set_source(lg)
    ctx.fill()

    # Bark grain furrows, broken branch stub, irregular lush moss cushions & drooping ivy tendrils on the log!
    ctx.save()
    trace_log()
    ctx.clip()
    for gi in range(5):
        y_off = -12 + gi * 9
        ctx.set_source_rgba(0.10, 0.08, 0.06, 0.42)
        ctx.set_line_width(1.8)
        ctx.move_to(580, 846 + y_off)
        ctx.curve_to(740, 818 + y_off, 920, 788 + y_off, 1178, 786 + y_off)
        ctx.stroke()
    # Irregular sunlit moss patches carpeting top of log
    for mx_frac in (0.18, 0.34, 0.56, 0.72, 0.86):
        mx = lerp(590, 1150, mx_frac)
        my = lerp(828, 770, mx_frac) + math.sin(mx_frac * 5.0) * 4
        for _ in range(7):
            ox = mx + rng.uniform(-24, 24)
            oy = my + rng.uniform(-6, 9)
            ctx.save()
            ctx.translate(ox, oy)
            ctx.scale(rng.uniform(10, 22), rng.uniform(5, 11))
            ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(*lerp_rgb(hex_rgb("#487C3E"), hex_rgb("#9EC95A"), rng.random()), 0.86)
            ctx.fill()
    ctx.restore()

    # Broken dead branch stub poking organically from log + delicate trailing vines dipping toward water
    fill_poly(ctx, [(738, 804), (708, 774), (718, 770), (754, 801)], hex_rgb("#3E3328"))
    for vx, vy, vlen in [(822, 812, 34), (968, 796, 30), (1048, 794, 24)]:
        ctx.set_source_rgb(*hex_rgb("#2E5C39"))
        ctx.set_line_width(1.6)
        ctx.move_to(vx, vy)
        ctx.curve_to(vx - 5, vy + vlen * 0.5, vx + 6, vy + vlen * 0.8, vx + 2, vy + vlen)
        ctx.stroke()
        for lv in (0.35, 0.7, 0.95):
            ctx.set_source_rgb(*hex_rgb("#68A14F"))
            ctx.arc(vx + math.sin(lv * 6) * 4, vy + lv * vlen, 3.2, 0, 2 * math.pi)
            ctx.fill()

    # Faceted mossy river boulders anchoring both ends of the fallen log & stream banks!
    boulders = [
        (745, 742, 42, 22),
        (1095, 738, 48, 25),
        (586, 862, 62, 34),   # Anchors left end of fallen log!
        (1176, 790, 56, 30),  # Anchors right end of fallen log!
        (652, 905, 68, 36),
        (1158, 916, 76, 40),
        (928, 948, 58, 30),
        (505, 970, 92, 46),
        (1355, 972, 86, 44),
    ]
    for bx, by, brx, bry in boulders:
        if 640 < bx < 1190 and by > 730:
            ctx.save()
            ctx.translate(bx, by + bry * 0.45)
            ctx.scale(brx * 1.24, bry * 0.48)
            ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(0.86, 0.96, 0.94, 0.40)
            ctx.set_line_width(2.0)
            ctx.stroke()
        draw_craggy_moss_boulder(ctx, bx, by, brx, bry, rng)


def draw_wildflowers_and_ferns(ctx: cairo.Context, rng: random.Random):
    fern_clumps = [
        (240, 880, 165), (410, 935, 195), (565, 975, 155),
        (1320, 930, 185), (1530, 905, 200), (1710, 955, 190),
        (110, 1025, 225), (1795, 1035, 220),
    ]
    for fx, fy, flen in fern_clumps:
        for ang, sc in [(-155, 0.85), (-128, 1.0), (-95, 0.92), (-58, 1.02), (-25, 0.84)]:
            draw_fern(
                ctx, fx, fy, flen * sc, ang + rng.uniform(-6, 6), droop=flen * 0.24,
                col_base=hex_rgb("#1E4C35"), col_tip=hex_rgb("#7FB855"),
            )

    flower_cols = [hex_rgb("#FFF6D1"), hex_rgb("#FFE16B"), hex_rgb("#E1C7FF"), hex_rgb("#FFAEBC")]
    for _ in range(150):
        side = rng.choice([0, 1])
        gx = rng.uniform(35, 625) if side == 0 else rng.uniform(1185, 1885)
        gy = rng.uniform(735, 1055)
        gh = rng.uniform(18, 48)
        lean = rng.uniform(-12, 12)
        ctx.set_source_rgba(*hex_rgb("#487F46"), rng.uniform(0.55, 0.9))
        ctx.set_line_width(rng.uniform(1.4, 2.6))
        ctx.move_to(gx, gy)
        ctx.curve_to(gx + lean * 0.4, gy - gh * 0.5, gx + lean * 0.8, gy - gh * 0.85, gx + lean, gy - gh)
        ctx.stroke()
        if rng.random() < 0.35:
            fc = rng.choice(flower_cols)
            ctx.set_source_rgba(fc[0], fc[1], fc[2], 0.92)
            ctx.arc(gx + lean, gy - gh, rng.uniform(2.5, 4.8), 0, 2 * math.pi)
            ctx.fill()

    for mx, my, ms in [(462, 922, 1.0), (484, 930, 0.72), (1412, 902, 0.95), (1434, 910, 0.65)]:
        fill_poly(ctx, [(mx - 4 * ms, my), (mx - 3 * ms, my - 18 * ms), (mx + 3 * ms, my - 18 * ms), (mx + 4 * ms, my)], hex_rgb("#F2E7CF"))
        ctx.save()
        ctx.translate(mx, my - 16 * ms)
        ctx.scale(15 * ms, 10 * ms)
        ctx.arc(0, 0, 1.0, math.pi, 2 * math.pi)
        ctx.close_path()
        ctx.restore()
        ctx.set_source_rgb(*hex_rgb("#D64B3E"))
        ctx.fill()
        for sx, sy in [(-6, -21), (1, -23), (7, -19)]:
            ctx.set_source_rgb(*hex_rgb("#FFF6E3"))
            ctx.arc(mx + sx * ms, my + sy * ms, 1.8 * ms, 0, 2 * math.pi)
            ctx.fill()


def draw_god_rays_and_motes(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    rays = [
        (360, 0, 145, 340, 0.15), (510, 0, 195, 440, 0.20),
        (690, 0, 120, 290, 0.14), (850, 0, 175, 410, 0.16),
        (1060, 0, 130, 310, 0.11),
    ]
    slope = 470.0
    for rx, ry, top_w, bot_w, op in rays:
        rg = cairo.LinearGradient(rx, 0, rx + slope, H)
        rg.add_color_stop_rgba(0.00, *hex_rgb("#FFF6C9"), op * 1.15)
        rg.add_color_stop_rgba(0.55, *hex_rgb("#F5E29B"), op * 0.70)
        rg.add_color_stop_rgba(1.00, *hex_rgb("#D8E6A4"), 0.0)
        for target in (ctx, gctx):
            target.new_path()
            target.move_to(rx - top_w * 0.5, ry)
            target.line_to(rx + top_w * 0.5, ry)
            target.line_to(rx + slope + bot_w * 0.5, H)
            target.line_to(rx + slope - bot_w * 0.5, H)
            target.close_path()
            target.set_source(rg)
            target.fill()

    for _ in range(110):
        my = rng.uniform(95, 960)
        mx = rng.uniform(320, 1480) + (my / H) * 260.0
        if mx > W - 40:
            continue
        rad = rng.uniform(1.4, 3.8)
        a = rng.uniform(0.35, 0.90)
        col = hex_rgb("#FFF7C8") if rng.random() < 0.7 else hex_rgb("#D8F5A2")
        ctx.set_source_rgba(col[0], col[1], col[2], a)
        ctx.arc(mx, my, rad, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, mx, my, rad * 5.0, col, a * 0.65)

    for bx, by, bs in [(775, 290, 1.0), (822, 265, 0.82), (868, 305, 0.72)]:
        ctx.set_source_rgba(*hex_rgb("#2C544E"), 0.72)
        ctx.set_line_width(2.2 * bs)
        ctx.move_to(bx - 14 * bs, by + 3 * bs)
        ctx.curve_to(bx - 6 * bs, by - 7 * bs, bx - 2 * bs, by - 4 * bs, bx, by + 2 * bs)
        ctx.curve_to(bx + 2 * bs, by - 4 * bs, bx + 6 * bs, by - 7 * bs, bx + 14 * bs, by + 3 * bs)
        ctx.stroke()


def draw_foreground_canopy_frame(fg_ctx: cairo.Context, rng: random.Random):
    """Organic gnarled framing trunks, curving upper boughs, and feathery fern silhouettes (ZERO straight edge bars!)."""
    dark_col = hex_rgb("#0A1D19")
    mid_col = hex_rgb("#16382E")
    lit_col = hex_rgb("#487F4D")

    # Organic curved left & right mossy foreground framing trunks
    fg_ctx.new_path()
    fg_ctx.move_to(-25, -20)
    fg_ctx.line_to(96, -20)
    fg_ctx.curve_to(72, 260, 56, 540, 74, 830)
    fg_ctx.curve_to(84, 960, 128, 1045, 165, H + 20)
    fg_ctx.line_to(-25, H + 20)
    fg_ctx.close_path()
    fg_ctx.set_source_rgba(dark_col[0], dark_col[1], dark_col[2], 0.94)
    fg_ctx.fill()

    fg_ctx.new_path()
    fg_ctx.move_to(W + 25, -20)
    fg_ctx.line_to(W - 92, -20)
    fg_ctx.curve_to(W - 64, 240, W - 52, 540, W - 76, 845)
    fg_ctx.curve_to(W - 92, 975, W - 138, 1048, W - 170, H + 20)
    fg_ctx.line_to(W + 25, H + 20)
    fg_ctx.close_path()
    fg_ctx.set_source_rgba(dark_col[0], dark_col[1], dark_col[2], 0.94)
    fg_ctx.fill()

    # Painterly multi-leaf overhanging upper canopy framing the bright clearing
    for cx, cy, rx, ry in [
        (165, 40, 265, 130), (425, -10, 220, 105),
        (1155, -15, 245, 105), (1465, 22, 270, 128), (1765, 58, 265, 140),
    ]:
        draw_painterly_foliage_bough(fg_ctx, cx, cy, rx, ry, dark_col, mid_col, lit_col, rng)

    # Bottom corner dark fern fronds
    draw_fern(fg_ctx, 30, H + 15, 290, -54, 42, dark_col, mid_col)
    draw_fern(fg_ctx, 180, H + 25, 245, -72, 34, dark_col, mid_col)
    draw_fern(fg_ctx, W - 25, H + 15, 295, -126, 42, dark_col, mid_col)
    draw_fern(fg_ctx, W - 185, H + 25, 250, -108, 34, dark_col, mid_col)


def render_forest(out_path: str):
    rng = random.Random(202602)
    base_surf, ctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    fg_surf, fgctx = make_surface(W, H)

    draw_forest_sky_and_mist(ctx, gctx)

    pts_ridge = [(0, 700)]
    for x in range(0, W + 40, 32):
        y = 555 - 38 * math.sin(x * 0.0024 + 0.8) - 22 * math.cos(x * 0.0058)
        pts_ridge.append((x, y))
    pts_ridge.append((W, 700))
    fill_poly(ctx, pts_ridge, hex_rgb("#7FA99A"), 0.72)

    for tx in range(30, W, 62):
        h = rng.uniform(220, 390)
        if 560 < tx < 1080:
            h *= 0.65
        draw_pine_silhouette(ctx, tx + rng.uniform(-18, 18), 675, h, h * 0.30, hex_rgb("#64958A"), 0.68, rng)

    m1 = cairo.LinearGradient(0, 420, 0, 720)
    m1.add_color_stop_rgba(0.0, *hex_rgb("#E3F0C8"), 0.0)
    m1.add_color_stop_rgba(0.6, *hex_rgb("#CBE4C6"), 0.42)
    m1.add_color_stop_rgba(1.0, *hex_rgb("#A9D2BE"), 0.62)
    ctx.set_source(m1)
    ctx.rectangle(0, 420, W, 300)
    ctx.fill()

    for tx in range(10, W + 20, 86):
        if 680 < tx < 1090:
            continue
        h = rng.uniform(340, 560)
        draw_pine_silhouette(ctx, tx + rng.uniform(-22, 22), 705, h, h * 0.34, hex_rgb("#3C7066"), 0.85, rng)

    m2 = cairo.LinearGradient(0, 480, 0, 735)
    m2.add_color_stop_rgba(0.0, *hex_rgb("#F4EDC1"), 0.0)
    m2.add_color_stop_rgba(0.75, *hex_rgb("#D2E6BF"), 0.38)
    m2.add_color_stop_rgba(1.0, *hex_rgb("#9EC6AE"), 0.25)
    ctx.set_source(m2)
    ctx.rectangle(0, 480, W, 255)
    ctx.fill()

    draw_forest_stream(ctx, gctx, rng)
    draw_deer_silhouette(ctx, 1185.0, 738.0, sc=0.94)

    hero_trees = [
        (165, 835, 62, 860, 24, 0.10),
        (375, 760, 46, 790, -18, 0.25),
        (535, 712, 34, 710, 14, 0.42),
        (1375, 718, 36, 725, -16, 0.40),
        (1535, 768, 48, 810, 20, 0.22),
        (1755, 845, 64, 880, -24, 0.08),
    ]
    for bx, by, tw, th, ln, dt in hero_trees:
        draw_hero_ancient_tree(ctx, bx, by, tw, th, ln, dt, rng)

    draw_wildflowers_and_ferns(ctx, rng)
    draw_god_rays_and_motes(ctx, gctx, rng)

    base_rgb = surface_to_premul_rgba_f32(base_surf)[:, :, :3]
    lit = add_bloom(base_rgb, glow_surf, layers=((7.0, 0.48), (24.0, 0.42), (62.0, 0.32)))

    draw_foreground_canopy_frame(fgctx, rng)
    comp = composite_premul_over(lit, fg_surf, blur_radius=4.2, opacity=0.95)

    final_rgb = apply_film_grade(
        comp,
        vignette_strength=0.24,
        grain_sigma=0.007,
        contrast=1.05,
        saturation=1.09,
        warm_highlights=(1.04, 1.01, 0.94),
        cool_shadows=(0.94, 0.99, 1.03),
        seed=202,
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(final_rgb, out_path)
    print(f"Saved forest artwork -> {out_path}")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khu_rung.png")
    render_forest(out)
