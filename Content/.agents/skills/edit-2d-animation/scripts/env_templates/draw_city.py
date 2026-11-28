"""Procedural 1920x1080 illustration: Twilight Riverside Metropolis (Thanh Pho) — Refined Edition."""

import math
import os
import random
import cairo
import numpy as np

from render_utils import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, adjust_rgb,
    make_surface, surface_to_premul_rgba_f32, blur_rgba_f32,
    add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    rounded_rect, draw_soft_glow_circle, fill_poly, stroke_poly,
)


WATER_Y = 702.0
SUN_X = 690.0
SUN_Y = 670.0


def draw_painterly_cloud_ribbon(ctx: cairo.Context, cx: float, cy: float, width: float, height: float, top_rgb, bot_rgb, rim_rgb, alpha: float, rng: random.Random):
    """Organic stratocumulus sunset cloud ribbon with sculpted billowing top & flat glowing base."""
    x0 = cx - width * 0.5
    x1 = cx + width * 0.5
    steps = 11
    top_pts = []
    for i in range(steps + 1):
        u = i / steps
        px = lerp(x0, x1, u)
        env = math.sin(u * math.pi) ** 0.72
        billow = (
            0.55
            + 0.28 * math.sin(u * math.pi * 4.0 + rng.uniform(-0.3, 0.3))
            + 0.17 * math.cos(u * math.pi * 7.0)
        )
        py = cy - height * env * max(0.25, billow)
        top_pts.append((px, py))

    # Flat slightly undulating underside
    bot_pts = []
    for i in range(steps, -1, -1):
        u = i / steps
        px = lerp(x0, x1, u)
        env = math.sin(u * math.pi) ** 0.55
        py = cy + height * 0.14 * env + math.sin(u * math.pi * 3.0) * 3.0
        bot_pts.append((px, py))

    def trace_cloud():
        ctx.new_path()
        ctx.move_to(*top_pts[0])
        for i in range(len(top_pts) - 1):
            p0 = top_pts[i]
            p1 = top_pts[i + 1]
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
    trace_cloud()
    ctx.set_source(g)
    ctx.fill()


def draw_twilight_sky_and_clouds(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    # Rich sunset-to-twilight sky gradient
    sky = cairo.LinearGradient(0, 0, 0, WATER_Y + 20)
    sky.add_color_stop_rgb(0.00, *hex_rgb("#070F26"))
    sky.add_color_stop_rgb(0.24, *hex_rgb("#141C44"))
    sky.add_color_stop_rgb(0.48, *hex_rgb("#35285A"))
    sky.add_color_stop_rgb(0.68, *hex_rgb("#883C60"))
    sky.add_color_stop_rgb(0.84, *hex_rgb("#DC6C55"))
    sky.add_color_stop_rgb(0.95, *hex_rgb("#F7A95C"))
    sky.add_color_stop_rgb(1.00, *hex_rgb("#FFE19C"))
    ctx.rectangle(0, 0, W, WATER_Y + 20)
    ctx.set_source(sky)
    ctx.fill()

    # Warm radial solar glow hugging the horizon at SUN_X
    sun_haze = cairo.RadialGradient(SUN_X, SUN_Y, 10, SUN_X, SUN_Y, 780)
    sun_haze.add_color_stop_rgba(0.00, *hex_rgb("#FFF4CC"), 0.88)
    sun_haze.add_color_stop_rgba(0.22, *hex_rgb("#FFB668"), 0.48)
    sun_haze.add_color_stop_rgba(0.56, *hex_rgb("#E2625C"), 0.16)
    sun_haze.add_color_stop_rgba(1.00, *hex_rgb("#35285A"), 0.0)
    ctx.set_source(sun_haze)
    ctx.rectangle(0, 0, W, WATER_Y + 20)
    ctx.fill()
    draw_soft_glow_circle(gctx, SUN_X, SUN_Y - 8, 350, hex_rgb("#FFB566"), 0.44)

    # Crisp twilight stars in upper sky
    for _ in range(150):
        sx = rng.uniform(24, W - 24)
        sy = rng.uniform(16, 340)
        fade = clamp(1.0 - (sy / 350.0) ** 1.35)
        rad = rng.uniform(0.7, 2.0) * (0.55 + 0.45 * fade)
        a = rng.uniform(0.32, 0.96) * fade
        col = rng.choice([hex_rgb("#FFFFFF"), hex_rgb("#DDE9FF"), hex_rgb("#FFEED6")])
        ctx.set_source_rgba(col[0], col[1], col[2], a)
        ctx.arc(sx, sy, rad, 0, 2 * math.pi)
        ctx.fill()
        if rad > 1.7 and fade > 0.48:
            ctx.set_source_rgba(1.0, 0.98, 0.95, a * 0.6)
            ctx.set_line_width(0.8)
            ctx.move_to(sx - rad * 3.4, sy)
            ctx.line_to(sx + rad * 3.4, sy)
            ctx.move_to(sx, sy - rad * 3.4)
            ctx.line_to(sx, sy + rad * 3.4)
            ctx.stroke()
            draw_soft_glow_circle(gctx, sx, sy, 8.0, col, a * 0.4)

    # Clean, razor-sharp crescent moon placed openly in upper-right twilight (clear of spires & branches!)
    mx, my, mr = 1285.0, 132.0, 30.0
    draw_soft_glow_circle(gctx, mx, my, 130.0, hex_rgb("#CFE3FF"), 0.22)
    draw_soft_glow_circle(gctx, mx, my, 46.0, hex_rgb("#FFF8DE"), 0.50)

    moon_surf, mctx = make_surface(120, 120)
    mcx, mcy = 60.0, 60.0
    # Lit warm silver-cream disc
    mctx.set_source_rgb(*hex_rgb("#FFF8DF"))
    mctx.arc(mcx, mcy, mr, 0, 2 * math.pi)
    mctx.fill()
    # Subtract shadow disc cleanly with OPERATOR_CLEAR (zero dark halo or edge seam!)
    mctx.set_operator(cairo.OPERATOR_CLEAR)
    mctx.arc(mcx - 11.5, mcy - 6.5, mr * 0.94, 0, 2 * math.pi)
    mctx.fill()
    # Faint subtle earthshine glow inside dark half
    mctx.set_operator(cairo.OPERATOR_DEST_OVER)
    mctx.set_source_rgba(*hex_rgb("#88A3D8"), 0.14)
    mctx.arc(mcx, mcy, mr * 0.98, 0, 2 * math.pi)
    mctx.fill()

    ctx.set_source_surface(moon_surf, mx - mcx, my - mcy)
    ctx.paint()

    # Soft painterly cloud layer drawn onto a dedicated surface and lightly blurred for silky atmosphere!
    c_surf, cctx = make_surface(W, H)
    cloud_specs = [
        # High wispy twilight cirrus
        (420, 225, 580, 42, "#241E4C", "#4E3462", "#C9726A", 0.50),
        (980, 200, 660, 46, "#1F1B46", "#442E5C", "#B4626A", 0.45),
        (1460, 250, 520, 38, "#1D1B44", "#3B2B56", "#9A5468", 0.42),
        # Mid sweeping stratocumulus lit apricot-gold underneath
        (300, 345, 540, 58, "#3B2754", "#824162", "#F49A64", 0.72),
        (820, 330, 680, 64, "#362652", "#7C3F62", "#F7A668", 0.75),
        (1340, 348, 560, 52, "#2C224C", "#65375C", "#DE8264", 0.64),
        # Low fiery sunset horizon clouds
        (560, 452, 620, 46, "#5C315A", "#C45B5C", "#FFCA7A", 0.80),
        (1060, 460, 580, 42, "#512E56", "#B3545E", "#FFB970", 0.74),
        (760, 522, 660, 32, "#7C3D5C", "#E0755A", "#FFDA8B", 0.72),
    ]
    for cx, cy, cw, ch, ctop, cbot, crim, a in cloud_specs:
        draw_painterly_cloud_ribbon(cctx, cx, cy, cw, ch, hex_rgb(ctop), hex_rgb(cbot), hex_rgb(crim), a, rng)

    return c_surf


def draw_distant_mountains(ctx: cairo.Context):
    pts1 = [(0, WATER_Y)]
    for x in range(0, W + 40, 24):
        y = (
            WATER_Y - 78
            - 44 * math.sin(x * 0.0028 + 0.4)
            - 26 * math.sin(x * 0.0067 + 1.9)
            - 12 * math.cos(x * 0.013)
        )
        pts1.append((x, y))
    pts1.append((W, WATER_Y))
    g1 = cairo.LinearGradient(0, WATER_Y - 165, 0, WATER_Y)
    g1.add_color_stop_rgba(0.0, *hex_rgb("#48335F"), 0.70)
    g1.add_color_stop_rgba(1.0, *hex_rgb("#9B5868"), 0.58)
    ctx.new_path()
    ctx.move_to(*pts1[0])
    for px, py in pts1[1:]:
        ctx.line_to(px, py)
    ctx.close_path()
    ctx.set_source(g1)
    ctx.fill()


def draw_building_windows(ctx: cairo.Context, gctx: cairo.Context, x: float, y: float, w: float, h: float, style: str, depth: int, rng: random.Random):
    margin_x = max(4.0, w * 0.09)
    margin_top = max(8.0, min(22.0, h * 0.06))
    margin_bot = 10.0
    usable_w = w - 2 * margin_x
    usable_h = h - margin_top - margin_bot
    if usable_w < 8 or usable_h < 12:
        return

    warm_pal = [hex_rgb("#FFE6A3"), hex_rgb("#FFCA70"), hex_rgb("#FFB057"), hex_rgb("#FFF4D4"), hex_rgb("#FFD482")]
    cool_pal = [hex_rgb("#9EE7FF"), hex_rgb("#6ECBF5"), hex_rgb("#D8F5FF")]

    if style == "ribbon":
        row_h = 6.5 if depth == 2 else 4.5
        gap_y = 6.0 if depth == 2 else 4.5
        step_y = row_h + gap_y
        ny = int(usable_h // step_y)
        for r in range(ny):
            ry = y + margin_top + r * step_y
            ctx.set_source_rgba(0.04, 0.07, 0.14, 0.35)
            ctx.rectangle(x + margin_x * 0.5, ry, w - margin_x, row_h)
            ctx.fill()
            n_seg = max(3, int(usable_w // (16 if depth == 2 else 11)))
            seg_w = usable_w / n_seg
            floor_bias = rng.uniform(0.18, 0.65)
            for s in range(n_seg):
                if rng.random() < floor_bias:
                    sx = x + margin_x + s * seg_w + 1.0
                    sw = max(2.0, seg_w - 2.4)
                    col = rng.choice(cool_pal if rng.random() < 0.24 else warm_pal)
                    a = rng.uniform(0.55, 0.96) * (0.72 if depth == 1 else 1.0)
                    ctx.set_source_rgba(col[0], col[1], col[2], a)
                    ctx.rectangle(sx, ry + 0.5, sw, row_h - 1.0)
                    ctx.fill()
                    if a > 0.78 and depth == 2:
                        gctx.set_source_rgba(col[0], col[1], col[2], a * 0.55)
                        gctx.rectangle(sx, ry, sw, row_h)
                        gctx.fill()
    elif style == "vertical_fins":
        col_w = 5.5 if depth == 2 else 3.8
        gap_x = 5.5 if depth == 2 else 4.2
        step_x = col_w + gap_x
        nx = int(usable_w // step_x)
        row_h = 8.0 if depth == 2 else 5.5
        step_y = row_h + 4.5
        ny = int(usable_h // step_y)
        for c in range(nx):
            cx = x + margin_x + c * step_x
            ctx.set_source_rgba(0.55, 0.65, 0.85, 0.08)
            ctx.rectangle(cx - 1.2, y + margin_top, 1.0, usable_h)
            ctx.fill()
            for r in range(ny):
                if rng.random() < (0.38 if depth == 2 else 0.26):
                    ry = y + margin_top + r * step_y
                    col = rng.choice(cool_pal if rng.random() < 0.30 else warm_pal)
                    a = rng.uniform(0.5, 0.95) * (0.70 if depth == 1 else 1.0)
                    ctx.set_source_rgba(col[0], col[1], col[2], a)
                    ctx.rectangle(cx, ry, col_w, row_h)
                    ctx.fill()
                    if a > 0.76 and depth == 2:
                        gctx.set_source_rgba(col[0], col[1], col[2], a * 0.52)
                        gctx.rectangle(cx, ry, col_w, row_h)
                        gctx.fill()
    else:
        win_w = 7.0 if depth == 2 else 4.2
        win_h = 9.0 if depth == 2 else 5.4
        gap_x = 6.0 if depth == 2 else 4.0
        gap_y = 6.5 if depth == 2 else 4.5
        nx = max(1, int((usable_w + gap_x) // (win_w + gap_x)))
        ny = max(1, int((usable_h + gap_y) // (win_h + gap_y)))
        grid_w = nx * win_w + (nx - 1) * gap_x
        ox = x + (w - grid_w) * 0.5
        for r in range(ny):
            ry = y + margin_top + r * (win_h + gap_y)
            floor_prob = rng.uniform(0.22, 0.62)
            for c in range(nx):
                rx = ox + c * (win_w + gap_x)
                if rng.random() < floor_prob:
                    col = rng.choice(cool_pal if rng.random() < 0.16 else warm_pal)
                    a = rng.uniform(0.55, 0.96) * (0.68 if depth == 1 else 1.0)
                    ctx.set_source_rgba(col[0], col[1], col[2], a)
                    ctx.rectangle(rx, ry, win_w, win_h)
                    ctx.fill()
                    if a > 0.78 and depth == 2:
                        gctx.set_source_rgba(col[0], col[1], col[2], a * 0.58)
                        gctx.rectangle(rx, ry, win_w, win_h)
                        gctx.fill()
                else:
                    ctx.set_source_rgba(0.24, 0.28, 0.46, 0.24)
                    ctx.rectangle(rx, ry, win_w, win_h)
                    ctx.fill()


def draw_skyscraper(ctx: cairo.Context, gctx: cairo.Context, x: float, w: float, h: float, depth: int, crown: str, win_style: str, rng: random.Random, neon_accent=None):
    y = WATER_Y - h
    center_x = x + w * 0.5
    side_w = max(8.0, min(26.0, w * 0.22))
    sun_side_left = center_x > SUN_X

    if depth == 0:
        body_top, body_bot, side_col, rim_col, rim_a = hex_rgb("#2A2652"), hex_rgb("#4B345E"), hex_rgb("#1E1D42"), hex_rgb("#EE8C67"), 0.28
    elif depth == 1:
        body_top, body_bot, side_col, rim_col, rim_a = hex_rgb("#1A2044"), hex_rgb("#312A52"), hex_rgb("#111734"), hex_rgb("#F7A266"), 0.42
    else:
        body_top, body_bot, side_col, rim_col, rim_a = hex_rgb("#111834"), hex_rgb("#1F2445"), hex_rgb("#0A0F24"), hex_rgb("#FFBC72"), 0.68

    bg = cairo.LinearGradient(x, y, x, WATER_Y)
    bg.add_color_stop_rgb(0.0, *body_top)
    bg.add_color_stop_rgb(1.0, *body_bot)

    if crown == "slant_l":
        sl = min(45.0, w * 0.45)
        pts = [(x, y + sl), (x + w, y), (x + w, WATER_Y), (x, WATER_Y)]
        ctx.new_path()
        ctx.move_to(*pts[0])
        for px, py in pts[1:]:
            ctx.line_to(px, py)
        ctx.close_path()
        ctx.set_source(bg)
        ctx.fill()
        win_y, win_h = y + sl + 4, h - sl - 4
        spire_x, spire_y = x + w - 8, y
    elif crown == "slant_r":
        sl = min(45.0, w * 0.45)
        pts = [(x, y), (x + w, y + sl), (x + w, WATER_Y), (x, WATER_Y)]
        ctx.new_path()
        ctx.move_to(*pts[0])
        for px, py in pts[1:]:
            ctx.line_to(px, py)
        ctx.close_path()
        ctx.set_source(bg)
        ctx.fill()
        win_y, win_h = y + sl + 4, h - sl - 4
        spire_x, spire_y = x + 8, y
    elif crown == "stepped":
        ctx.rectangle(x, y + 36, w, h - 36)
        ctx.set_source(bg)
        ctx.fill()
        w1 = w * 0.72
        ctx.rectangle(x + (w - w1) * 0.5, y + 14, w1, 26)
        ctx.set_source(bg)
        ctx.fill()
        w2 = w * 0.42
        ctx.rectangle(x + (w - w2) * 0.5, y - 6, w2, 22)
        ctx.set_source(bg)
        ctx.fill()
        if depth == 2:
            ctx.set_source_rgba(*hex_rgb("#FFD484"), 0.85)
            ctx.rectangle(x + (w - w1) * 0.5, y + 14, w1, 3.0)
            ctx.fill()
            gctx.set_source_rgba(*hex_rgb("#FFC464"), 0.7)
            gctx.rectangle(x + (w - w1) * 0.5, y + 13, w1, 4.5)
            gctx.fill()
        win_y, win_h = y + 40, h - 40
        spire_x, spire_y = x + w * 0.5, y - 6
    elif crown == "dome":
        ctx.rectangle(x, y + 18, w, h - 18)
        ctx.set_source(bg)
        ctx.fill()
        ctx.save()
        ctx.translate(x + w * 0.5, y + 20)
        ctx.scale(w * 0.44, 24.0)
        ctx.arc(0, 0, 1.0, math.pi, 2 * math.pi)
        ctx.close_path()
        ctx.restore()
        ctx.set_source_rgb(*body_top)
        ctx.fill()
        win_y, win_h = y + 24, h - 24
        spire_x, spire_y = x + w * 0.5, y - 4
    else:
        ctx.rectangle(x, y, w, h)
        ctx.set_source(bg)
        ctx.fill()
        pw = w * rng.uniform(0.35, 0.58)
        ph = rng.uniform(8, 18)
        px = x + rng.uniform(0.1, 0.85 - pw / w) * w
        ctx.set_source_rgb(*adjust_rgb(body_top, 0.85))
        ctx.rectangle(px, y - ph, pw, ph)
        ctx.fill()
        win_y, win_h = y + 6, h - 6
        spire_x, spire_y = px + pw * 0.5, y - ph

    if sun_side_left:
        ctx.set_source_rgba(side_col[0], side_col[1], side_col[2], 0.72)
        ctx.rectangle(x + w - side_w * 0.55, win_y - 4, side_w * 0.55, WATER_Y - (win_y - 4))
        ctx.fill()
        rg = cairo.LinearGradient(x, 0, x + 7.5, 0)
        rg.add_color_stop_rgba(0.0, rim_col[0], rim_col[1], rim_col[2], rim_a)
        rg.add_color_stop_rgba(1.0, rim_col[0], rim_col[1], rim_col[2], 0.0)
        ctx.set_source(rg)
        ctx.rectangle(x, win_y - 6, 7.5, WATER_Y - (win_y - 6))
        ctx.fill()
    else:
        ctx.set_source_rgba(side_col[0], side_col[1], side_col[2], 0.72)
        ctx.rectangle(x, win_y - 4, side_w * 0.55, WATER_Y - (win_y - 4))
        ctx.fill()
        rg = cairo.LinearGradient(x + w - 7.5, 0, x + w, 0)
        rg.add_color_stop_rgba(0.0, rim_col[0], rim_col[1], rim_col[2], 0.0)
        rg.add_color_stop_rgba(1.0, rim_col[0], rim_col[1], rim_col[2], rim_a)
        ctx.set_source(rg)
        ctx.rectangle(x + w - 7.5, win_y - 6, 7.5, WATER_Y - (win_y - 6))
        ctx.fill()

    if depth == 2 and win_style in ("ribbon", "vertical_fins"):
        sheen = cairo.LinearGradient(x, win_y, x + w, WATER_Y)
        sheen.add_color_stop_rgba(0.0, *hex_rgb("#FFAE6D"), 0.14 if not sun_side_left else 0.09)
        sheen.add_color_stop_rgba(0.45, *hex_rgb("#7E5A9B"), 0.08)
        sheen.add_color_stop_rgba(1.0, *hex_rgb("#1A355E"), 0.04)
        ctx.set_source(sheen)
        ctx.rectangle(x + 2, win_y, w - 4, WATER_Y - win_y)
        ctx.fill()

    if depth >= 1:
        draw_building_windows(ctx, gctx, x, win_y, w - (side_w * 0.45 if sun_side_left else 0), win_h, win_style, depth, rng)

    if h > 270 and rng.random() < (0.72 if depth == 2 else 0.35):
        sp_h = rng.uniform(36, 95) if h > 360 else rng.uniform(22, 48)
        ctx.set_source_rgba(*adjust_rgb(body_top, 1.15), 0.9)
        ctx.set_line_width(2.2 if depth == 2 else 1.4)
        ctx.move_to(spire_x, spire_y)
        ctx.line_to(spire_x, spire_y - sp_h)
        ctx.stroke()
        ctx.set_source_rgb(*hex_rgb("#FF4B5C"))
        ctx.arc(spire_x, spire_y - sp_h, 2.8 if depth == 2 else 1.8, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, spire_x, spire_y - sp_h, 16.0 if depth == 2 else 9.0, hex_rgb("#FF3B52"), 0.85)

    if neon_accent and depth == 2:
        nc = hex_rgb(neon_accent)
        ny = win_y + 10
        ctx.set_source_rgba(nc[0], nc[1], nc[2], 0.95)
        ctx.rectangle(x + 5, ny, w - 10, 3.2)
        ctx.fill()
        gctx.set_source_rgba(nc[0], nc[1], nc[2], 0.85)
        gctx.rectangle(x + 3, ny - 1, w - 6, 5.5)
        gctx.fill()


def draw_suspension_bridge(ctx: cairo.Context, gctx: cairo.Context):
    deck_y = WATER_Y - 34.0
    x_start, x_end = 520.0, 1465.0
    t1_x, t2_x = 775.0, 1185.0
    tower_top_y = WATER_Y - 225.0

    tower_col = hex_rgb("#161C38")
    rim_col = hex_rgb("#F7A266")
    for tx in (t1_x, t2_x):
        for dx in (-11.0, 11.0):
            pts = [
                (tx + dx * 1.45 - 3.5, WATER_Y + 4),
                (tx + dx * 0.65 - 2.6, tower_top_y),
                (tx + dx * 0.65 + 2.6, tower_top_y),
                (tx + dx * 1.45 + 3.5, WATER_Y + 4),
            ]
            fill_poly(ctx, pts, tower_col)
            stroke_poly(ctx, [pts[0], pts[1]], rim_col, lw=1.1, alpha=0.45)
        for by in (tower_top_y + 24, tower_top_y + 92, deck_y + 10):
            ctx.set_source_rgb(*tower_col)
            ctx.rectangle(tx - 15, by, 30, 5.5)
            ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#FF5263"))
        ctx.arc(tx, tower_top_y - 4, 2.5, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, tx, tower_top_y - 4, 15.0, hex_rgb("#FF4557"), 0.85)

    ctx.set_source_rgba(*hex_rgb("#242B4F"), 0.92)
    ctx.set_line_width(2.4)
    ctx.move_to(x_start, deck_y)
    ctx.curve_to(x_start + 95, deck_y - 35, t1_x - 65, tower_top_y + 62, t1_x, tower_top_y + 6)
    ctx.curve_to(t1_x + 110, deck_y - 18, t2_x - 110, deck_y - 18, t2_x, tower_top_y + 6)
    ctx.curve_to(t2_x + 65, tower_top_y + 62, x_end - 95, deck_y - 35, x_end, deck_y)
    ctx.stroke()

    def cable_y(x):
        if x < t1_x:
            u = (x - x_start) / (t1_x - x_start)
            return lerp(deck_y, tower_top_y + 6, u ** 1.65)
        elif x <= t2_x:
            u = (x - t1_x) / (t2_x - t1_x)
            sag = 4.0 * u * (1.0 - u)
            return lerp(tower_top_y + 6, deck_y - 26, sag)
        else:
            u = (x - t2_x) / (x_end - t2_x)
            return lerp(tower_top_y + 6, deck_y, 1.0 - (1.0 - u) ** 1.65)

    ctx.set_line_width(0.85)
    for x in range(int(x_start + 18), int(x_end - 12), 18):
        cy = cable_y(x)
        ctx.set_source_rgba(*hex_rgb("#353F6B"), 0.55)
        ctx.move_to(x, cy)
        ctx.line_to(x, deck_y)
        ctx.stroke()
        ctx.set_source_rgba(*hex_rgb("#FFE19C"), 0.85)
        ctx.arc(x, cy, 1.5, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, x, cy, 6.0, hex_rgb("#FFBF62"), 0.45)

    ctx.set_source_rgb(*hex_rgb("#10162E"))
    ctx.rectangle(x_start, deck_y, x_end - x_start, 8.5)
    ctx.fill()

    for x in range(int(x_start + 12), int(x_end - 12), 26):
        ctx.set_source_rgb(*hex_rgb("#FFF0C2"))
        ctx.arc(x, deck_y - 1.5, 1.8, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, x, deck_y - 1.5, 10.0, hex_rgb("#FFBA5A"), 0.55)
    ctx.set_source_rgba(*hex_rgb("#FF5A52"), 0.72)
    ctx.set_line_width(1.6)
    ctx.move_to(x_start + 20, deck_y + 3.0)
    ctx.line_to(x_end - 20, deck_y + 3.0)
    ctx.stroke()


def draw_skyline_layers(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    x = -20.0
    while x < W + 20:
        bw = rng.uniform(36, 84)
        bh = rng.uniform(95, 255)
        if 640 < x + bw * 0.5 < 1240:
            bh *= rng.uniform(0.45, 0.72)
        draw_skyscraper(ctx, gctx, x, bw, bh, depth=0, crown=rng.choice(["flat", "stepped", "slant_l"]), win_style="grid", rng=rng)
        x += bw * rng.uniform(0.76, 0.98)

    haze0 = cairo.LinearGradient(0, WATER_Y - 260, 0, WATER_Y)
    haze0.add_color_stop_rgba(0.0, *hex_rgb("#9E5468"), 0.0)
    haze0.add_color_stop_rgba(0.75, *hex_rgb("#D87B64"), 0.24)
    haze0.add_color_stop_rgba(1.0, *hex_rgb("#F7B36D"), 0.38)
    ctx.set_source(haze0)
    ctx.rectangle(0, WATER_Y - 260, W, 260)
    ctx.fill()

    mid_specs = [
        (-10, 78, 285, "flat", "grid"), (60, 68, 345, "stepped", "ribbon"),
        (122, 82, 260, "slant_r", "vertical_fins"), (198, 72, 395, "stepped", "ribbon"),
        (264, 65, 310, "dome", "grid"), (325, 76, 360, "slant_l", "vertical_fins"),
        (398, 62, 240, "flat", "grid"), (456, 74, 290, "stepped", "ribbon"),
        (526, 56, 175, "flat", "grid"), (588, 52, 118, "flat", "grid"),
        (652, 48, 92, "flat", "grid"), (845, 58, 128, "stepped", "ribbon"),
        (912, 46, 102, "flat", "grid"), (1035, 55, 115, "flat", "ribbon"),
        (1105, 62, 148, "slant_l", "vertical_fins"), (1248, 72, 270, "flat", "grid"),
        (1312, 80, 365, "slant_l", "ribbon"), (1386, 68, 310, "stepped", "vertical_fins"),
        (1448, 86, 430, "stepped", "ribbon"), (1528, 74, 345, "slant_r", "vertical_fins"),
        (1596, 82, 388, "dome", "grid"), (1672, 70, 295, "flat", "ribbon"),
        (1736, 88, 355, "stepped", "vertical_fins"), (1816, 115, 280, "flat", "grid"),
    ]
    for bx, bw, bh, cr, ws in mid_specs:
        draw_skyscraper(ctx, gctx, bx, bw, bh, depth=1, crown=cr, win_style=ws, rng=rng)

    haze1 = cairo.LinearGradient(0, WATER_Y - 140, 0, WATER_Y)
    haze1.add_color_stop_rgba(0.0, *hex_rgb("#F39A62"), 0.0)
    haze1.add_color_stop_rgba(1.0, *hex_rgb("#FFBF76"), 0.25)
    ctx.set_source(haze1)
    ctx.rectangle(0, WATER_Y - 140, W, 140)
    ctx.fill()

    draw_suspension_bridge(ctx, gctx)

    hero_specs = [
        (-15, 92, 415, "slant_r", "ribbon", "#54E0FF"),
        (72, 86, 495, "stepped", "vertical_fins", "#FFD174"),
        (152, 74, 330, "flat", "grid", None),
        (220, 96, 455, "slant_l", "ribbon", "#FF8C66"),
        (310, 68, 290, "dome", "grid", None),
        (372, 84, 375, "stepped", "vertical_fins", "#6EE7FF"),
        (450, 66, 225, "flat", "grid", None),
        (1345, 76, 310, "slant_l", "vertical_fins", "#64DFFF"),
        (1416, 94, 470, "stepped", "ribbon", "#FFD479"),
        (1504, 78, 360, "flat", "grid", None),
        (1576, 102, 525, "slant_l", "ribbon", "#FF788B"),
        (1672, 84, 395, "stepped", "vertical_fins", "#6BE8FF"),
        (1750, 92, 445, "slant_r", "ribbon", "#FFCA6B"),
        (1836, 100, 350, "flat", "grid", None),
    ]
    for bx, bw, bh, cr, ws, neon in hero_specs:
        draw_skyscraper(ctx, gctx, bx, bw, bh, depth=2, crown=cr, win_style=ws, rng=rng, neon_accent=neon)

    ctx.set_source_rgb(*hex_rgb("#0C1226"))
    ctx.rectangle(0, WATER_Y - 8, W, 10)
    ctx.fill()
    for lx in range(18, W, 38):
        if 565 < lx < 1315 and rng.random() < 0.45:
            continue
        col = hex_rgb("#FFD98A") if rng.random() < 0.78 else hex_rgb("#7BE6FF")
        ctx.set_source_rgba(col[0], col[1], col[2], 0.92)
        ctx.arc(lx, WATER_Y - 5, 2.2, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, lx, WATER_Y - 5, 13.0, col, 0.52)


def synthesize_water_reflection(sky_city_rgb: np.ndarray, water_y: int) -> np.ndarray:
    out = sky_city_rgb.copy()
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
        np.sin(yy * 0.34 + xx * 0.014) * 0.55
        + np.sin(yy * 0.72 - xx * 0.029 + 1.4) * 0.30
        + np.sin(yy * 1.45 + xx * 0.055 + 2.7) * 0.15
    ) * amp_x

    amp_y = 0.7 + 4.0 * (t_depth[:, None] ** 1.1)
    ripple_y = np.sin(yy * 0.52 + xx * 0.021) * amp_y

    sample_x = np.clip((xx + ripple_x).astype(np.int32), 0, w - 1)
    sample_y = np.clip((src_y_base[:, None] + ripple_y).astype(np.int32), 0, water_y - 1)

    refl = sky_city_rgb[sample_y, sample_x]
    refl_blur = blur_rgba_f32(refl, radius=2.4)
    refl = refl * 0.55 + refl_blur * 0.45

    near_col = np.array(hex_rgb("#071226"), dtype=np.float32)
    far_col = np.array(hex_rgb("#1C2748"), dtype=np.float32)
    base_water = far_col[None, None, :] * (1.0 - t_depth[:, None, None]) + near_col[None, None, :] * t_depth[:, None, None]

    luma = 0.299 * refl[:, :, 0:1] + 0.587 * refl[:, :, 1:2] + 0.114 * refl[:, :, 2:3]
    refl_strength = 0.68 * (1.0 - 0.32 * t_depth[:, None, None]) + 0.30 * np.clip((luma - 0.42) * 2.2, 0.0, 1.0)
    water = base_water * (1.0 - refl_strength) + refl * refl_strength * 0.96

    crest = np.maximum(0.0, np.sin(yy * 0.48 + np.sin(xx * 0.018) * 3.5) * np.sin(yy * 0.19 - xx * 0.008))[:, :, None]
    sun_band = np.exp(-((xx - SUN_X) / 240.0) ** 2) * (1.0 - 0.55 * t_depth[:, None])
    sun_shimmer = (crest ** 3.0) * sun_band[:, :, None] * np.array(hex_rgb("#FFCE82"), dtype=np.float32) * 0.68
    light_shimmer = (crest ** 2.2) * np.clip((luma - 0.48) * 2.5, 0.0, 1.0) * refl * 0.62

    water = np.clip(water + sun_shimmer + light_shimmer, 0.0, 1.0)
    shore_fade = np.clip(ys / 10.0, 0.0, 1.0)[:, None, None]
    water = water * (0.45 + 0.55 * shore_fade)

    out[water_y:, :, :] = water
    return out


def draw_water_details_and_promenade(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    # Commuter ferry on the twilight river
    fx, fy = 975.0, 778.0
    for wi in range(1, 5):
        ctx.set_source_rgba(*hex_rgb("#9EC6DF"), 0.22 - wi * 0.04)
        ctx.set_line_width(1.6)
        ctx.move_to(fx - 38, fy + 8)
        ctx.curve_to(fx - 85 - wi * 24, fy + 10 + wi * 3, fx - 140 - wi * 38, fy + 15 + wi * 7, fx - 185 - wi * 42, fy + 18 + wi * 9)
        ctx.stroke()
    fill_poly(ctx, [(fx - 42, fy + 2), (fx + 46, fy + 2), (fx + 36, fy + 11), (fx - 36, fy + 11)], hex_rgb("#0B1328"))
    fill_poly(ctx, [(fx - 26, fy - 7), (fx + 28, fy - 7), (fx + 34, fy + 2), (fx - 30, fy + 2)], hex_rgb("#182242"))
    for wx in range(-20, 25, 9):
        ctx.set_source_rgb(*hex_rgb("#FFE59B"))
        ctx.rectangle(fx + wx, fy - 4.5, 5.5, 3.8)
        ctx.fill()
        draw_soft_glow_circle(gctx, fx + wx + 2.5, fy - 2.5, 9.0, hex_rgb("#FFBF62"), 0.55)
    for ry in range(16, 46, 5):
        rw = max(8, 34 - ry * 0.5)
        ctx.set_source_rgba(*hex_rgb("#FFCC74"), 0.35 * (1.0 - ry / 48.0))
        ctx.rectangle(fx - rw + math.sin(ry) * 4, fy + ry, rw * 2, 2.0)
        ctx.fill()

    prom_top_l, prom_top_r = 895.0, 948.0

    # Stone sidewalk deck (clipped cleanly so lamp pools never bleed out or clip sharply!)
    ctx.save()
    ctx.new_path()
    ctx.move_to(0, prom_top_l)
    ctx.line_to(W, prom_top_r)
    ctx.line_to(W, H)
    ctx.line_to(0, H)
    ctx.close_path()
    ctx.clip()

    dg = cairo.LinearGradient(0, prom_top_l, 0, H)
    dg.add_color_stop_rgb(0.0, *hex_rgb("#1D233D"))
    dg.add_color_stop_rgb(0.45, *hex_rgb("#13182D"))
    dg.add_color_stop_rgb(1.0, *hex_rgb("#0B0F1E"))
    ctx.set_source(dg)
    ctx.rectangle(0, prom_top_l - 10, W, H - prom_top_l + 20)
    ctx.fill()

    for i in range(1, 24):
        u = i / 24.0
        tx = lerp(-80, W + 80, u)
        ty = lerp(prom_top_l, prom_top_r, clamp(tx / W))
        bx = tx + (tx - W * 0.42) * 0.55
        ctx.set_source_rgba(0.32, 0.38, 0.58, 0.14)
        ctx.set_line_width(1.2)
        ctx.move_to(tx, ty)
        ctx.line_to(bx, H)
        ctx.stroke()

    # Smooth feather-edge warm light pools on stone paving under each streetlamp
    lamp_positions = [195.0, 620.0, 1275.0, 1710.0]
    for lx in lamp_positions:
        u = lx / W
        base_y = lerp(prom_top_l + 2, prom_top_r + 2, u)
        scale = 1.08 if lx < 400 or lx > 1500 else 0.90
        ctx.save()
        ctx.translate(lx, base_y + 42)
        ctx.scale(1.9, 0.52)
        pool = cairo.RadialGradient(0, 0, 4, 0, 0, 195 * scale)
        pool.add_color_stop_rgba(0.00, *hex_rgb("#FFCA74"), 0.28)
        pool.add_color_stop_rgba(0.38, *hex_rgb("#F2954B"), 0.13)
        pool.add_color_stop_rgba(0.75, *hex_rgb("#8B4C3B"), 0.03)
        pool.add_color_stop_rgba(1.00, *hex_rgb("#0B0F1E"), 0.0)
        ctx.set_source(pool)
        ctx.arc(0, 0, 200 * scale, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    ctx.restore()

    # Stone coping ledge
    fill_poly(ctx, [(0, prom_top_l - 12), (W, prom_top_r - 12), (W, prom_top_r + 12), (0, prom_top_l + 12)], hex_rgb("#242B49"))
    stroke_poly(ctx, [(0, prom_top_l - 12), (W, prom_top_r - 12)], hex_rgb("#C28A72"), lw=2.2, alpha=0.52)

    # Ornate wrought-iron promenade railing
    rail_h = 62.0
    rail_top_l = prom_top_l - 12 - rail_h
    rail_top_r = prom_top_r - 12 - rail_h
    stroke_poly(ctx, [(0, rail_top_l), (W, rail_top_r)], hex_rgb("#101529"), lw=5.0)
    stroke_poly(ctx, [(0, rail_top_l - 1.5), (W, rail_top_r - 1.5)], hex_rgb("#EAA476"), lw=1.3, alpha=0.45)
    stroke_poly(ctx, [(0, rail_top_l + 14), (W, rail_top_r + 14)], hex_rgb("#13182E"), lw=2.4)
    for bx in range(12, W, 28):
        u = bx / W
        y_top = lerp(rail_top_l, rail_top_r, u)
        y_bot = lerp(prom_top_l - 10, prom_top_r - 10, u)
        is_post = (bx % 224) < 28
        ctx.set_source_rgb(*hex_rgb("#0E1325"))
        ctx.set_line_width(5.5 if is_post else 2.2)
        ctx.move_to(bx, y_top)
        ctx.line_to(bx, y_bot)
        ctx.stroke()

    # Vintage double-globe streetlamps
    for lx in lamp_positions:
        u = lx / W
        base_y = lerp(prom_top_l + 2, prom_top_r + 2, u)
        scale = 1.08 if lx < 400 or lx > 1500 else 0.90
        post_h = 245.0 * scale
        top_y = base_y - post_h

        fill_poly(ctx, [
            (lx - 11 * scale, base_y + 12), (lx - 7 * scale, base_y - 38 * scale),
            (lx + 7 * scale, base_y - 38 * scale), (lx + 11 * scale, base_y + 12),
        ], hex_rgb("#0B1020"))
        ctx.set_source_rgb(*hex_rgb("#0D1224"))
        ctx.set_line_width(6.5 * scale)
        ctx.move_to(lx, base_y - 35 * scale)
        ctx.line_to(lx, top_y + 18 * scale)
        ctx.stroke()

        for side in (-1, 1):
            gx = lx + side * 26 * scale
            gy = top_y + 4 * scale
            ctx.set_source_rgb(*hex_rgb("#0D1224"))
            ctx.set_line_width(3.4 * scale)
            ctx.move_to(lx, top_y + 34 * scale)
            ctx.curve_to(lx + side * 18 * scale, top_y + 26 * scale, gx, top_y + 18 * scale, gx, gy + 10 * scale)
            ctx.stroke()
            rad = 12.0 * scale
            ctx.set_source_rgb(*hex_rgb("#FFF6D8"))
            ctx.arc(gx, gy, rad, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(*hex_rgb("#0B1020"))
            ctx.arc(gx, gy - rad * 0.65, rad * 0.72, math.pi, 2 * math.pi)
            ctx.fill()
            draw_soft_glow_circle(gctx, gx, gy, 115.0 * scale, hex_rgb("#FFBA5E"), 0.52)
            draw_soft_glow_circle(gctx, gx, gy, 36.0 * scale, hex_rgb("#FFF3C9"), 0.90)

    # Graceful natural silhouette of couple standing together watching the river sunset
    col = hex_rgb("#0B1022")
    rim = hex_rgb("#F7AE6F")
    # Taller figure on left (long trench coat, slight lean toward railing)
    px, py = 862.0, 964.0
    ctx.set_source_rgb(*col)
    ctx.arc(px, py - 102, 9.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.new_path()
    ctx.move_to(px - 13, py - 89)
    ctx.curve_to(px - 15, py - 94, px + 14, py - 94, px + 14, py - 88)
    ctx.curve_to(px + 16, py - 62, px + 18, py - 42, px + 15, py - 24)
    ctx.line_to(px - 15, py - 24)
    ctx.curve_to(px - 16, py - 45, px - 15, py - 68, px - 13, py - 89)
    ctx.close_path()
    ctx.fill()
    ctx.set_line_width(5.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(px - 5, py - 26)
    ctx.line_to(px - 7, py)
    ctx.move_to(px + 5, py - 26)
    ctx.line_to(px + 6, py)
    ctx.stroke()

    # Companion on right (soft flowing hair silhouette & flared coat)
    qx, qy = 892.0, 966.0
    ctx.set_source_rgb(*col)
    ctx.arc(qx, qy - 91, 8.2, 0, 2 * math.pi)
    ctx.fill()
    # Soft hair silhouette falling to shoulder
    ctx.new_path()
    ctx.move_to(qx - 8, qy - 94)
    ctx.curve_to(qx - 11, qy - 84, qx - 10, qy - 74, qx - 4, qy - 72)
    ctx.line_to(qx + 8, qy - 72)
    ctx.curve_to(qx + 12, qy - 80, qx + 11, qy - 90, qx + 7, qy - 96)
    ctx.close_path()
    ctx.fill()
    # Flowing coat skirt
    ctx.new_path()
    ctx.move_to(qx - 11, qy - 80)
    ctx.curve_to(qx - 11, qy - 84, qx + 11, qy - 84, qx + 11, qy - 80)
    ctx.curve_to(qx + 15, qy - 54, qx + 19, qy - 36, qx + 17, qy - 22)
    ctx.line_to(qx - 16, qy - 22)
    ctx.curve_to(qx - 17, qy - 38, qx - 13, qy - 58, qx - 11, qy - 80)
    ctx.close_path()
    ctx.fill()
    ctx.set_line_width(4.8)
    ctx.move_to(qx - 4, qy - 24)
    ctx.line_to(qx - 5, qy)
    ctx.move_to(qx + 4, qy - 24)
    ctx.line_to(qx + 5, qy)
    ctx.stroke()

    # Subtle warm sunset rim catchlights on shoulders & hair
    ctx.set_source_rgba(*rim, 0.42)
    ctx.set_line_width(1.6)
    ctx.arc(px, py - 102, 9.0, math.pi * 0.78, math.pi * 1.48)
    ctx.stroke()
    ctx.arc(qx, qy - 91, 8.2, math.pi * 0.80, math.pi * 1.42)
    ctx.stroke()

    # Park bench on right promenade
    bx, by = 1455.0, 965.0
    fill_poly(ctx, [(bx, by - 36), (bx + 128, by - 32), (bx + 128, by - 12), (bx, by - 16)], hex_rgb("#11172B"))
    fill_poly(ctx, [(bx - 6, by - 12), (bx + 134, by - 8), (bx + 134, by), (bx - 6, by - 4)], hex_rgb("#19213C"))
    stroke_poly(ctx, [(bx, by - 36), (bx + 128, by - 32)], hex_rgb("#E5A670"), lw=1.4, alpha=0.4)
    for lx in (bx + 12, bx + 114):
        ctx.set_source_rgb(*hex_rgb("#0A0E1D"))
        ctx.set_line_width(5.5)
        ctx.move_to(lx, by - 10)
        ctx.line_to(lx, by + 24)
        ctx.stroke()


def draw_foreground_framing_trees(fg_ctx: cairo.Context, rng: random.Random):
    """Delicate weeping boulevard twigs & individual almond leaves framing top-left & top-right corners cleanly."""
    def branch_cluster(ox, oy, dir_x):
        col = hex_rgb("#080D1C")
        fg_ctx.set_source_rgba(col[0], col[1], col[2], 0.94)
        fg_ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        # Main sweeping bough
        fg_ctx.set_line_width(8.5)
        fg_ctx.move_to(ox, oy)
        fg_ctx.curve_to(ox + dir_x * 80, oy + 14, ox + dir_x * 165, oy + 6, ox + dir_x * 265, oy + 58)
        fg_ctx.stroke()
        # Secondary hanging twigs + individual tapered leaves
        for ti in range(8):
            u = 0.14 + ti * 0.11
            tx = ox + dir_x * (u * 270)
            ty = oy + u * 45 + math.sin(u * 4.0) * 14
            tlen = rng.uniform(55, 118) * (1.15 - 0.55 * u)
            fg_ctx.set_line_width(2.2)
            fg_ctx.move_to(tx, ty)
            fg_ctx.curve_to(tx + dir_x * 16, ty + tlen * 0.45, tx + dir_x * 8, ty + tlen * 0.8, tx + dir_x * 20, ty + tlen)
            fg_ctx.stroke()
            # Tiny individual leaves along hanging willow twig
            for li in range(10):
                lv = (li + 0.5) / 10.0
                lx = tx + dir_x * (12 * lv + rng.uniform(-5, 5))
                ly = ty + lv * tlen
                for side in (-1, 1):
                    fg_ctx.save()
                    fg_ctx.translate(lx + side * 6, ly)
                    fg_ctx.rotate(side * 0.65 + rng.uniform(-0.2, 0.2))
                    fg_ctx.scale(11.0, 3.6)
                    fg_ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                    fg_ctx.restore()
                    fg_ctx.set_source_rgba(col[0], col[1], col[2], rng.uniform(0.76, 0.95))
                    fg_ctx.fill()

    branch_cluster(-15, 22, 1.0)
    branch_cluster(W + 15, 28, -1.0)


def render_city(out_path: str):
    rng = random.Random(202601)
    base_surf, ctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    fg_surf, fgctx = make_surface(W, H)

    # 1. Sky, stars, clean crescent moon & softly blurred painterly sunset clouds
    cloud_surf = draw_twilight_sky_and_clouds(ctx, gctx, rng)
    sky_only_rgb = surface_to_premul_rgba_f32(base_surf)[:, :, :3]
    sky_with_clouds = composite_premul_over(sky_only_rgb, cloud_surf, blur_radius=5.0, opacity=0.92)

    # 2. Render mountains, skyline & bridge on transparent overlay so blurred clouds sit seamlessly behind!
    city_surf, cctx = make_surface(W, H)
    draw_distant_mountains(cctx)
    draw_skyline_layers(cctx, gctx, rng)

    sky_city_rgb = composite_premul_over(sky_with_clouds, city_surf, blur_radius=0.0)
    sky_lit = add_bloom(sky_city_rgb, glow_surf, layers=((5.0, 0.45), (16.0, 0.35), (44.0, 0.25)))

    # 3. Synthesize rippled twilight river reflections
    with_river = synthesize_water_reflection(sky_lit, int(WATER_Y))

    # 4. Foreground ferry, promenade, smooth glowing lamp pools, natural couple & bench
    prom_surf, pctx = make_surface(W, H)
    prom_glow, pgctx = make_surface(W, H)
    draw_water_details_and_promenade(pctx, pgctx, rng)

    comp = composite_premul_over(with_river, prom_surf, blur_radius=0.0)
    comp = add_bloom(comp, prom_glow, layers=((6.0, 0.55), (22.0, 0.45), (56.0, 0.34)))

    # 5. Subtle out-of-focus weeping willow framing branches in extreme top corners
    draw_foreground_framing_trees(fgctx, rng)
    comp = composite_premul_over(comp, fg_surf, blur_radius=2.8, opacity=0.90)

    final_rgb = apply_film_grade(
        comp,
        vignette_strength=0.25,
        grain_sigma=0.0072,
        contrast=1.05,
        saturation=1.08,
        warm_highlights=(1.03, 1.00, 0.96),
        cool_shadows=(0.95, 0.98, 1.04),
        seed=101,
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(final_rgb, out_path)
    print(f"Saved city artwork -> {out_path}")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thanh_pho.png")
    render_city(out)
