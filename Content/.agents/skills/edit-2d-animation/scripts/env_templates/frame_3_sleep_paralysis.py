"""
Frame 3 — HIỆN TƯỢNG BÓNG ĐÈ & NÃO BỘ 3 GIỜ SÁNG (Sleep Paralysis / REM Intrusion)
1920x1080 procedural 2D vector documentary frame built with Edit-2d-animation engines.

Story Concept: "TỈNH DẬY LÚC 3 GIỜ SÁNG NHƯNG KHÔNG THỂ CỬ ĐỘNG — Tại sao não bộ lại
mở khóa 'bóng đen' bước ra từ giấc mơ REM ngay trong phòng ngủ của bạn?"
"""

import math
import os
import random
import cairo
import numpy as np

from frame_common import draw_ft_text, draw_kinetic_caption, draw_kila_watermark
from environment_engine import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, persp_ray,
    make_surface, surface_to_premul_rgba_f32, rgba_f32_to_cairo_surface,
    blur_rgba_f32, add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    rounded_rect, draw_soft_glow_circle, fill_poly, stroke_poly,
    draw_character_contrast_pool, draw_painterly_cloud_ribbon,
    draw_clean_crescent_moon, draw_pine_silhouette,
    draw_animated_god_rays, draw_animated_dust_motes,
)
from character_rig import draw_canonical_character


VP_X, VP_Y = 960.0, 490.0
BW_L, BW_R = 250.0, 1670.0
BW_T, BW_B = 138.0, 744.0

WIN_X, WIN_Y, WIN_W, WIN_H = 330.0, 198.0, 430.0, 386.0
DOOR_X, DOOR_Y, DOOR_W, DOOR_H = 1230.0, 214.0, 315.0, 530.0


def build_midnight_forest_vista(rng: random.Random) -> np.ndarray:
    """Softly DOF-blurred silver-indigo midnight forest, crescent moon & misty pines behind bedroom window."""
    surf, ctx = make_surface(W, H)
    glow, gctx = make_surface(W, H)

    # Midnight moonlit sky gradient
    sky = cairo.LinearGradient(0, WIN_Y - 10, 0, WIN_Y + WIN_H + 10)
    sky.add_color_stop_rgb(0.00, *hex_rgb("#101936"))
    sky.add_color_stop_rgb(0.45, *hex_rgb("#223462"))
    sky.add_color_stop_rgb(0.80, *hex_rgb("#486598"))
    sky.add_color_stop_rgb(1.00, *hex_rgb("#7C9CC4"))
    ctx.set_source(sky)
    ctx.rectangle(WIN_X - 20, WIN_Y - 20, WIN_W + 40, WIN_H + 40)
    ctx.fill()

    # Twinkling midnight stars
    for _ in range(44):
        sx = rng.uniform(WIN_X + 10, WIN_X + WIN_W - 10)
        sy = rng.uniform(WIN_Y + 12, WIN_Y + WIN_H * 0.62)
        ctx.set_source_rgba(0.94, 0.97, 1.0, rng.uniform(0.35, 0.90))
        ctx.arc(sx, sy, rng.uniform(0.8, 1.8), 0, 2 * math.pi)
        ctx.fill()

    # Crisp artifact-free crescent moon with radiant silver bloom
    draw_clean_crescent_moon(ctx, gctx, WIN_X + 128.0, WIN_Y + 98.0, mr=30.0)
    draw_soft_glow_circle(gctx, WIN_X + 128.0, WIN_Y + 98.0, 185.0, hex_rgb("#B8DCFF"), 0.36)

    # Painterly midnight cloud ribbons
    c_surf, cctx = make_surface(W, H)
    for cx, cy, cw, ch in [
        (WIN_X + 260, WIN_Y + 118, 280, 36),
        (WIN_X + 130, WIN_Y + 188, 260, 32),
        (WIN_X + 330, WIN_Y + 224, 240, 28),
    ]:
        draw_painterly_cloud_ribbon(cctx, cx, cy, cw, ch, "#253A68", "#4D6D9E", "#B8DCFA", 0.68, rng)
    sky_rgb = surface_to_premul_rgba_f32(surf)[:, :, :3]
    sky_rgb = composite_premul_over(sky_rgb, c_surf, blur_radius=4.0, opacity=0.88)

    # Layered feathery pine tree silhouettes (using official draw_pine_silhouette — ZERO rigid triangles!)
    pine_surf, pctx = make_surface(W, H)
    for tx, th, tw, col in [
        (WIN_X + 45, 195, 76, "#283E64"),
        (WIN_X + 115, 165, 66, "#2C456D"),
        (WIN_X + 210, 185, 74, "#263B5E"),
        (WIN_X + 305, 172, 68, "#2A4268"),
        (WIN_X + 388, 208, 82, "#223657"),
        (WIN_X + 82, 138, 62, "#192A47"),
        (WIN_X + 258, 145, 64, "#172742"),
        (WIN_X + 352, 152, 68, "#16253E"),
    ]:
        draw_pine_silhouette(pctx, tx, WIN_Y + WIN_H + 10, th, tw, col, 0.94, rng)

    sky_pine = composite_premul_over(sky_rgb, pine_surf, blur_radius=0.8)
    sky_lit = add_bloom(sky_pine, glow, layers=((6.0, 0.48), (22.0, 0.36)))
    return blur_rgba_f32(sky_lit, radius=2.6)


def draw_rem_dream_doorway(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    """
    Half-ajar right bedroom doorway opening into a swirling bioluminescent cyan-violet REM dream corridor
    with an ethereal translucent REM Shadow Intruder silhouette & glowing brainwave rings.
    """
    dx, dy, dw, dh = DOOR_X, DOOR_Y, DOOR_W, DOOR_H

    # Outer wooden door casing
    fill_poly(ctx, [(dx - 14, dy - 14), (dx + dw + 14, dy - 14), (dx + dw + 14, dy + dh), (dx - 14, dy + dh)], hex_rgb("#485474"))

    # Clip luminous REM corridor interior
    ctx.save()
    ctx.rectangle(dx, dy, dw, dh)
    ctx.clip()

    # Swirling bioluminescent cyan-violet REM dream corridor background
    dg = cairo.RadialGradient(dx + dw * 0.45, dy + dh * 0.44, 15, dx + dw * 0.45, dy + dh * 0.48, dh * 0.72)
    dg.add_color_stop_rgb(0.00, *hex_rgb("#B8F6FF"))
    dg.add_color_stop_rgb(0.28, *hex_rgb("#54C4E8"))
    dg.add_color_stop_rgb(0.62, *hex_rgb("#4A4498"))
    dg.add_color_stop_rgb(1.00, *hex_rgb("#1E204E"))
    ctx.set_source(dg)
    ctx.rectangle(dx, dy, dw, dh)
    ctx.fill()

    # Concentric pulsing REM theta/alpha dream rings radiating behind intruder
    cx_in, cy_in = dx + dw * 0.44, dy + dh * 0.38
    for rr, op in [(56, 0.34), (96, 0.26), (140, 0.18), (186, 0.12)]:
        ctx.set_source_rgba(*hex_rgb("#CCF9FF"), op)
        ctx.set_line_width(2.0)
        ctx.arc(cx_in, cy_in, rr, 0, 2 * math.pi)
        ctx.stroke()

    # Translucent floating dream clock-dial fragment inside corridor
    ctx.save()
    ctx.translate(dx + 72, dy + 106)
    ctx.set_source_rgba(*hex_rgb("#E8FCFF"), 0.42)
    ctx.set_line_width(2.2)
    ctx.arc(0, 0, 26, 0, 2 * math.pi)
    ctx.stroke()
    ctx.move_to(0, 0)
    ctx.line_to(14, -4)
    ctx.move_to(0, 0)
    ctx.line_to(0, -18)
    ctx.stroke()
    ctx.restore()

    # Ethereal multi-layered misty REM Shadow Intruder standing in the bright doorway
    # Drawn to a local scratch surface & softly Gaussian-blurred so it feels hauntingly vaporous (ZERO cartoon stroke!)
    sh_surf, sctx = make_surface(W, H)
    ix, iy = dx + dw * 0.43, dy + 168.0

    # Draped humanoid shadow head, slender neck, sloping shoulders, outstretched trailing mist cloak
    def trace_mist_figure(c_ctx, expand=0.0):
        c_ctx.new_path()
        # Slightly narrow unsettling humanoid head
        c_ctx.move_to(ix, iy - 38 - expand)
        c_ctx.curve_to(ix + 26 + expand, iy - 38 - expand, ix + 30 + expand, iy - 6, ix + 22 + expand, iy + 18)
        # Distinct slender neck curving into tall haunting draped cloak shoulders
        c_ctx.curve_to(ix + 16 + expand, iy + 30, ix + 56 + expand, iy + 36, ix + 78 + expand, iy + 78)
        # Reaching wispy right silhouette edge + trailing vapor ribbons
        c_ctx.curve_to(ix + 96 + expand, iy + 128, ix + 76 + expand, iy + 205, ix + 86 + expand, iy + 275)
        c_ctx.curve_to(ix + 94 + expand, iy + 332, ix + 72 + expand, dy + dh + 18, ix + 52 + expand, dy + dh + 22)
        c_ctx.line_to(ix - 62 - expand, dy + dh + 22)
        c_ctx.curve_to(ix - 82 - expand, dy + dh + 12, ix - 98 - expand, iy + 318, ix - 84 - expand, iy + 258)
        # Left slightly raised ghostly arm tendril reaching toward sleeper!
        c_ctx.curve_to(ix - 96 - expand, iy + 190, ix - 114 - expand, iy + 150, ix - 102 - expand, iy + 116)
        c_ctx.curve_to(ix - 92 - expand, iy + 84, ix - 68 - expand, iy + 46, ix - 22 - expand, iy + 28)
        c_ctx.curve_to(ix - 30 - expand, iy - 4, ix - 26 - expand, iy - 38 - expand, ix, iy - 38 - expand)
        c_ctx.close_path()

    # Outer indigo-violet dream haze halo
    trace_mist_figure(sctx, expand=12.0)
    sctx.set_source_rgba(*hex_rgb("#312A75"), 0.42)
    sctx.fill()

    # Core misty translucent figure fading organically into threshold fog
    ig = cairo.LinearGradient(ix, iy - 40, ix, dy + dh + 10)
    ig.add_color_stop_rgba(0.00, *hex_rgb("#111432"), 0.92)
    ig.add_color_stop_rgba(0.55, *hex_rgb("#1D204C"), 0.82)
    ig.add_color_stop_rgba(0.86, *hex_rgb("#355288"), 0.46)
    ig.add_color_stop_rgba(1.00, *hex_rgb("#68B6DE"), 0.08)
    trace_mist_figure(sctx, expand=0.0)
    sctx.set_source(ig)
    sctx.fill()

    # Blur the mist figure slightly so its silhouette feels genuinely eerie and dreamlike!
    sh_arr = blur_rgba_f32(surface_to_premul_rgba_f32(sh_surf), radius=4.8)
    sh_c_surf, _sh_buf = rgba_f32_to_cairo_surface(sh_arr, cache_key="rem_intruder_blur", is_premultiplied=True)
    ctx.set_source_surface(sh_c_surf, 0, 0)
    ctx.paint()

    # Crisp subtle eerie pale-amber glowing pinhole eyes (sharp over the blurred vapor head!)
    ex_c, ey_c = ix - 5.0, iy - 4.0
    for ex_o in (-10.0, 10.0):
        ctx.set_source_rgb(*hex_rgb("#FFF4BE"))
        ctx.arc(ex_c + ex_o, ey_c, 3.2, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, ex_c + ex_o, ey_c, 24.0, hex_rgb("#FFD46B"), 0.78)

    # Half-ajar wooden bedroom door leaf swung inward on the right edge (perspective foreshortened!)
    fill_poly(ctx, [
        (dx + dw - 76, dy - 10),
        (dx + dw, dy),
        (dx + dw, dy + dh),
        (dx + dw - 76, dy + dh + 22),
    ], hex_rgb("#3C4866"))
    stroke_poly(ctx, [(dx + dw - 76, dy - 10), (dx + dw - 76, dy + dh + 22)], hex_rgb("#9CE6FA"), lw=3.2, alpha=0.72)
    # Recessed panels & brass knob on ajar door
    fill_poly(ctx, [(dx + dw - 62, dy + 42), (dx + dw - 14, dy + 46), (dx + dw - 14, dy + 230), (dx + dw - 62, dy + 234)], hex_rgb("#2F3A56"))
    fill_poly(ctx, [(dx + dw - 62, dy + 266), (dx + dw - 14, dy + 268), (dx + dw - 14, dy + 474), (dx + dw - 62, dy + 482)], hex_rgb("#2F3A56"))
    ctx.set_source_rgb(*hex_rgb("#DFB868"))
    ctx.arc(dx + dw - 60, dy + 278, 6.5, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()

    # Strong cyan-violet dream spill bloom + floor threshold mist bleeding into the bedroom!
    draw_soft_glow_circle(gctx, dx + dw * 0.42, dy + dh * 0.46, 265.0, hex_rgb("#62DCFA"), 0.44)
    draw_soft_glow_circle(gctx, dx + dw * 0.42, dy + dh * 0.56, 150.0, hex_rgb("#A68CFF"), 0.30)
    # Soft luminous mist pool curling out across threshold onto floor
    for mx_p, my_p, mrx, mry, ma in [
        (dx + dw * 0.44, dy + dh + 18, 175, 34, 0.30),
        (dx + dw * 0.34, dy + dh + 42, 145, 28, 0.20),
    ]:
        ctx.save()
        ctx.translate(mx_p, my_p)
        ctx.scale(mrx, mry)
        mg = cairo.RadialGradient(0, 0, 0.05, 0, 0, 1.0)
        mg.add_color_stop_rgba(0.0, *hex_rgb("#9EEFFF"), ma)
        mg.add_color_stop_rgba(1.0, *hex_rgb("#54A8E0"), 0.0)
        ctx.set_source(mg)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()


def draw_bedroom_architecture_and_props(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    """Exact 1-point perspective moonlit 03:07 AM bedroom with bed, glowing alarm clock, lamp & REM doorway."""
    # 1. Ceiling
    cg = cairo.LinearGradient(0, 0, 0, BW_T)
    cg.add_color_stop_rgb(0.0, *hex_rgb("#242D4B"))
    cg.add_color_stop_rgb(1.0, *hex_rgb("#42517A"))
    fill_poly(ctx, [(0, 0), (W, 0), (BW_R, BW_T), (BW_L, BW_T)], None)
    ctx.set_source(cg)
    ctx.fill()
    for bx in (440.0, 780.0, 1140.0, 1480.0):
        p_nl = persp_ray(bx - 16, BW_T, 1.56, VP_X, VP_Y)
        p_nr = persp_ray(bx + 16, BW_T, 1.56, VP_X, VP_Y)
        fill_poly(ctx, [p_nl, p_nr, (bx + 16, BW_T), (bx - 16, BW_T)], hex_rgb("#303B5E"))

    # 2. Left & right perspective walls (moonlit slate-periwinkle — NEVER pitch black!)
    lw_g = cairo.LinearGradient(0, 0, BW_L, 0)
    lw_g.add_color_stop_rgb(0.0, *hex_rgb("#3C4A72"))
    lw_g.add_color_stop_rgb(1.0, *hex_rgb("#6E82B0"))
    fill_poly(ctx, [(0, 0), (BW_L, BW_T), (BW_L, BW_B), (0, H)], None)
    ctx.set_source(lw_g)
    ctx.fill()

    rw_g = cairo.LinearGradient(BW_R, 0, W, 0)
    rw_g.add_color_stop_rgb(0.0, *hex_rgb("#6A7DAA"))
    rw_g.add_color_stop_rgb(1.0, *hex_rgb("#37466E"))
    fill_poly(ctx, [(BW_R, BW_T), (W, 0), (W, H), (BW_R, BW_B)], None)
    ctx.set_source(rw_g)
    ctx.fill()

    # Lower wall wainscoting
    fill_poly(ctx, [(0, H - 300), (BW_L, BW_B - 168), (BW_L, BW_B), (0, H)], hex_rgb("#3F4C70"))
    stroke_poly(ctx, [(0, H - 300), (BW_L, BW_B - 168)], hex_rgb("#8AA0CC"), lw=3.2)
    fill_poly(ctx, [(BW_R, BW_B - 168), (W, H - 300), (W, H), (BW_R, BW_B)], hex_rgb("#39476B"))
    stroke_poly(ctx, [(BW_R, BW_B - 168), (W, H - 300)], hex_rgb("#8298C4"), lw=3.2)

    # 3. Back wall (luminous moonlit silver-periwinkle so character black limbs stay razor crisp!)
    bw_g = cairo.LinearGradient(BW_L, BW_T, BW_R, BW_B)
    bw_g.add_color_stop_rgb(0.00, *hex_rgb("#7C92BC"))
    bw_g.add_color_stop_rgb(0.45, *hex_rgb("#9EB3D8"))
    bw_g.add_color_stop_rgb(1.00, *hex_rgb("#7287B2"))
    ctx.rectangle(BW_L, BW_T, BW_R - BW_L, BW_B - BW_T)
    ctx.set_source(bw_g)
    ctx.fill()

    # Subtle vertical bedroom wallpaper stripes
    ctx.set_source_rgba(*hex_rgb("#5A6E96"), 0.16)
    ctx.set_line_width(14.0)
    for sx in range(int(BW_L + 36), int(BW_R), 52):
        ctx.move_to(sx, BW_T + 14)
        ctx.line_to(sx, BW_B - 115)
        ctx.stroke()

    fill_poly(ctx, [(BW_L, BW_T - 4), (BW_R, BW_T - 4), (BW_R, BW_T + 15), (BW_L, BW_T + 15)], hex_rgb("#3A476B"))
    fill_poly(ctx, [(BW_L, BW_B - 116), (BW_R, BW_B - 116), (BW_R, BW_B), (BW_L, BW_B)], hex_rgb("#5D6E94"))
    stroke_poly(ctx, [(BW_L, BW_B - 116), (BW_R, BW_B - 116)], hex_rgb("#B2C6E8"), lw=2.6)

    # 4. Moonlit pale ash-oak hardwood floor + pale cream-silver rug (high luminance for black legs!)
    fl_g = cairo.LinearGradient(0, BW_B, 0, H)
    fl_g.add_color_stop_rgb(0.00, *hex_rgb("#9AA9C8"))
    fl_g.add_color_stop_rgb(0.45, *hex_rgb("#8293B5"))
    fl_g.add_color_stop_rgb(1.00, *hex_rgb("#5A6B8F"))
    ctx.save()
    ctx.new_path()
    ctx.move_to(BW_L, BW_B)
    ctx.line_to(BW_R, BW_B)
    ctx.line_to(W, H)
    ctx.line_to(0, H)
    ctx.close_path()
    ctx.clip()
    ctx.set_source(fl_g)
    ctx.rectangle(0, BW_B, W, H - BW_B)
    ctx.fill()

    n_planks = 24
    tones = [hex_rgb("#96A6C4"), hex_rgb("#A6B6D4"), hex_rgb("#8797B8"), hex_rgb("#91A2C0")]
    for i in range(n_planks):
        bx0 = lerp(BW_L - 280, BW_R + 280, i / n_planks)
        bx1 = lerp(BW_L - 280, BW_R + 280, (i + 1) / n_planks)
        p0_n, p1_n = persp_ray(bx0, BW_B, 2.50, VP_X, VP_Y), persp_ray(bx1, BW_B, 2.50, VP_X, VP_Y)
        fill_poly(ctx, [(bx0, BW_B), (bx1, BW_B), p1_n, p0_n], tones[i % len(tones)], alpha=0.35)
        stroke_poly(ctx, [(bx0, BW_B), p0_n], hex_rgb("#485678"), lw=1.3, alpha=0.44)

    # Pale silver-cream bedside rug spanning center floor (100% black-limb contrast!)
    r_fl, r_fr = persp_ray(580, BW_B, 1.14, VP_X, VP_Y), persp_ray(1420, BW_B, 1.14, VP_X, VP_Y)
    r_nr, r_nl = persp_ray(1420, BW_B, 1.98, VP_X, VP_Y), persp_ray(580, BW_B, 1.98, VP_X, VP_Y)
    fill_poly(ctx, [r_fl, r_fr, r_nr, r_nl], hex_rgb("#DCE3F0"), alpha=0.92)
    for sc_in, col_h, lw in [(0.048, "#4D6494", 4.4), (0.088, "#8CA6CF", 2.2)]:
        q_fl = persp_ray(lerp(580, 1420, sc_in), BW_B, lerp(1.14, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_fr = persp_ray(lerp(1420, 580, sc_in), BW_B, lerp(1.14, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_nr = persp_ray(lerp(1420, 580, sc_in), BW_B, lerp(1.98, 1.14, sc_in * 0.9), VP_X, VP_Y)
        q_nl = persp_ray(lerp(580, 1420, sc_in), BW_B, lerp(1.98, 1.14, sc_in * 0.9), VP_X, VP_Y)
        stroke_poly(ctx, [q_fl, q_fr, q_nr, q_nl], hex_rgb(col_h), lw=lw, alpha=0.72, closed=True)

    # Projected diagonal silver moonlight window panes on the floor & rug
    for k in range(3):
        p0 = persp_ray(450 + k * 145, BW_B, 1.24, VP_X, VP_Y)
        p1 = persp_ray(565 + k * 145, BW_B, 1.24, VP_X, VP_Y)
        p2 = persp_ray(665 + k * 145, BW_B, 1.88, VP_X, VP_Y)
        p3 = persp_ray(550 + k * 145, BW_B, 1.88, VP_X, VP_Y)
        fill_poly(ctx, [p0, p1, p2, p3], hex_rgb("#E8F4FF"), alpha=0.20)
    ctx.restore()

    # 5. Cut out tall mullioned bedroom window opening onto blurred midnight pine forest!
    fill_poly(ctx, [(WIN_X - 12, WIN_Y - 12), (WIN_X + WIN_W + 12, WIN_Y - 12), (WIN_X + WIN_W + 12, WIN_Y + WIN_H + 14), (WIN_X - 12, WIN_Y + WIN_H + 14)], hex_rgb("#4B5B82"))
    ctx.save()
    ctx.rectangle(WIN_X, WIN_Y, WIN_W, WIN_H)
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.fill()
    ctx.restore()
    # Window mullions & sill
    ctx.set_source_rgb(*hex_rgb("#394668"))
    ctx.set_line_width(6.5)
    ctx.rectangle(WIN_X, WIN_Y, WIN_W, WIN_H)
    ctx.stroke()
    ctx.set_line_width(5.0)
    ctx.move_to(WIN_X + WIN_W * 0.5, WIN_Y)
    ctx.line_to(WIN_X + WIN_W * 0.5, WIN_Y + WIN_H)
    ctx.move_to(WIN_X, WIN_Y + WIN_H * 0.48)
    ctx.line_to(WIN_X + WIN_W, WIN_Y + WIN_H * 0.48)
    ctx.stroke()
    fill_poly(ctx, [(WIN_X - 18, WIN_Y + WIN_H), (WIN_X + WIN_W + 18, WIN_Y + WIN_H), (WIN_X + WIN_W + 22, WIN_Y + WIN_H + 15), (WIN_X - 22, WIN_Y + WIN_H + 15)], hex_rgb("#889CC2"))

    # Soft flowing sheer night curtains framing the window
    stroke_poly(ctx, [(WIN_X - 42, WIN_Y - 22), (WIN_X + WIN_W + 42, WIN_Y - 22)], hex_rgb("#2F3B5A"), lw=5.5)
    for side, cx0 in [(-1, WIN_X - 32), (1, WIN_X + WIN_W + 32)]:
        ctx.new_path()
        ctx.move_to(cx0, WIN_Y - 20)
        ctx.line_to(cx0 - side * 56, WIN_Y - 20)
        ctx.curve_to(cx0 - side * 42, WIN_Y + 145, cx0 - side * 64, WIN_Y + 285, cx0 - side * 46, WIN_Y + WIN_H + 45)
        ctx.line_to(cx0 + side * 8, WIN_Y + WIN_H + 45)
        ctx.curve_to(cx0 + side * 14, WIN_Y + 240, cx0 + side * 4, WIN_Y + 115, cx0, WIN_Y - 20)
        ctx.close_path()
        ctx.set_source_rgba(*hex_rgb("#485880"), 0.88)
        ctx.fill()
    gctx.set_source_rgba(*hex_rgb("#B6DEFF"), 0.24)
    gctx.rectangle(WIN_X, WIN_Y, WIN_W, WIN_H)
    gctx.fill()

    # 6. Framed minimalist crescent-phase wall art between window & doorway (x=865..1115, y=240..395)
    ax, ay, aw, ah = 875.0, 244.0, 232.0, 148.0
    fill_poly(ctx, [(ax + 5, ay + 6), (ax + aw + 5, ay + 6), (ax + aw + 5, ay + ah + 6), (ax + 5, ay + ah + 6)], hex_rgb("#3A486B"), 0.28)
    fill_poly(ctx, [(ax, ay), (ax + aw, ay), (ax + aw, ay + ah), (ax, ay + ah)], hex_rgb("#435174"))
    fill_poly(ctx, [(ax + 8, ay + 8), (ax + aw - 8, ay + 8), (ax + aw - 8, ay + ah - 8), (ax + 8, ay + ah - 8)], hex_rgb("#1E2845"))
    for pi, px_m in enumerate([ax + 44, ax + 82, ax + 116, ax + 150, ax + 188]):
        ctx.set_source_rgba(*hex_rgb("#E8DCAA"), 0.86)
        ctx.arc(px_m, ay + ah * 0.5, 13.0, 0, 2 * math.pi)
        ctx.fill()
        if pi != 2:
            ctx.set_source_rgb(*hex_rgb("#1E2845"))
            off = -8 if pi < 2 else 8
            if pi in (0, 4):
                off *= 0.65
            ctx.arc(px_m + off, ay + ah * 0.5, 11.5, 0, 2 * math.pi)
            ctx.fill()

    # 7. Half-ajar luminous REM Dream Doorway (right back wall)
    draw_rem_dream_doorway(ctx, gctx, rng)

    # 8. Wooden Bedroom Bed & Rumpled Pale-Cream Quilt (left midground, x=140..570, y=612..898)
    bx, by, bw = 152.0, 622.0, 412.0
    # Bed floor shadow
    ctx.save()
    ctx.translate(bx + bw * 0.5, 892)
    ctx.scale(bw * 0.56, 24)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.14, 0.18, 0.30, 0.38)
    ctx.fill()

    # Solid oak headboard
    rounded_rect(ctx, bx, by - 44, 155, 196, 8)
    ctx.set_source_rgb(*hex_rgb("#5A453B"))
    ctx.fill()
    rounded_rect(ctx, bx + 16, by - 26, 122, 112, 5)
    ctx.set_source_rgb(*hex_rgb("#483730"))
    ctx.fill()
    # Mattress & rumpled pale-cream moonlight quilt
    fill_poly(ctx, [(bx + 26, by + 84), (bx + bw, by + 106), (bx + bw + 34, by + 204), (bx + 26, by + 204)], hex_rgb("#DDE5F2"))
    # Rumpled blanket fold shadow + teal-slate throw blanket over foot of bed
    fill_poly(ctx, [(bx + 218, by + 100), (bx + bw, by + 106), (bx + bw + 34, by + 204), (bx + 240, by + 204)], hex_rgb("#687EA8"))
    stroke_poly(ctx, [(bx + 218, by + 100), (bx + 240, by + 204)], hex_rgb("#485B82"), lw=3.0)
    # Soft puffed pillows
    rounded_rect(ctx, bx + 32, by + 44, 92, 52, 22)
    ctx.set_source_rgb(*hex_rgb("#EFF4FC"))
    ctx.fill()
    rounded_rect(ctx, bx + 92, by + 56, 86, 46, 20)
    ctx.set_source_rgb(*hex_rgb("#D6E0F0"))
    ctx.fill()
    # Wooden side rail & bed legs
    fill_poly(ctx, [(bx + 18, by + 198), (bx + bw + 36, by + 198), (bx + bw + 36, by + 232), (bx + 18, by + 232)], hex_rgb("#5A453B"))
    for lx in (bx + 30, bx + bw + 18):
        stroke_poly(ctx, [(lx, by + 228), (lx, by + 270)], hex_rgb("#43332C"), lw=12.0)

    # 9. Bedside Oak Nightstand with Warm Globe Lamp & Glowing Crimson "03:07" Alarm Clock (ZERO overhang!)
    nx, ny, nw, nh = 602.0, 688.0, 146.0, 174.0
    ctx.save()
    ctx.translate(nx + nw * 0.5, ny + nh + 6)
    ctx.scale(nw * 0.60, 15)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.14, 0.18, 0.30, 0.38)
    ctx.fill()
    for lx in (nx + 14, nx + nw - 14):
        stroke_poly(ctx, [(lx, ny + nh - 24), (lx, ny + nh + 6)], hex_rgb("#43332C"), lw=9.0)
    rounded_rect(ctx, nx, ny, nw, nh - 22, 6)
    ctx.set_source_rgb(*hex_rgb("#684F40"))
    ctx.fill()
    for dy_d in (ny + 14, ny + 82):
        rounded_rect(ctx, nx + 12, dy_d, nw - 24, 54, 4)
        ctx.set_source_rgb(*hex_rgb("#553F33"))
        ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#D4A854"))
        ctx.arc(nx + nw * 0.5, dy_d + 27, 4.8, 0, 2 * math.pi)
        ctx.fill()

    # Warm glowing frosted globe lamp on left side of nightstand
    lx_m, ly_m = nx + 34, ny - 6
    fill_poly(ctx, [(lx_m - 14, ly_m + 6), (lx_m + 14, ly_m + 6), (lx_m + 9, ly_m - 12), (lx_m - 9, ly_m - 12)], hex_rgb("#B88B44"))
    ctx.set_source_rgb(*hex_rgb("#FFF6D2"))
    ctx.arc(lx_m, ly_m - 32, 22.0, 0, 2 * math.pi)
    ctx.fill()
    draw_soft_glow_circle(gctx, lx_m, ly_m - 32, 210.0, hex_rgb("#FFBD59"), 0.52)
    draw_soft_glow_circle(gctx, lx_m, ly_m - 32, 64.0, hex_rgb("#FFF4CC"), 0.90)

    # Glowing Digital Alarm Clock reading "03:07" in plump rounded Nunito Black!
    cx_k, cy_k = nx + 64, ny - 36
    rounded_rect(ctx, cx_k, cy_k, 76, 36, 7)
    ctx.set_source_rgb(*hex_rgb("#1B2130"))
    ctx.fill()
    rounded_rect(ctx, cx_k + 4, cy_k + 4, 68, 28, 5)
    ctx.set_source_rgb(*hex_rgb("#261018"))
    ctx.fill()
    draw_ft_text(
        ctx, "03:07", x=cx_k + 38.0, baseline_y=cy_k + 25.5,
        size=21.0, weight=900, color_hex="#FF5252", align="center",
        shadow_alpha=0.25, shadow_blur=1.0,
    )
    draw_soft_glow_circle(gctx, cx_k + 38, cy_k + 18, 62.0, hex_rgb("#FF3B3B"), 0.56)

    # 10. Right-Wall Exact 1-Point Perspective Art Frame + Flush Bedside Dresser (strictly aligned with persp_ray!)
    # Framed minimalist midnight constellation print aligned to right perspective wall
    p_tl = persp_ray(BW_R, 285.0, 1.07, VP_X, VP_Y)
    p_tr = persp_ray(BW_R, 285.0, 1.28, VP_X, VP_Y)
    p_br = persp_ray(BW_R, 492.0, 1.28, VP_X, VP_Y)
    p_bl = persp_ray(BW_R, 492.0, 1.07, VP_X, VP_Y)
    fill_poly(ctx, [p_tl, p_tr, p_br, p_bl], hex_rgb("#323F60"))
    # Inner mat + crescent/constellation motif
    in_pts = [
        (lerp(p_tl[0], p_br[0], 0.08), lerp(p_tl[1], p_br[1], 0.08)),
        (lerp(p_tr[0], p_bl[0], 0.08), lerp(p_tr[1], p_bl[1], 0.08)),
        (lerp(p_br[0], p_tl[0], 0.08), lerp(p_br[1], p_tl[1], 0.08)),
        (lerp(p_bl[0], p_tr[0], 0.08), lerp(p_bl[1], p_tr[1], 0.08)),
    ]
    fill_poly(ctx, in_pts, hex_rgb("#1E2846"))
    # Tiny glowing stars & diagonal night horizon inside frame
    f_cx = (in_pts[0][0] + in_pts[2][0]) * 0.5
    f_cy = (in_pts[0][1] + in_pts[2][1]) * 0.5
    ctx.set_source_rgba(*hex_rgb("#E8DCA8"), 0.85)
    ctx.arc(f_cx, f_cy - 18, 12.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(*hex_rgb("#1E2846"))
    ctx.arc(f_cx - 6, f_cy - 21, 10.5, 0, 2 * math.pi)
    ctx.fill()
    fill_poly(ctx, [
        (lerp(in_pts[0][0], in_pts[3][0], 0.68), lerp(in_pts[0][1], in_pts[3][1], 0.68)),
        (lerp(in_pts[1][0], in_pts[2][0], 0.58), lerp(in_pts[1][1], in_pts[2][1], 0.58)),
        in_pts[2], in_pts[3],
    ], hex_rgb("#354872"))

    # Exact 1-point perspective wood chest of drawers sitting flush against the right wall!
    # Back-wall projection plane at x_front=1576 (inward from BW_R=1670) between depth scales 1.08 .. 1.32
    d_btl = persp_ray(1572.0, 566.0, 1.08, VP_X, VP_Y)  # far top-left (room side)
    d_btr = persp_ray(BW_R,   566.0, 1.08, VP_X, VP_Y)  # far top-right (wall side)
    d_ntr = persp_ray(BW_R,   566.0, 1.32, VP_X, VP_Y)  # near top-right (wall side)
    d_ntl = persp_ray(1572.0, 566.0, 1.32, VP_X, VP_Y)  # near top-left (room side)
    d_bbl = persp_ray(1572.0, BW_B,  1.08, VP_X, VP_Y)  # far bottom-left (floor)
    d_nbl = persp_ray(1572.0, BW_B,  1.32, VP_X, VP_Y)  # near bottom-left (floor)
    d_nbr = persp_ray(BW_R,   BW_B,  1.32, VP_X, VP_Y)  # near bottom-right (wall-floor corner)

    # Ground contact shadow along floor edge of dresser
    fill_poly(ctx, [
        (d_bbl[0] - 26, d_bbl[1] + 2), d_bbl, d_nbl, (d_nbl[0] - 32, d_nbl[1] + 6)
    ], (0.12, 0.16, 0.28, 0.36))

    # Front-facing left side (facing into the room, with 3 perspective drawers!)
    fill_poly(ctx, [d_btl, d_ntl, d_nbl, d_bbl], hex_rgb("#54413B"))
    # Near end face (facing camera)
    fill_poly(ctx, [d_ntl, d_ntr, d_nbr, d_nbl], hex_rgb("#3D2E2B"))
    # Top oak surface
    fill_poly(ctx, [d_btl, d_btr, d_ntr, d_ntl], hex_rgb("#6E564C"))
    stroke_poly(ctx, [d_btl, d_ntl], hex_rgb("#967A6E"), lw=2.2, alpha=0.65)

    # 3 recessed drawers & brass knobs on the room-facing perspective face
    for di in range(3):
        u0, u1 = 0.08 + di * 0.30, 0.32 + di * 0.30
        p0 = (lerp(d_btl[0], d_bbl[0], u0), lerp(d_btl[1], d_bbl[1], u0))
        p1 = (lerp(d_ntl[0], d_nbl[0], u0), lerp(d_ntl[1], d_nbl[1], u0))
        p2 = (lerp(d_ntl[0], d_nbl[0], u1), lerp(d_ntl[1], d_nbl[1], u1))
        p3 = (lerp(d_btl[0], d_bbl[0], u1), lerp(d_btl[1], d_bbl[1], u1))
        # Inset horizontally slightly along drawer face
        q0 = (lerp(p0[0], p1[0], 0.08), lerp(p0[1], p1[1], 0.08))
        q1 = (lerp(p0[0], p1[0], 0.92), lerp(p0[1], p1[1], 0.92))
        q2 = (lerp(p3[0], p2[0], 0.92), lerp(p3[1], p2[1], 0.92))
        q3 = (lerp(p3[0], p2[0], 0.08), lerp(p3[1], p2[1], 0.08))
        fill_poly(ctx, [q0, q1, q2, q3], hex_rgb("#45342F"))
        kx = (q0[0] + q2[0]) * 0.5
        ky = (q0[1] + q2[1]) * 0.5
        ctx.set_source_rgb(*hex_rgb("#D4A854"))
        ctx.arc(kx, ky, 4.2, 0, 2 * math.pi)
        ctx.fill()

    # Stacked hardcover books resting squarely on top of the dresser
    bk_x, bk_y = (d_btl[0] + d_ntr[0]) * 0.5 - 12, (d_btl[1] + d_ntr[1]) * 0.5 - 4
    for bi, (by_off, bw_b, bh_b, bcol) in enumerate([(0, 62, 14, "#4C6F94"), (-13, 54, 12, "#9C4E56"), (-24, 46, 11, "#C49D54")]):
        rounded_rect(ctx, bk_x - bw_b * 0.45 + bi * 3, bk_y + by_off - bh_b, bw_b, bh_b, 3)
        ctx.set_source_rgb(*hex_rgb(bcol))
        ctx.fill()


def draw_neural_rem_synapses(ctx: cairo.Context, gctx: cairo.Context):
    """
    Translucent glowing neural dendritic filaments arching from above the sleeper's mind
    toward the REM doorway — visualizing waking consciousness colliding with REM dreams.
    """
    paths = [
        [(905, 515), (1015, 425), (1145, 398), (1258, 372)],
        [(925, 535), (1055, 488), (1165, 472), (1268, 442)],
        [(892, 492), (985, 382), (1120, 340), (1245, 326)],
    ]
    for pts in paths:
        ctx.new_path()
        ctx.move_to(*pts[0])
        ctx.curve_to(pts[1][0], pts[1][1], pts[2][0], pts[2][1], pts[3][0], pts[3][1])
        ctx.set_source_rgba(*hex_rgb("#8CEEFF"), 0.42)
        ctx.set_line_width(2.2)
        ctx.set_dash([8, 6])
        ctx.stroke()
        ctx.set_dash([])

        gctx.new_path()
        gctx.move_to(*pts[0])
        gctx.curve_to(pts[1][0], pts[1][1], pts[2][0], pts[2][1], pts[3][0], pts[3][1])
        gctx.set_source_rgba(*hex_rgb("#5CE0FF"), 0.45)
        gctx.set_line_width(5.0)
        gctx.stroke()

        # Glowing synaptic nodes along the arc
        for nx, ny in pts[1:3]:
            ctx.set_source_rgba(*hex_rgb("#E8FCFF"), 0.85)
            ctx.arc(nx, ny, 4.2, 0, 2 * math.pi)
            ctx.fill()
            draw_soft_glow_circle(gctx, nx, ny, 24.0, hex_rgb("#78E8FF"), 0.52)


def render_frame(out_path: str):
    rng = random.Random(30307)

    # Pass 1: Softly DOF-blurred midnight moonlit pine forest outside bedroom window
    vista_rgb = build_midnight_forest_vista(rng)

    # Pass 2: Moonlit bedroom architecture, bed, glowing 03:07 alarm clock, bedside lamp & REM dream doorway
    room_surf, rctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    draw_bedroom_architecture_and_props(rctx, gctx, rng)
    draw_neural_rem_synapses(rctx, gctx)

    env_rgb = composite_premul_over(vista_rgb, room_surf, blur_radius=0.0)

    # Pass 3: Soft volumetric silver-blue moonlight shafts pouring diagonally from tall window
    beam_surf, bctx = make_surface(W, H)
    beams = [
        (450, 200, 175, 360, 0.16),
        (640, 210, 165, 340, 0.14),
    ]
    draw_animated_god_rays(bctx, t=1.4, rays=beams, slope=325.0, col_top="#DCF2FF", col_mid="#8BB8E8")
    beam_blur = blur_rgba_f32(surface_to_premul_rgba_f32(beam_surf)[:, :, :3], radius=14.0)
    env_rgb = 1.0 - (1.0 - env_rgb) * (1.0 - np.clip(beam_blur, 0.0, 1.0))

    # Multi-radius screen bloom on moon window, bedside lamp, 03:07 red clock, REM doorway & eyes
    env_lit = add_bloom(env_rgb, glow_surf, layers=((6.0, 0.45), (22.0, 0.36), (56.0, 0.28)))

    env_graded = apply_film_grade(
        env_lit,
        vignette_strength=0.22,
        grain_sigma=0.0066,
        contrast=1.05,
        saturation=1.07,
        warm_highlights=(1.02, 1.00, 0.98),
        cool_shadows=(0.94, 0.98, 1.05),
        seed=307,
    )

    # Pass 4: Blit graded bedroom plate & composite 100% canonical sleeper + drifting dream spores + caption
    plate_surf, _buf = rgba_f32_to_cairo_surface(env_graded, cache_key="frame3_sleep_plate")
    final_surf, fctx = make_surface(W, H)
    fctx.set_source_surface(plate_surf, 0, 0)
    fctx.paint()

    # Luminous moonlit + warm bedside lamp contrast pool directly behind sleeper (100% crisp black limbs!)
    draw_character_contrast_pool(fctx, cx=878, foot_y=926, radius_x=235, radius_y=280, col_hex="#DCEEFF", alpha=0.34)
    draw_character_contrast_pool(fctx, cx=785, foot_y=850, radius_x=165, radius_y=200, col_hex="#FFE2A8", alpha=0.22)

    # Canonical Male Sleeper bolted up in sleep-paralysis shock staring toward the REM doorway!
    draw_canonical_character(
        fctx,
        cx=878,
        foot_y=926,
        gender="male",
        yaw_deg=42,
        scale=1.24,
        outfit="casual",
        outfit_colors={
            "main": "#6B8EB8",
            "shirt": "#EEF4FA",
        },
        expr="worried",
        sweat=True,
        anim="strain",
        t=2.2,
        lean=-4.5,
        head_tilt=-3.5,
        shadow=True,
        shadow_col="#283452",
        shadow_alpha=0.36,
    )

    # Floating luminous cyan-silver REM dream motes drifting across the bedroom from doorway
    draw_animated_dust_motes(fctx, t=2.2, count=56, x_range=(360, 1580), y_range=(180, 900), col_hex="#CCF6FF", seed=707)

    # Clean floating Vietnamese kinetic caption & official top-right KÌ LẠ watermark
    draw_kinetic_caption(
        fctx,
        tokens=[
            ("Lúc", False, "#F4F7FA"),
            ("03:07 SÁNG", True, "#F5B841"),
            ("— ý thức đã tỉnh, nhưng cơ thể bị", False, "#F4F7FA"),
            ("KHÓA CỨNG.", True, "#F5B841"),
        ],
        grad_rgb=(0.03, 0.04, 0.08),
        grad_alpha=0.52,
    )
    draw_kila_watermark(fctx)

    out_rgb = surface_to_premul_rgba_f32(final_surf)[:, :, :3]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(out_rgb, out_path)
    print(f"Saved Frame 3 (Sleep Paralysis) -> {out_path}")


if __name__ == "__main__":
    render_frame(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frame_3_sleep_paralysis.png"))
