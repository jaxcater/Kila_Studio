"""Procedural 1920x1080 illustration: Golden-Hour Cozy Living Room Interior (Noi That Nha) — Refined Edition."""

import math
import os
import random
import cairo
import numpy as np

from render_utils import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, adjust_rgb,
    make_surface, surface_to_premul_rgba_f32, blur_rgba_f32,
    add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    rounded_rect, draw_soft_glow_circle, fill_poly, stroke_poly, draw_cloud_bank,
)


VP_X, VP_Y = 960.0, 500.0
BW_L, BW_R = 275.0, 1645.0
BW_T, BW_B = 148.0, 748.0
WIN_X, WIN_Y, WIN_W, WIN_H = 435.0, 200.0, 565.0, 418.0


def persp_ray(bx: float, by: float, scale: float):
    return (VP_X + (bx - VP_X) * scale, VP_Y + (by - VP_Y) * scale)


def build_outdoor_garden_surface(rng: random.Random) -> np.ndarray:
    """Render softly out-of-focus sunlit afternoon garden behind the window glass for real depth of field!"""
    surf, ctx = make_surface(W, H)
    wx, wy, ww, wh = WIN_X - 8, WIN_Y - 8, WIN_W + 16, WIN_H + 16

    sky = cairo.LinearGradient(wx, wy, wx + ww * 0.4, wy + wh)
    sky.add_color_stop_rgb(0.00, *hex_rgb("#6BA6D6"))
    sky.add_color_stop_rgb(0.45, *hex_rgb("#B6D8E4"))
    sky.add_color_stop_rgb(0.82, *hex_rgb("#FBE0AF"))
    sky.add_color_stop_rgb(1.00, *hex_rgb("#FFECC4"))
    ctx.set_source(sky)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()

    sg = cairo.RadialGradient(wx + ww * 0.22, wy + wh * 0.24, 10, wx + ww * 0.22, wy + wh * 0.24, ww * 0.68)
    sg.add_color_stop_rgba(0.0, *hex_rgb("#FFFCEE"), 0.94)
    sg.add_color_stop_rgba(0.42, *hex_rgb("#FFE5AA"), 0.42)
    sg.add_color_stop_rgba(1.0, *hex_rgb("#FFE5AA"), 0.0)
    ctx.set_source(sg)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()

    draw_cloud_bank(ctx, wx + ww * 0.34, wy + wh * 0.30, 230, 56, hex_rgb("#FFFDF6"), hex_rgb("#F5DFC2"), 0.92, rng)
    draw_cloud_bank(ctx, wx + ww * 0.74, wy + wh * 0.25, 210, 48, hex_rgb("#FFFDF4"), hex_rgb("#E8D6C6"), 0.88, rng)

    hill_pts = [(wx, wy + wh)]
    for i in range(25):
        hx = wx + (i / 24.0) * ww
        hy = wy + wh * 0.72 - 26 * math.sin(i * 0.38 + 0.5) - 12 * math.cos(i * 0.85)
        hill_pts.append((hx, hy))
    hill_pts.append((wx + ww, wy + wh))
    fill_poly(ctx, hill_pts, hex_rgb("#88AEAE"), 0.86)

    # Soft painterly sunlit garden canopy (organic clusters blurred softly through glass!)
    tree_clusters = [
        (wx + ww * 0.14, wy + wh * 0.78, 125, 98, "#457446", "#8EBA5A"),
        (wx + ww * 0.44, wy + wh * 0.86, 140, 82, "#386842", "#7DAD52"),
        (wx + ww * 0.78, wy + wh * 0.74, 148, 112, "#366440", "#89B958"),
        (wx + ww * 0.96, wy + wh * 0.82, 118, 96, "#2D5538", "#74A44C"),
    ]
    for cx, cy, rx, ry, dark_h, lit_h in tree_clusters:
        dc, lc = hex_rgb(dark_h), hex_rgb(lit_h)
        for _ in range(38):
            ang = rng.uniform(0, 2 * math.pi)
            d = rng.random() ** 0.6
            px = cx + math.cos(ang) * rx * d * 0.78
            py = cy + math.sin(ang) * ry * d * 0.68
            pr = rng.uniform(16, 36)
            ctx.set_source_rgba(*dc, 0.92)
            ctx.arc(px + 6, py + 7, pr, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*lc, 0.84)
            ctx.arc(px - 5, py - 5, pr * 0.74, 0, 2 * math.pi)
            ctx.fill()

    # Soft photographic DOF blur for outdoor garden seen through interior window!
    arr = surface_to_premul_rgba_f32(surf)
    return blur_rgba_f32(arr, radius=3.8)


def draw_room_shell(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    # 1. Ceiling
    ceil_g = cairo.LinearGradient(0, 0, 0, BW_T)
    ceil_g.add_color_stop_rgb(0.0, *hex_rgb("#E3D6C3"))
    ceil_g.add_color_stop_rgb(1.0, *hex_rgb("#F0E6D6"))
    fill_poly(ctx, [(0, 0), (W, 0), (BW_R, BW_T), (BW_L, BW_T)], None)
    ctx.set_source(ceil_g)
    ctx.fill()

    # Exposed warm oak ceiling beams converging to VP + structural horizontal timber header beam!
    for bx in (470.0, 960.0, 1450.0):
        p_near_l = persp_ray(bx - 22, BW_T, 1.55)
        p_near_r = persp_ray(bx + 22, BW_T, 1.55)
        p_far_l = (bx - 22, BW_T)
        p_far_r = (bx + 22, BW_T)
        fill_poly(ctx, [p_near_l, p_near_r, p_far_r, p_far_l], hex_rgb("#966E4C"))
        if bx < VP_X:
            fill_poly(ctx, [p_near_r, (p_near_r[0], p_near_r[1] + 24), (p_far_r[0], p_far_r[1] + 15), p_far_r], hex_rgb("#6E4E34"))
        elif bx > VP_X:
            fill_poly(ctx, [p_near_l, (p_near_l[0], p_near_l[1] + 24), (p_far_l[0], p_far_l[1] + 15), p_far_l], hex_rgb("#6E4E34"))
        else:
            fill_poly(ctx, [p_near_l, (p_near_l[0], p_near_l[1] + 18), (p_far_l[0], p_far_l[1] + 12), p_far_l], hex_rgb("#7A583B"))

    # 2. Left & right side walls
    lw_g = cairo.LinearGradient(0, 0, BW_L, 0)
    lw_g.add_color_stop_rgb(0.0, *hex_rgb("#D8C7B1"))
    lw_g.add_color_stop_rgb(1.0, *hex_rgb("#EFE5D5"))
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.line_to(BW_L, BW_T)
    ctx.line_to(BW_L, BW_B)
    ctx.line_to(0, H)
    ctx.close_path()
    ctx.set_source(lw_g)
    ctx.fill()

    rw_g = cairo.LinearGradient(BW_R, 0, W, 0)
    rw_g.add_color_stop_rgb(0.0, *hex_rgb("#E3D6C3"))
    rw_g.add_color_stop_rgb(1.0, *hex_rgb("#C9B7A0"))
    ctx.new_path()
    ctx.move_to(BW_R, BW_T)
    ctx.line_to(W, 0)
    ctx.line_to(W, H)
    ctx.line_to(BW_R, BW_B)
    ctx.close_path()
    ctx.set_source(rw_g)
    ctx.fill()

    # 3. Back focal wall (leaving window opening transparent so blurred outdoor garden shines behind!)
    bw_g = cairo.LinearGradient(BW_L, BW_T, BW_R, BW_B)
    bw_g.add_color_stop_rgb(0.0, *hex_rgb("#F7EFE2"))
    bw_g.add_color_stop_rgb(0.55, *hex_rgb("#EFE5D4"))
    bw_g.add_color_stop_rgb(1.0, *hex_rgb("#E2D4C0"))
    ctx.save()
    ctx.rectangle(BW_L, BW_T, BW_R - BW_L, BW_B - BW_T)
    ctx.set_source(bw_g)
    ctx.fill()
    ctx.restore()

    # Structural horizontal oak header timber tying all 3 ceiling beams seamlessly to the back wall!
    fill_poly(ctx, [(BW_L, BW_T - 4), (BW_R, BW_T - 4), (BW_R, BW_T + 14), (BW_L, BW_T + 14)], hex_rgb("#886141"))
    fill_poly(ctx, [(BW_L, BW_T + 14), (BW_R, BW_T + 14), (BW_R, BW_T + 19), (BW_L, BW_T + 19)], hex_rgb("#5D4029"), 0.35)

    # Wood-slat accent wall behind right bookcase
    for sx in range(1255, int(BW_R - 10), 22):
        ctx.set_source_rgb(*hex_rgb("#B68A62"))
        ctx.rectangle(sx, BW_T + 14, 14, BW_B - BW_T - 32)
        ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#5A4230"))
        ctx.rectangle(sx + 14, BW_T + 14, 8, BW_B - BW_T - 32)
        ctx.fill()

    # Baseboards & crisp wall edges
    fill_poly(ctx, [(BW_L, BW_B - 20), (BW_R, BW_B - 20), (BW_R, BW_B), (BW_L, BW_B)], hex_rgb("#D5C4AC"))
    stroke_poly(ctx, [(BW_L, BW_B - 20), (BW_R, BW_B - 20)], hex_rgb("#BBA68B"), lw=1.6)
    fill_poly(ctx, [(0, H - 36), (BW_L, BW_B - 20), (BW_L, BW_B), (0, H)], hex_rgb("#C4B197"))
    fill_poly(ctx, [(BW_R, BW_B - 20), (W, H - 36), (W, H), (BW_R, BW_B)], hex_rgb("#B8A48B"))

    # Subtle architectural wainscoting chair-rail on left & right side walls for warmth and detail!
    stroke_poly(ctx, [(0, H - 290), (BW_L, BW_B - 175)], hex_rgb("#B5A188"), lw=3.0, alpha=0.55)
    stroke_poly(ctx, [(BW_R, BW_B - 175), (W, H - 290)], hex_rgb("#AB967E"), lw=3.0, alpha=0.55)

    stroke_poly(ctx, [(BW_L, BW_T + 14), (BW_L, BW_B)], hex_rgb("#BBA992"), lw=1.5, alpha=0.55)
    stroke_poly(ctx, [(BW_R, BW_T + 14), (BW_R, BW_B)], hex_rgb("#AF9B84"), lw=1.5, alpha=0.55)

    # 4. Warm Oak Hardwood Floor
    fl_g = cairo.LinearGradient(0, BW_B, 0, H)
    fl_g.add_color_stop_rgb(0.00, *hex_rgb("#C59A6E"))
    fl_g.add_color_stop_rgb(0.45, *hex_rgb("#B48458"))
    fl_g.add_color_stop_rgb(1.00, *hex_rgb("#966942"))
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
    plank_tones = [hex_rgb("#BA8D60"), hex_rgb("#C79C70"), hex_rgb("#AA7C50"), hex_rgb("#B8895C")]
    for i in range(n_planks):
        bx0 = lerp(BW_L - 260, BW_R + 260, i / n_planks)
        bx1 = lerp(BW_L - 260, BW_R + 260, (i + 1) / n_planks)
        p0_far, p1_far = (bx0, BW_B), (bx1, BW_B)
        p0_near, p1_near = persp_ray(bx0, BW_B, 2.45), persp_ray(bx1, BW_B, 2.45)
        fill_poly(ctx, [p0_far, p1_far, p1_near, p0_near], plank_tones[i % len(plank_tones)], alpha=0.38)
        stroke_poly(ctx, [p0_far, p0_near], hex_rgb("#6E4A2B"), lw=1.35, alpha=0.45)
        for j in range(3):
            u = ((j + 0.35 + (i % 3) * 0.27) % 0.92) + 0.05
            s_depth = 1.0 + (u ** 1.45) * 1.45
            stroke_poly(ctx, [persp_ray(bx0, BW_B, s_depth), persp_ray(bx1, BW_B, s_depth)], hex_rgb("#6E4A2B"), lw=1.2, alpha=0.35)

    ao_fl = cairo.LinearGradient(0, BW_B, 0, BW_B + 32)
    ao_fl.add_color_stop_rgba(0.0, *hex_rgb("#4B311B"), 0.32)
    ao_fl.add_color_stop_rgba(1.0, *hex_rgb("#4B311B"), 0.0)
    ctx.set_source(ao_fl)
    ctx.rectangle(0, BW_B, W, 32)
    ctx.fill()
    ctx.restore()

    # 5. Cut transparent window hole so blurred sunlit outdoor garden shows right through!
    wx, wy, ww, wh = WIN_X, WIN_Y, WIN_W, WIN_H
    fill_poly(ctx, [(wx - 14, wy - 14), (wx + ww + 14, wy - 14), (wx + ww + 14, wy + wh + 18), (wx - 14, wy + wh + 18)], hex_rgb("#8B6342"))
    fill_poly(ctx, [(wx - 24, wy + wh + 8), (wx + ww + 24, wy + wh + 8), (wx + ww + 30, wy + wh + 24), (wx - 30, wy + wh + 24)], hex_rgb("#B48559"))
    stroke_poly(ctx, [(wx - 24, wy + wh + 8), (wx + ww + 24, wy + wh + 8)], hex_rgb("#FFE9B8"), lw=2.2, alpha=0.75)

    ctx.save()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()
    ctx.restore()

    # Subtle diagonal glass sheen over window panes + mullions
    m_col = hex_rgb("#6E4D33")
    m_hi = hex_rgb("#E2B986")
    for frac in (1 / 3, 2 / 3):
        mx = wx + ww * frac
        ctx.set_source_rgb(*m_col)
        ctx.rectangle(mx - 5, wy, 10, wh)
        ctx.fill()
        ctx.set_source_rgba(m_hi[0], m_hi[1], m_hi[2], 0.55)
        ctx.rectangle(mx + 4, wy, 2, wh)
        ctx.fill()
    my = wy + wh * 0.52
    ctx.set_source_rgb(*m_col)
    ctx.rectangle(wx, my - 5, ww, 10)
    ctx.fill()
    ctx.set_source_rgba(m_hi[0], m_hi[1], m_hi[2], 0.65)
    ctx.rectangle(wx, my - 5, ww, 2)
    ctx.fill()

    ctx.set_source_rgb(*m_col)
    ctx.set_line_width(8.0)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.stroke()

    # Window bloom
    gctx.save()
    gctx.set_source_rgba(*hex_rgb("#FFE8B2"), 0.34)
    gctx.rectangle(wx, wy, ww, wh)
    gctx.fill()
    gctx.restore()

    # Curtain rod & translucent sheer linen curtains
    rod_y = wy - 20
    ctx.set_source_rgb(*hex_rgb("#8A6E43"))
    ctx.set_line_width(5.5)
    ctx.move_to(wx - 88, rod_y)
    ctx.line_to(wx + ww + 88, rod_y)
    ctx.stroke()
    for fx in (wx - 88, wx + ww + 88):
        ctx.set_source_rgb(*hex_rgb("#B3925B"))
        ctx.arc(fx, rod_y, 7.5, 0, 2 * math.pi)
        ctx.fill()

    for side, cx0 in ((-1, wx - 72), (1, wx + ww - 22)):
        cw = 98.0
        ch = BW_B - rod_y - 12
        for fold in range(5):
            fx = cx0 + fold * (cw / 5.0)
            fw = cw / 5.0 + 5.0
            fg = cairo.LinearGradient(fx, 0, fx + fw, 0)
            fg.add_color_stop_rgba(0.0, *hex_rgb("#FFF8EB"), 0.86)
            fg.add_color_stop_rgba(0.55, *hex_rgb("#EFE2CC"), 0.78)
            fg.add_color_stop_rgba(1.0, *hex_rgb("#D2BF9F"), 0.74)
            sway = side * (8.0 + fold * 2.5)
            ctx.new_path()
            ctx.move_to(fx, rod_y + 4)
            ctx.line_to(fx + fw, rod_y + 4)
            ctx.curve_to(fx + fw + sway * 0.4, rod_y + ch * 0.5, fx + fw + sway, rod_y + ch * 0.85, fx + fw + sway * 0.7, rod_y + ch)
            ctx.line_to(fx + sway * 0.5, rod_y + ch)
            ctx.curve_to(fx + sway * 0.8, rod_y + ch * 0.8, fx + sway * 0.3, rod_y + ch * 0.45, fx, rod_y + 4)
            ctx.close_path()
            ctx.set_source(fg)
            ctx.fill()


def draw_bookshelf_and_art(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    # Back-wall gallery frames
    frames = [(1048, 222, 168, 210, "sun_mountain"), (1048, 456, 168, 126, "botanical")]
    for fx, fy, fw, fh, art_type in frames:
        fill_poly(ctx, [(fx + 6, fy + 8), (fx + fw + 6, fy + 8), (fx + fw + 6, fy + fh + 8), (fx + 6, fy + fh + 8)], hex_rgb("#6E5844"), 0.24)
        fill_poly(ctx, [(fx, fy), (fx + fw, fy), (fx + fw, fy + fh), (fx, fy + fh)], hex_rgb("#8C623F"))
        fill_poly(ctx, [(fx + 8, fy + 8), (fx + fw - 8, fy + 8), (fx + fw - 8, fy + fh - 8), (fx + 8, fy + fh - 8)], hex_rgb("#FAF3E6"))
        ax, ay, aw, ah = fx + 20, fy + 20, fw - 40, fh - 40
        ctx.save()
        ctx.rectangle(ax, ay, aw, ah)
        ctx.clip()
        if art_type == "sun_mountain":
            ctx.set_source_rgb(*hex_rgb("#F2DEC0"))
            ctx.rectangle(ax, ay, aw, ah)
            ctx.fill()
            ctx.set_source_rgb(*hex_rgb("#D66F4D"))
            ctx.arc(ax + aw * 0.56, ay + ah * 0.36, 24, 0, 2 * math.pi)
            ctx.fill()
            fill_poly(ctx, [(ax, ay + ah), (ax + aw * 0.38, ay + ah * 0.48), (ax + aw * 0.78, ay + ah)], hex_rgb("#486960"))
            fill_poly(ctx, [(ax + aw * 0.28, ay + ah), (ax + aw * 0.72, ay + ah * 0.56), (ax + aw, ay + ah)], hex_rgb("#2C4844"))
        else:
            ctx.set_source_rgb(*hex_rgb("#EAE2D0"))
            ctx.rectangle(ax, ay, aw, ah)
            ctx.fill()
            ctx.set_source_rgb(*hex_rgb("#C99667"))
            ctx.arc(ax + aw * 0.5, ay + ah * 0.72, 34, math.pi, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(*hex_rgb("#3F6A4A"))
            ctx.set_line_width(2.4)
            ctx.move_to(ax + aw * 0.32, ay + ah * 0.85)
            ctx.curve_to(ax + aw * 0.45, ay + ah * 0.55, ax + aw * 0.58, ay + ah * 0.35, ax + aw * 0.72, ay + ah * 0.18)
            ctx.stroke()
            for lx, ly in [(0.45, 0.58), (0.55, 0.42), (0.63, 0.28)]:
                ctx.save()
                ctx.translate(ax + aw * lx, ay + ah * ly)
                ctx.rotate(-0.5)
                ctx.scale(10, 5)
                ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                ctx.restore()
                ctx.set_source_rgb(*hex_rgb("#4F7E58"))
                ctx.fill()
        ctx.restore()

    # Left perspective wall frame + sleek mid-century walnut side console peeking gracefully from left!
    p_tl, p_tr, p_br, p_bl = persp_ray(BW_L, 250, 1.24), persp_ray(BW_L, 250, 1.08), persp_ray(BW_L, 470, 1.08), persp_ray(BW_L, 470, 1.24)
    fill_poly(ctx, [(p_tl[0] + 6, p_tl[1] + 8), (p_tr[0] + 6, p_tr[1] + 8), (p_br[0] + 6, p_br[1] + 8), (p_bl[0] + 6, p_bl[1] + 8)], hex_rgb("#685543"), 0.20)
    fill_poly(ctx, [p_tl, p_tr, p_br, p_bl], hex_rgb("#8B6342"))
    q_tl, q_tr, q_br, q_bl = persp_ray(BW_L, 264, 1.225), persp_ray(BW_L, 264, 1.095), persp_ray(BW_L, 456, 1.095), persp_ray(BW_L, 456, 1.225)
    fill_poly(ctx, [q_tl, q_tr, q_br, q_bl], hex_rgb("#F9F1E4"))
    cx_f = (q_tl[0] + q_tr[0] + q_br[0] + q_bl[0]) * 0.25
    cy_f = (q_tl[1] + q_tr[1] + q_br[1] + q_bl[1]) * 0.25
    ctx.save()
    ctx.translate(cx_f, cy_f - 10)
    ctx.scale(26, 42)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#C96D4B"))
    ctx.fill()

    # Right perspective wall: cozy warm brass wall sconce + framed sketch balancing the composition!
    r_tl, r_tr, r_br, r_bl = persp_ray(BW_R, 280, 1.09), persp_ray(BW_R, 280, 1.25), persp_ray(BW_R, 480, 1.25), persp_ray(BW_R, 480, 1.09)
    fill_poly(ctx, [(r_tl[0] - 6, r_tl[1] + 8), (r_tr[0] - 6, r_tr[1] + 8), (r_br[0] - 6, r_br[1] + 8), (r_bl[0] - 6, r_bl[1] + 8)], hex_rgb("#5A4634"), 0.20)
    fill_poly(ctx, [r_tl, r_tr, r_br, r_bl], hex_rgb("#8B6342"))
    rq_tl, rq_tr, rq_br, rq_bl = persp_ray(BW_R, 294, 1.105), persp_ray(BW_R, 294, 1.235), persp_ray(BW_R, 466, 1.235), persp_ray(BW_R, 466, 1.105)
    fill_poly(ctx, [rq_tl, rq_tr, rq_br, rq_bl], hex_rgb("#F7EFE2"))
    rcx = (rq_tl[0] + rq_tr[0] + rq_br[0] + rq_bl[0]) * 0.25
    rcy = (rq_tl[1] + rq_tr[1] + rq_br[1] + rq_bl[1]) * 0.25
    # Minimalist organic sage arch print inside right frame
    ctx.save()
    ctx.translate(rcx, rcy + 14)
    ctx.scale(24, 48)
    ctx.arc(0, 0, 1.0, math.pi, 2 * math.pi)
    ctx.close_path()
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#5A7A68"))
    ctx.fill()

    # Tall Built-In Oak Bookcase on right of back wall
    bx, by, bw, bh = 1278.0, 185.0, 336.0, 563.0
    fill_poly(ctx, [(bx - 10, by + 6), (bx, by + 6), (bx, by + bh), (bx - 10, by + bh)], hex_rgb("#5A412C"), 0.28)
    fill_poly(ctx, [(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], hex_rgb("#6F4D33"))
    fill_poly(ctx, [(bx + 12, by + 12), (bx + bw - 12, by + 12), (bx + bw - 12, by + bh - 12), (bx + 12, by + bh - 12)], hex_rgb("#553A26"))

    shelf_ys = [by + 104, by + 196, by + 288, by + 380, by + 462]
    book_palette = [
        "#C85B43", "#3F6D67", "#E0A44D", "#425878", "#9B484B",
        "#6B8459", "#D7C4A3", "#8E654B", "#2F445B", "#C98556", "#EFE5D2",
    ]
    for si, sy in enumerate(shelf_ys):
        ctx.set_source_rgb(*hex_rgb("#9B704B"))
        ctx.rectangle(bx + 10, sy, bw - 20, 11)
        ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#C4966A"))
        ctx.rectangle(bx + 10, sy, bw - 20, 2.5)
        ctx.fill()
        ctx.set_source_rgba(0.12, 0.07, 0.04, 0.35)
        ctx.rectangle(bx + 12, sy + 11, bw - 24, 9)
        ctx.fill()

        cur_x = bx + 20
        top_lim = (shelf_ys[si - 1] + 15) if si > 0 else (by + 16)
        max_h = sy - top_lim - 4
        if si == 0:
            cur_x = bx + 24
            for _ in range(9):
                bw_k = rng.uniform(11, 20)
                bh_k = rng.uniform(max_h * 0.62, max_h * 0.92)
                if cur_x + bw_k > bx + bw - 115:
                    break
                ctx.set_source_rgb(*hex_rgb(rng.choice(book_palette)))
                ctx.rectangle(cur_x, sy - bh_k, bw_k, bh_k)
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.16)
                ctx.rectangle(cur_x + 2, sy - bh_k + 8, bw_k - 4, 3)
                ctx.fill()
                cur_x += bw_k + 1.5
            px = bx + bw - 68
            fill_poly(ctx, [(px - 22, sy - 38), (px + 22, sy - 38), (px + 16, sy), (px - 16, sy)], hex_rgb("#C66C49"))
            for v_off, v_len in [(-14, 145), (4, 195), (18, 120)]:
                ctx.set_source_rgb(*hex_rgb("#35613D"))
                ctx.set_line_width(2.0)
                ctx.move_to(px + v_off, sy - 36)
                ctx.curve_to(px + v_off - 12, sy + v_len * 0.35, px + v_off + 14, sy + v_len * 0.7, px + v_off - 4, sy + v_len)
                ctx.stroke()
                for li in range(7):
                    u = (li + 1) / 8.0
                    lx = px + v_off + math.sin(u * 5.0) * 10
                    ly = sy - 26 + u * (v_len + 18)
                    ctx.save()
                    ctx.translate(lx, ly)
                    ctx.rotate(rng.uniform(-0.8, 0.8))
                    ctx.scale(9.0, 5.5)
                    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                    ctx.restore()
                    ctx.set_source_rgb(*hex_rgb("#5A9152" if li % 2 == 0 else "#3E7043"))
                    ctx.fill()
        else:
            while cur_x < bx + bw - 34:
                if rng.random() < 0.16 and cur_x < bx + bw - 75:
                    if rng.random() < 0.55:
                        vx = cur_x + 20
                        ctx.set_source_rgb(*hex_rgb(rng.choice(["#E8D9C3", "#64847C", "#C97553"])))
                        ctx.save()
                        ctx.translate(vx, sy - 22)
                        ctx.scale(15, 22)
                        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                        ctx.restore()
                        ctx.fill()
                        ctx.rectangle(vx - 6, sy - 48, 12, 14)
                        ctx.fill()
                        cur_x += 48
                    else:
                        for k in range(3):
                            ctx.set_source_rgb(*hex_rgb(rng.choice(book_palette)))
                            ctx.rectangle(cur_x + 2, sy - (k + 1) * 11, 52, 10)
                            ctx.fill()
                        cur_x += 60
                else:
                    bw_k = rng.uniform(10, 19)
                    bh_k = rng.uniform(max_h * 0.58, max_h * 0.90)
                    if cur_x + bw_k > bx + bw - 18:
                        break
                    ctx.set_source_rgb(*hex_rgb(rng.choice(book_palette)))
                    ctx.rectangle(cur_x, sy - bh_k, bw_k, bh_k)
                    ctx.fill()
                    ctx.set_source_rgba(0, 0, 0, 0.15)
                    ctx.rectangle(cur_x + bw_k - 2, sy - bh_k, 2, bh_k)
                    ctx.fill()
                    cur_x += bw_k + 1.5

    cy0 = shelf_ys[-1] + 12
    ch0 = by + bh - cy0 - 12
    for di in range(2):
        dx = bx + 14 + di * ((bw - 32) * 0.5 + 4)
        dw = (bw - 32) * 0.5
        rounded_rect(ctx, dx, cy0, dw, ch0, 3)
        ctx.set_source_rgb(*hex_rgb("#8A603E"))
        ctx.fill()
        rounded_rect(ctx, dx + 8, cy0 + 8, dw - 16, ch0 - 16, 2)
        ctx.set_source_rgba(*hex_rgb("#5A3D26"), 0.35)
        ctx.set_line_width(1.6)
        ctx.stroke()
        hx = dx + (dw - 14 if di == 0 else 14)
        ctx.set_source_rgb(*hex_rgb("#E3BD72"))
        ctx.arc(hx, cy0 + ch0 * 0.45, 3.6, 0, 2 * math.pi)
        ctx.fill()


def draw_woven_area_rug(ctx: cairo.Context):
    p_fl, p_fr = persp_ray(455, BW_B, 1.14), persp_ray(1375, BW_B, 1.14)
    p_nr, p_nl = persp_ray(1375, BW_B, 2.02), persp_ray(455, BW_B, 2.02)

    fill_poly(ctx, [(p_fl[0] + 4, p_fl[1] + 4), (p_fr[0] + 4, p_fr[1] + 4), (p_nr[0] + 6, p_nr[1] + 7), (p_nl[0] + 6, p_nl[1] + 7)], hex_rgb("#4C3019"), 0.25)

    rg = cairo.LinearGradient(p_fl[0], p_fl[1], p_nr[0], p_nr[1])
    rg.add_color_stop_rgb(0.0, *hex_rgb("#EFE5D2"))
    rg.add_color_stop_rgb(0.5, *hex_rgb("#E5D6BD"))
    rg.add_color_stop_rgb(1.0, *hex_rgb("#D5C3A6"))
    ctx.new_path()
    ctx.move_to(*p_fl)
    ctx.line_to(*p_fr)
    ctx.line_to(*p_nr)
    ctx.line_to(*p_nl)
    ctx.close_path()
    ctx.set_source(rg)
    ctx.fill()

    for sc_in, col_h, lw in [(0.055, "#B76447", 4.5), (0.095, "#3E665E", 2.4)]:
        q_fl = persp_ray(lerp(455, 1375, sc_in), BW_B, lerp(1.14, 2.02, sc_in * 0.9))
        q_fr = persp_ray(lerp(1375, 455, sc_in), BW_B, lerp(1.14, 2.02, sc_in * 0.9))
        q_nr = persp_ray(lerp(1375, 455, sc_in), BW_B, lerp(2.02, 1.14, sc_in * 0.9))
        q_nl = persp_ray(lerp(455, 1375, sc_in), BW_B, lerp(2.02, 1.14, sc_in * 0.9))
        stroke_poly(ctx, [q_fl, q_fr, q_nr, q_nl], hex_rgb(col_h), lw=lw, alpha=0.72, closed=True)

    for k in range(1, 6):
        u = k / 6.0
        stroke_poly(ctx, [persp_ray(lerp(520, 1310, u), BW_B, 1.24), persp_ray(lerp(520, 1310, u), BW_B, 1.92)], hex_rgb("#C9B496"), lw=1.2, alpha=0.32)

    for side_a, side_b, dir_x in [(p_fl, p_nl, -14.0), (p_fr, p_nr, 14.0)]:
        for i in range(28):
            u = i / 27.0
            fx = lerp(side_a[0], side_b[0], u)
            fy = lerp(side_a[1], side_b[1], u)
            stroke_poly(ctx, [(fx, fy), (fx + dir_x * (0.7 + 0.5 * u), fy + 2.0)], hex_rgb("#E5D8C2"), lw=1.8, alpha=0.85)


def draw_sofa(ctx: cairo.Context):
    sx, sy = 445.0, 588.0
    sw, sh = 595.0, 205.0

    ctx.save()
    ctx.translate(sx + sw * 0.5 + 14, sy + sh + 6)
    ctx.scale(sw * 0.56, 28.0)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.16, 0.10, 0.05, 0.38)
    ctx.fill()

    for lx, tilt in [(sx + 34, -8), (sx + sw - 34, 8), (sx + 82, -4), (sx + sw - 82, 4)]:
        fill_poly(ctx, [(lx - 7, sy + sh - 38), (lx + 7, sy + sh - 38), (lx + tilt + 4, sy + sh + 8), (lx + tilt - 4, sy + sh + 8)], hex_rgb("#68452A"))

    rounded_rect(ctx, sx + 12, sy + sh - 46, sw - 24, 18, 5)
    ctx.set_source_rgb(*hex_rgb("#885D3B"))
    ctx.fill()

    rounded_rect(ctx, sx + 18, sy - 4, sw - 36, 120, 22)
    bg = cairo.LinearGradient(sx, sy, sx, sy + 120)
    bg.add_color_stop_rgb(0.0, *hex_rgb("#5A7562"))
    bg.add_color_stop_rgb(1.0, *hex_rgb("#3C5446"))
    ctx.set_source(bg)
    ctx.fill()

    cw = (sw - 68) / 3.0
    for i in range(3):
        cx = sx + 34 + i * cw
        rounded_rect(ctx, cx + 2, sy + 4, cw - 4, 102, 18)
        cg = cairo.LinearGradient(cx, sy + 4, cx + cw, sy + 106)
        cg.add_color_stop_rgb(0.0, *hex_rgb("#6F8D76" if i == 0 else "#65836D"))
        cg.add_color_stop_rgb(0.7, *hex_rgb("#4C6956"))
        cg.add_color_stop_rgb(1.0, *hex_rgb("#3A5243"))
        ctx.set_source(cg)
        ctx.fill()
        rounded_rect(ctx, cx + 2, sy + 4, cw - 4, 102, 18)
        ctx.set_source_rgba(*hex_rgb("#2C4034"), 0.55)
        ctx.set_line_width(1.8)
        ctx.stroke()
        ctx.set_source_rgba(*hex_rgb("#2B3D32"), 0.5)
        ctx.arc(cx + cw * 0.5, sy + 56, 3.8, 0, 2 * math.pi)
        ctx.fill()

    for i in range(3):
        cx = sx + 28 + i * ((sw - 56) / 3.0)
        scw = (sw - 56) / 3.0 - 3.0
        rounded_rect(ctx, cx, sy + 96, scw, 64, 14)
        sg = cairo.LinearGradient(cx, sy + 96, cx, sy + 160)
        sg.add_color_stop_rgb(0.0, *hex_rgb("#78967D"))
        sg.add_color_stop_rgb(0.45, *hex_rgb("#5A7863"))
        sg.add_color_stop_rgb(1.0, *hex_rgb("#3F5948"))
        ctx.set_source(sg)
        ctx.fill()
        stroke_poly(ctx, [(cx + 8, sy + 124), (cx + scw - 8, sy + 124)], hex_rgb("#8CAC91"), lw=1.4, alpha=0.4)

    for ax, is_left in [(sx, True), (sx + sw - 48, False)]:
        rounded_rect(ctx, ax, sy + 48, 48, 122, 18)
        ag = cairo.LinearGradient(ax, sy + 48, ax + 48, sy + 170)
        ag.add_color_stop_rgb(0.0, *hex_rgb("#7A987F" if is_left else "#68856F"))
        ag.add_color_stop_rgb(0.65, *hex_rgb("#4A6653"))
        ag.add_color_stop_rgb(1.0, *hex_rgb("#344B3C"))
        ctx.set_source(ag)
        ctx.fill()
        rounded_rect(ctx, ax, sy + 48, 48, 122, 18)
        ctx.set_source_rgba(*hex_rgb("#26392E"), 0.55)
        ctx.set_line_width(1.8)
        ctx.stroke()

    def draw_pillow(px, py, pw, ph, rot_deg, base_h, shade_h, stripe_h=None):
        ctx.save()
        ctx.translate(px, py)
        ctx.rotate(math.radians(rot_deg))
        rounded_rect(ctx, -pw * 0.5 + 4, -ph * 0.5 + 6, pw, ph, 16)
        ctx.set_source_rgba(0.10, 0.16, 0.12, 0.35)
        ctx.fill()
        rounded_rect(ctx, -pw * 0.5, -ph * 0.5, pw, ph, 16)
        pg = cairo.LinearGradient(-pw * 0.5, -ph * 0.5, pw * 0.5, ph * 0.5)
        pg.add_color_stop_rgb(0.0, *hex_rgb(base_h))
        pg.add_color_stop_rgb(1.0, *hex_rgb(shade_h))
        ctx.set_source(pg)
        ctx.fill()
        if stripe_h:
            ctx.save()
            rounded_rect(ctx, -pw * 0.5, -ph * 0.5, pw, ph, 16)
            ctx.clip()
            ctx.set_source_rgba(*hex_rgb(stripe_h), 0.72)
            ctx.rectangle(-pw * 0.5, -7, pw, 14)
            ctx.fill()
            ctx.restore()
        ctx.restore()

    draw_pillow(sx + 92, sy + 72, 76, 72, -12, "#DC7C54", "#A95232")
    draw_pillow(sx + 148, sy + 80, 68, 64, 8, "#F4E8D2", "#CFC0A6", "#C86F4B")
    draw_pillow(sx + sw - 92, sy + 74, 78, 74, 14, "#EAB855", "#BC8A32")

    ctx.new_path()
    ctx.move_to(sx + sw - 74, sy + 50)
    ctx.curve_to(sx + sw - 42, sy + 42, sx + sw + 2, sy + 48, sx + sw + 10, sy + 74)
    ctx.curve_to(sx + sw + 16, sy + 114, sx + sw + 14, sy + 152, sx + sw + 4, sy + 178)
    ctx.curve_to(sx + sw - 20, sy + 186, sx + sw - 46, sy + 182, sx + sw - 64, sy + 168)
    ctx.curve_to(sx + sw - 68, sy + 126, sx + sw - 78, sy + 82, sx + sw - 74, sy + 50)
    ctx.close_path()
    bg_t = cairo.LinearGradient(sx + sw - 74, sy + 50, sx + sw + 10, sy + 180)
    bg_t.add_color_stop_rgb(0.0, *hex_rgb("#FAF0DD"))
    bg_t.add_color_stop_rgb(0.6, *hex_rgb("#E7D6BC"))
    bg_t.add_color_stop_rgb(1.0, *hex_rgb("#C9B496"))
    ctx.set_source(bg_t)
    ctx.fill()
    for fi in range(4):
        fx = sx + sw - 54 + fi * 16
        stroke_poly(ctx, [(fx, sy + 56), (fx + 4, sy + 174)], hex_rgb("#B89F7F"), lw=1.4, alpha=0.45)


def draw_coffee_table_and_props(ctx: cairo.Context, gctx: cairo.Context):
    tx, ty = 635.0, 845.0
    tw = 520.0

    ctx.save()
    ctx.translate(tx + tw * 0.5 + 22, ty + 112)
    ctx.scale(tw * 0.54, 34.0)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.18, 0.11, 0.06, 0.34)
    ctx.fill()

    legs = [
        (tx + 46, ty + 28, tx + 24, ty + 122), (tx + tw - 46, ty + 28, tx + tw - 24, ty + 122),
        (tx + 105, ty + 18, tx + 92, ty + 96), (tx + tw - 105, ty + 18, tx + tw - 92, ty + 96),
    ]
    for x1, y1, x2, y2 in legs:
        ctx.set_source_rgb(*hex_rgb("#5B3B24"))
        ctx.set_line_width(11.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(x1, y1)
        ctx.line_to(x2, y2)
        ctx.stroke()

    fill_poly(ctx, [(tx + 78, ty + 72), (tx + tw - 78, ty + 72), (tx + tw - 54, ty + 92), (tx + 54, ty + 92)], hex_rgb("#7B5233"))
    # Stacked art magazines tucked on lower shelf
    fill_poly(ctx, [(tx + 148, ty + 68), (tx + 242, ty + 68), (tx + 246, ty + 78), (tx + 144, ty + 78)], hex_rgb("#D6CEBD"))
    fill_poly(ctx, [(tx + 152, ty + 60), (tx + 236, ty + 60), (tx + 240, ty + 69), (tx + 148, ty + 69)], hex_rgb("#C96D4B"))

    top_pts = [(tx + 48, ty - 14), (tx + tw - 48, ty - 14), (tx + tw + 18, ty + 36), (tx - 18, ty + 36)]
    fill_poly(ctx, [(tx - 18, ty + 36), (tx + tw + 18, ty + 36), (tx + tw + 14, ty + 52), (tx - 14, ty + 52)], hex_rgb("#684329"))
    tg = cairo.LinearGradient(tx, ty - 14, tx + tw, ty + 36)
    tg.add_color_stop_rgb(0.0, *hex_rgb("#C99666"))
    tg.add_color_stop_rgb(0.48, *hex_rgb("#A67247"))
    tg.add_color_stop_rgb(1.0, *hex_rgb("#885B37"))
    ctx.new_path()
    ctx.move_to(*top_pts[0])
    for p in top_pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source(tg)
    ctx.fill()
    stroke_poly(ctx, [(tx - 18, ty + 36), (tx + tw + 18, ty + 36)], hex_rgb("#DFB282"), lw=2.0, alpha=0.65)

    # Open hardcover book
    bx, by = tx + 110, ty + 4
    fill_poly(ctx, [(bx - 6, by + 16), (bx + 114, by + 16), (bx + 124, by + 26), (bx - 12, by + 26)], hex_rgb("#48301E"), 0.35)
    fill_poly(ctx, [(bx, by + 14), (bx + 112, by + 14), (bx + 120, by + 22), (bx - 6, by + 22)], hex_rgb("#35554F"))
    ctx.new_path()
    ctx.move_to(bx + 2, by + 16)
    ctx.curve_to(bx + 24, by + 2, bx + 44, by + 2, bx + 56, by + 14)
    ctx.curve_to(bx + 68, by + 2, bx + 90, by + 2, bx + 110, by + 16)
    ctx.line_to(bx + 116, by + 20)
    ctx.line_to(bx - 2, by + 20)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#FAF2E1"))
    ctx.fill()
    stroke_poly(ctx, [(bx + 56, by + 14), (bx + 56, by + 20)], hex_rgb("#B8A68C"), lw=1.6)

    # Steaming ceramic coffee mug
    mx, my = tx + 292, ty + 14
    ctx.save()
    ctx.translate(mx, my + 8)
    ctx.scale(24, 8)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#5A3B24"))
    ctx.fill()
    ctx.set_source_rgb(*hex_rgb("#E5D5BC"))
    ctx.set_line_width(4.5)
    ctx.arc(mx + 14, my - 8, 8.5, -math.pi * 0.45, math.pi * 0.45)
    ctx.stroke()
    rounded_rect(ctx, mx - 14, my - 24, 28, 30, 5)
    mg = cairo.LinearGradient(mx - 14, my, mx + 14, my)
    mg.add_color_stop_rgb(0.0, *hex_rgb("#FFF8EC"))
    mg.add_color_stop_rgb(0.65, *hex_rgb("#E5D6BE"))
    mg.add_color_stop_rgb(1.0, *hex_rgb("#C4B297"))
    ctx.set_source(mg)
    ctx.fill()
    ctx.save()
    ctx.translate(mx, my - 23)
    ctx.scale(13, 4.5)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#5C351E"))
    ctx.fill()
    for si, dx in enumerate((-6, 2, 8)):
        ctx.set_source_rgba(1.0, 0.98, 0.92, 0.38 - si * 0.06)
        ctx.set_line_width(2.2)
        ctx.move_to(mx + dx, my - 29)
        ctx.curve_to(mx + dx - 8, my - 46, mx + dx + 9, my - 64, mx + dx - 2, my - 84 - si * 8)
        ctx.stroke()

    # Ceramic vase with eucalyptus
    vx, vy = tx + 412, ty + 8
    ctx.save()
    ctx.translate(vx, vy + 7)
    ctx.scale(26, 9)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.18, 0.11, 0.06, 0.32)
    ctx.fill()
    ctx.new_path()
    ctx.move_to(vx - 16, vy + 6)
    ctx.curve_to(vx - 28, vy - 14, vx - 24, vy - 44, vx - 10, vy - 58)
    ctx.line_to(vx - 11, vy - 72)
    ctx.line_to(vx + 11, vy - 72)
    ctx.line_to(vx + 10, vy - 58)
    ctx.curve_to(vx + 24, vy - 44, vx + 28, vy - 14, vx + 16, vy + 6)
    ctx.close_path()
    vg = cairo.LinearGradient(vx - 26, vy - 40, vx + 26, vy - 20)
    vg.add_color_stop_rgb(0.0, *hex_rgb("#F7EBD8"))
    vg.add_color_stop_rgb(0.55, *hex_rgb("#D8C5AA"))
    vg.add_color_stop_rgb(1.0, *hex_rgb("#B09B7F"))
    ctx.set_source(vg)
    ctx.fill()
    for bx_end, by_end in [(-46, -155), (8, -172), (52, -148)]:
        ctx.set_source_rgb(*hex_rgb("#5A7156"))
        ctx.set_line_width(2.2)
        ctx.move_to(vx, vy - 70)
        ctx.curve_to(vx + bx_end * 0.4, vy - 108, vx + bx_end * 0.75, vy + by_end * 0.78, vx + bx_end, vy + by_end)
        ctx.stroke()
        for li in range(1, 6):
            u = li / 5.5
            lx = vx + bx_end * u
            ly = lerp(vy - 78, vy + by_end, u)
            for sgn in (-1, 1):
                ctx.save()
                ctx.translate(lx + sgn * 8, ly - 2)
                ctx.rotate(sgn * 0.55)
                ctx.scale(8.5, 6.2)
                ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                ctx.restore()
                ctx.set_source_rgb(*hex_rgb("#7BA07B" if sgn < 0 else "#5A805D"))
                ctx.fill()


def draw_armchair_and_lamp(ctx: cairo.Context, gctx: cairo.Context):
    lx_base, ly_base = 1525.0, 825.0
    ctx.save()
    ctx.translate(lx_base, ly_base)
    ctx.scale(42, 13)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#6E5634"))
    ctx.fill()
    ctx.set_source_rgb(*hex_rgb("#C9A259"))
    ctx.set_line_width(6.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(lx_base, ly_base - 4)
    ctx.curve_to(lx_base + 18, 520, lx_base - 18, 345, 1380, 392)
    ctx.stroke()

    sx, sy = 1380.0, 428.0
    cone = cairo.LinearGradient(sx, sy + 12, sx, sy + 365)
    cone.add_color_stop_rgba(0.0, *hex_rgb("#FFE59A"), 0.30)
    cone.add_color_stop_rgba(0.55, *hex_rgb("#FFC968"), 0.11)
    cone.add_color_stop_rgba(1.0, *hex_rgb("#FFB54C"), 0.0)
    fill_poly(ctx, [(sx - 44, sy + 18), (sx + 44, sy + 18), (sx + 175, sy + 375), (sx - 155, sy + 375)], None)
    ctx.set_source(cone)
    ctx.fill()

    ctx.save()
    ctx.translate(sx, sy + 16)
    ctx.scale(48, 12)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#FFF5CF"))
    ctx.fill()
    fill_poly(ctx, [(sx - 22, sy - 34), (sx + 22, sy - 34), (sx + 48, sy + 16), (sx - 48, sy + 16)], hex_rgb("#E2BA68"))
    stroke_poly(ctx, [(sx - 48, sy + 16), (sx + 48, sy + 16)], hex_rgb("#FFF0BF"), lw=2.2)
    draw_soft_glow_circle(gctx, sx, sy + 20, 185.0, hex_rgb("#FFCA68"), 0.44)
    draw_soft_glow_circle(gctx, sx, sy + 18, 58.0, hex_rgb("#FFF4CC"), 0.78)

    ax, ay = 1320.0, 645.0
    ctx.save()
    ctx.translate(ax + 108, ay + 232)
    ctx.scale(132, 32)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.16, 0.10, 0.05, 0.36)
    ctx.fill()

    for x1, y1, x2, y2 in [(ax + 24, ay + 150, ax + 8, ay + 236), (ax + 178, ay + 165, ax + 195, ay + 246), (ax + 155, ay + 135, ax + 174, ay + 205)]:
        ctx.set_source_rgb(*hex_rgb("#684429"))
        ctx.set_line_width(11.0)
        ctx.move_to(x1, y1)
        ctx.line_to(x2, y2)
        ctx.stroke()

    ctx.save()
    ctx.translate(ax + 146, ay + 72)
    ctx.rotate(math.radians(14))
    rounded_rect(ctx, -52, -74, 104, 148, 22)
    bg = cairo.LinearGradient(-52, -74, 52, 74)
    bg.add_color_stop_rgb(0.0, *hex_rgb("#D88253"))
    bg.add_color_stop_rgb(0.65, *hex_rgb("#B65E38"))
    bg.add_color_stop_rgb(1.0, *hex_rgb("#8B4326"))
    ctx.set_source(bg)
    ctx.fill()
    ctx.restore()

    fill_poly(ctx, [(ax + 8, ay + 124), (ax + 158, ay + 112), (ax + 188, ay + 158), (ax + 22, ay + 172)], hex_rgb("#CB7347"))
    fill_poly(ctx, [(ax + 22, ay + 172), (ax + 188, ay + 158), (ax + 184, ay + 188), (ax + 24, ay + 200)], hex_rgb("#9B4E2D"))

    ctx.set_source_rgb(*hex_rgb("#885B37"))
    ctx.set_line_width(14.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(ax + 12, ay + 120)
    ctx.curve_to(ax + 45, ay + 95, ax + 110, ay + 90, ax + 154, ay + 96)
    ctx.stroke()
    ctx.move_to(ax + 34, ay + 154)
    ctx.curve_to(ax + 85, ay + 132, ax + 148, ay + 126, ax + 198, ay + 132)
    ctx.stroke()


def draw_monstera_leaf(ctx: cairo.Context, lx: float, ly: float, rot: float, rx: float, ry: float, dc_h: str, lc_h: str):
    """Authentic fenestrated Monstera deliciosa leaf with real carved side splits & curved tropical lobes!"""
    ctx.save()
    ctx.translate(lx, ly)
    ctx.rotate(rot)

    lg = cairo.LinearGradient(-rx, -ry, rx, ry)
    lg.add_color_stop_rgb(0.0, *hex_rgb(lc_h))
    lg.add_color_stop_rgb(1.0, *hex_rgb(dc_h))

    # Build authentic deeply-lobed fenestrated heart-leaf contour (3 deep split notches on each side!)
    ctx.new_path()
    ctx.move_to(0, -ry)  # Pointed leaf apex
    # Right side descending with 3 carved split fenestrations
    ctx.curve_to(rx * 0.55, -ry * 0.90, rx * 0.96, -ry * 0.62, rx * 0.98, -ry * 0.36)
    ctx.line_to(rx * 0.36, -ry * 0.24)  # Split notch 1
    ctx.line_to(rx * 1.02, -ry * 0.14)
    ctx.curve_to(rx * 1.08, ry * 0.04, rx * 1.02, ry * 0.22, rx * 0.92, ry * 0.34)
    ctx.line_to(rx * 0.32, ry * 0.24)   # Split notch 2
    ctx.line_to(rx * 0.84, ry * 0.46)
    ctx.curve_to(rx * 0.72, ry * 0.76, rx * 0.34, ry * 0.94, 0, ry * 0.76)  # Heart base cleft
    # Left side ascending mirror with 3 carved split fenestrations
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

    # Delicate central vein & lobe ribs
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


def draw_indoor_plants(ctx: cairo.Context):
    px, py = 305.0, 815.0
    ctx.save()
    ctx.translate(px + 12, py + 12)
    ctx.scale(66, 20)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.16, 0.10, 0.05, 0.34)
    ctx.fill()

    fill_poly(ctx, [(px - 54, py - 95), (px + 54, py - 95), (px + 42, py + 8), (px - 42, py + 8)], hex_rgb("#C99E68"))
    fill_poly(ctx, [(px - 48, py - 42), (px + 48, py - 42), (px + 42, py + 8), (px - 42, py + 8)], hex_rgb("#8D6843"))
    for wy in range(-84, 2, 12):
        stroke_poly(ctx, [(px - 50, py + wy), (px + 50, py + wy)], hex_rgb("#6E4E2E"), lw=1.4, alpha=0.35)
    ctx.save()
    ctx.translate(px, py - 95)
    ctx.scale(52, 11)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#3D2B1F"))
    ctx.fill()

    leaves = [
        (-98, -245, -0.62, 56, 66, "#285B3A", "#569054"),
        (-32, -315, -0.20, 62, 74, "#347245", "#76AF5E"),
        (58, -288, 0.36, 58, 70, "#2E6A42", "#6CA45A"),
        (114, -214, 0.74, 52, 62, "#255536", "#50864F"),
        (-112, -162, -0.95, 48, 58, "#224F33", "#4A804A"),
        (16, -196, 0.10, 54, 64, "#3E7D4C", "#88BF6A"),
    ]
    for dx, dy, rot, rx, ry, dc_h, lc_h in leaves:
        lx, ly = px + dx, py + dy
        ctx.set_source_rgb(*hex_rgb("#35613B"))
        ctx.set_line_width(4.2)
        ctx.move_to(px + dx * 0.15, py - 94)
        ctx.curve_to(px + dx * 0.35, py - 155, lx - dx * 0.15, ly + 40, lx, ly + 12)
        ctx.stroke()
        draw_monstera_leaf(ctx, lx, ly, rot, rx, ry, dc_h, lc_h)


def draw_sleeping_cat(ctx: cairo.Context, cx: float, cy: float):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.save()
    ctx.translate(6, 12)
    ctx.scale(48, 16)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.28, 0.18, 0.08, 0.28)
    ctx.fill()

    cg = cairo.LinearGradient(-42, -24, 38, 16)
    cg.add_color_stop_rgb(0.0, *hex_rgb("#F4B264"))
    cg.add_color_stop_rgb(0.55, *hex_rgb("#D8823D"))
    cg.add_color_stop_rgb(1.0, *hex_rgb("#AC5C26"))
    ctx.save()
    ctx.scale(42, 23)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source(cg)
    ctx.fill()

    ctx.set_source_rgba(*hex_rgb("#9B4E1E"), 0.45)
    ctx.set_line_width(4.0)
    for sx in (-16, -2, 12):
        ctx.move_to(sx, -20)
        ctx.curve_to(sx - 4, -8, sx - 2, 2, sx + 4, 10)
        ctx.stroke()

    ctx.set_source_rgb(*hex_rgb("#CC7432"))
    ctx.set_line_width(9.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(34, 4)
    ctx.curve_to(24, 22, -16, 24, -36, 11)
    ctx.stroke()

    ctx.set_source_rgb(*hex_rgb("#E89B4E"))
    ctx.arc(-26, 2, 15.5, 0, 2 * math.pi)
    ctx.fill()
    fill_poly(ctx, [(-38, -6), (-36, -21), (-26, -12)], hex_rgb("#D9853D"))
    fill_poly(ctx, [(-22, -12), (-14, -22), (-12, -7)], hex_rgb("#D9853D"))
    ctx.set_source_rgb(*hex_rgb("#4A2912"))
    ctx.set_line_width(1.8)
    ctx.arc(-32, 3, 3.5, 0.2, math.pi - 0.2)
    ctx.stroke()
    ctx.arc(-21, 3, 3.5, 0.2, math.pi - 0.2)
    ctx.stroke()
    ctx.restore()


def draw_pendant_lamp(ctx: cairo.Context, gctx: cairo.Context):
    px, py = 960.0, 222.0
    ctx.set_source_rgb(*hex_rgb("#4B392A"))
    ctx.set_line_width(3.0)
    ctx.move_to(px, 0)
    ctx.line_to(px, py - 42)
    ctx.stroke()
    fill_poly(ctx, [(px - 10, py - 46), (px + 10, py - 46), (px + 14, py - 28), (px - 14, py - 28)], hex_rgb("#C9A258"))
    ctx.set_source_rgb(*hex_rgb("#FFF6D2"))
    ctx.arc(px, py + 12, 20, 0, 2 * math.pi)
    ctx.fill()
    draw_soft_glow_circle(gctx, px, py + 12, 145.0, hex_rgb("#FFCF72"), 0.36)
    draw_soft_glow_circle(gctx, px, py + 12, 42.0, hex_rgb("#FFF6D8"), 0.72)

    ctx.save()
    ctx.new_path()
    ctx.move_to(px - 22, py - 30)
    ctx.curve_to(px - 92, py - 22, px - 110, py + 16, px - 86, py + 34)
    ctx.line_to(px + 86, py + 34)
    ctx.curve_to(px + 110, py + 16, px + 92, py - 22, px + 22, py - 30)
    ctx.close_path()
    sg = cairo.LinearGradient(px, py - 30, px, py + 34)
    sg.add_color_stop_rgba(0.0, *hex_rgb("#B5844C"), 0.92)
    sg.add_color_stop_rgba(0.55, *hex_rgb("#E3B46F"), 0.78)
    sg.add_color_stop_rgba(1.0, *hex_rgb("#FFF0BF"), 0.65)
    ctx.set_source(sg)
    ctx.fill()
    for rx in (-68, -42, -16, 16, 42, 68):
        ctx.set_source_rgba(*hex_rgb("#7D5630"), 0.55)
        ctx.set_line_width(1.8)
        ctx.move_to(px + rx * 0.25, py - 30)
        ctx.curve_to(px + rx * 1.18, py - 10, px + rx * 1.24, py + 18, px + rx, py + 34)
        ctx.stroke()
    ctx.restore()


def build_soft_sunbeams(gctx: cairo.Context, rng: random.Random):
    """Feathered golden afternoon sunbeams + window floor projection rendered softly onto dedicated surfaces."""
    beam_surf, bctx = make_surface(W, H)

    # Projected golden window-pane sunlight on rug & hardwood floor
    for col_i in range(3):
        for row_i in range(2):
            u0, u1 = col_i / 3.0 + 0.016, (col_i + 1) / 3.0 - 0.016
            v0, v1 = row_i / 2.0 + 0.025, (row_i + 1) / 2.0 - 0.025

            def floor_pt(u, v):
                return (lerp(lerp(550.0, 1140.0, u), lerp(770.0, 1480.0, u), v), lerp(805.0, 1045.0, v))

            pts = [floor_pt(u0, v0), floor_pt(u1, v0), floor_pt(u1, v1), floor_pt(u0, v1)]
            pg = cairo.LinearGradient(pts[0][0], pts[0][1], pts[2][0], pts[2][1])
            pg.add_color_stop_rgba(0.0, *hex_rgb("#FFE7A0"), 0.30)
            pg.add_color_stop_rgba(1.0, *hex_rgb("#FFC66C"), 0.18)
            bctx.new_path()
            bctx.move_to(*pts[0])
            for p in pts[1:]:
                bctx.line_to(*p)
            bctx.close_path()
            bctx.set_source(pg)
            bctx.fill()

    # Softly feathered volumetric air sunbeams pouring through window panes
    beams = [
        (450, 210, 610, 210, 910, 1020, 680, 1020, 0.14),
        (635, 210, 800, 210, 1170, 1030, 945, 1030, 0.16),
        (825, 210, 985, 210, 1420, 1035, 1205, 1035, 0.13),
    ]
    for x1, y1, x2, y2, x3, y3, x4, y4, op in beams:
        bg = cairo.LinearGradient(x1, y1, x3, y3)
        bg.add_color_stop_rgba(0.00, *hex_rgb("#FFF5C8"), op * 1.15)
        bg.add_color_stop_rgba(0.55, *hex_rgb("#FFE194"), op * 0.60)
        bg.add_color_stop_rgba(1.00, *hex_rgb("#FFCF78"), 0.0)
        for target in (bctx, gctx):
            target.new_path()
            target.move_to(x1, y1)
            target.line_to(x2, y2)
            target.line_to(x3, y3)
            target.line_to(x4, y4)
            target.close_path()
            target.set_source(bg)
            target.fill()

    # Floating golden dust motes
    mote_surf, mctx = make_surface(W, H)
    for _ in range(72):
        u = rng.uniform(0.05, 0.92)
        v = rng.uniform(0.08, 0.88)
        mx = lerp(lerp(460, 975, u), lerp(740, 1385, u), v)
        my = lerp(240, 940, v)
        rad = rng.uniform(1.2, 2.8)
        a = rng.uniform(0.32, 0.78) * (1.0 - 0.35 * v)
        mctx.set_source_rgba(1.0, 0.97, 0.84, a)
        mctx.arc(mx, my, rad, 0, 2 * math.pi)
        mctx.fill()
        draw_soft_glow_circle(gctx, mx, my, rad * 4.0, hex_rgb("#FFE7A0"), a * 0.55)

    return beam_surf, mote_surf


def render_interior(out_path: str):
    rng = random.Random(202603)
    # 1. Softly blurred sunlit outdoor garden behind the window
    garden_rgb = build_outdoor_garden_surface(rng)[:, :, :3]

    # 2. Crisp interior architecture & furnishings over transparent window cutout
    room_surf, ctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)

    draw_room_shell(ctx, gctx, rng)
    draw_bookshelf_and_art(ctx, gctx, rng)
    draw_woven_area_rug(ctx)
    draw_sofa(ctx)
    draw_armchair_and_lamp(ctx, gctx)
    draw_indoor_plants(ctx)
    draw_sleeping_cat(ctx, 1175.0, 956.0)
    draw_coffee_table_and_props(ctx, gctx)
    draw_pendant_lamp(ctx, gctx)

    # Composite room cleanly over softly blurred outdoor garden!
    comp = composite_premul_over(garden_rgb, room_surf, blur_radius=0.0)

    # 3. Softly feathered sunbeams (screen blended!) + crisp dust motes + warm bloom
    beam_surf, mote_surf = build_soft_sunbeams(gctx, rng)
    beam_blur = blur_rgba_f32(surface_to_premul_rgba_f32(beam_surf)[:, :, :3], radius=9.5)
    comp = 1.0 - (1.0 - comp) * (1.0 - np.clip(beam_blur, 0.0, 1.0))
    comp = composite_premul_over(comp, mote_surf, blur_radius=0.0)
    comp = add_bloom(comp, glow_surf, layers=((7.0, 0.40), (24.0, 0.34), (58.0, 0.26)))

    final_rgb = apply_film_grade(
        comp,
        vignette_strength=0.22,
        grain_sigma=0.0065,
        contrast=1.04,
        saturation=1.06,
        warm_highlights=(1.03, 1.00, 0.95),
        cool_shadows=(0.98, 0.99, 1.02),
        seed=303,
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(final_rgb, out_path)
    print(f"Saved interior artwork -> {out_path}")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "noi_that_nha.png")
    render_interior(out)
