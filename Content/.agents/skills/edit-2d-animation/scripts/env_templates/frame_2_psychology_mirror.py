"""
Frame 2 — TÂM LÝ HỌC KỲ LẠ (Uncanny Psychology: The Strange-Face-in-the-Mirror Illusion)
1920x1080 procedural 2D vector documentary frame built with Edit-2d-animation engines.

Story Concept: "BẠN CÓ THỰC SỰ LÀ CHÍNH MÌNH? — Thí nghiệm nhìn vào gương trong ánh đèn mờ
khiến não bộ tự biến hình ảnh phản chiếu thành một 'kẻ lạ mặt' (Giovanni Caputo, 2010)."
"""

import math
import os
import random
import cairo
import numpy as np

from frame_common import draw_kinetic_caption, draw_badge_label, draw_kila_watermark
from environment_engine import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, persp_ray,
    make_surface, surface_to_premul_rgba_f32, rgba_f32_to_cairo_surface,
    blur_rgba_f32, add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    rounded_rect, draw_soft_glow_circle, fill_poly, stroke_poly,
    draw_character_contrast_pool, draw_monstera_leaf,
    draw_animated_god_rays, draw_animated_dust_motes,
)
from character_rig import draw_canonical_character


VP_X, VP_Y = 960.0, 488.0
BW_L, BW_R = 252.0, 1668.0
BW_T, BW_B = 136.0, 744.0


def build_observation_booth_vista() -> np.ndarray:
    """Softly blurred dimly lit observation booth visible through the one-way mirror window."""
    surf, ctx = make_surface(W, H)
    # Recessed muted blue-teal booth interior behind left-back window (x=298..602, y=224..458)
    bg = cairo.LinearGradient(300, 220, 300, 465)
    bg.add_color_stop_rgb(0.0, *hex_rgb("#1E333E"))
    bg.add_color_stop_rgb(0.6, *hex_rgb("#2C4A56"))
    bg.add_color_stop_rgb(1.0, *hex_rgb("#1D2E38"))
    ctx.set_source(bg)
    ctx.rectangle(290, 215, 325, 255)
    ctx.fill()

    # Soft overhead control booth desk lamp cone
    draw_soft_glow_circle(ctx, 450, 268, 125.0, hex_rgb("#9EE4E8"), 0.34)
    # Vintage reel-to-reel audio tape recorder silhouettes inside booth
    fill_poly(ctx, [(332, 348), (470, 348), (470, 456), (332, 456)], hex_rgb("#192932"))
    for rx in (368, 434):
        ctx.set_source_rgba(*hex_rgb("#689AA6"), 0.55)
        ctx.arc(rx, 384, 24, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(*hex_rgb("#192932"), 0.85)
        ctx.arc(rx, 384, 8, 0, 2 * math.pi)
        ctx.fill()
    # Faint researcher notebook & glowing green VU meter bars
    fill_poly(ctx, [(492, 376), (576, 376), (576, 456), (492, 456)], hex_rgb("#213742"))
    for vi in range(4):
        ctx.set_source_rgba(*hex_rgb("#5CE8A8"), 0.52)
        ctx.rectangle(505 + vi * 15, 405 - (vi % 3) * 8, 9, 18 + (vi % 3) * 8)
        ctx.fill()

    rgb = surface_to_premul_rgba_f32(surf)[:, :, :3]
    return blur_rgba_f32(rgb, radius=2.6)


def draw_psych_room_architecture(ctx: cairo.Context, gctx: cairo.Context):
    """Exact 1-point perspective mid-century psychology observation chamber."""
    # 1. Acoustic timber-framed ceiling
    cg = cairo.LinearGradient(0, 0, 0, BW_T)
    cg.add_color_stop_rgb(0.0, *hex_rgb("#314247"))
    cg.add_color_stop_rgb(1.0, *hex_rgb("#526A6F"))
    fill_poly(ctx, [(0, 0), (W, 0), (BW_R, BW_T), (BW_L, BW_T)], None)
    ctx.set_source(cg)
    ctx.fill()

    for bx in (430.0, 760.0, 1160.0, 1490.0):
        p_nl = persp_ray(bx - 16, BW_T, 1.56, VP_X, VP_Y)
        p_nr = persp_ray(bx + 16, BW_T, 1.56, VP_X, VP_Y)
        fill_poly(ctx, [p_nl, p_nr, (bx + 16, BW_T), (bx - 16, BW_T)], hex_rgb("#48372D"))

    # 2. Left & right perspective walls (muted sage-teal plaster + walnut lower dado)
    lw_g = cairo.LinearGradient(0, 0, BW_L, 0)
    lw_g.add_color_stop_rgb(0.0, *hex_rgb("#4E666B"))
    lw_g.add_color_stop_rgb(1.0, *hex_rgb("#88A3A3"))
    fill_poly(ctx, [(0, 0), (BW_L, BW_T), (BW_L, BW_B), (0, H)], None)
    ctx.set_source(lw_g)
    ctx.fill()

    rw_g = cairo.LinearGradient(BW_R, 0, W, 0)
    rw_g.add_color_stop_rgb(0.0, *hex_rgb("#829D9E"))
    rw_g.add_color_stop_rgb(1.0, *hex_rgb("#465D63"))
    fill_poly(ctx, [(BW_R, BW_T), (W, 0), (W, H), (BW_R, BW_B)], None)
    ctx.set_source(rw_g)
    ctx.fill()

    # Warm walnut lower wall paneling
    fill_poly(ctx, [(0, H - 305), (BW_L, BW_B - 178), (BW_L, BW_B), (0, H)], hex_rgb("#5A4133"))
    stroke_poly(ctx, [(0, H - 305), (BW_L, BW_B - 178)], hex_rgb("#9E7A5D"), lw=3.8)
    fill_poly(ctx, [(BW_R, BW_B - 178), (W, H - 305), (W, H), (BW_R, BW_B)], hex_rgb("#523B2E"))
    stroke_poly(ctx, [(BW_R, BW_B - 178), (W, H - 305)], hex_rgb("#927156"), lw=3.8)

    # High Venetian blind window slit on upper-left perspective wall casting cool moonlight stripes
    fill_poly(ctx, [(32, 165), (178, 224), (178, 520), (32, 578)], hex_rgb("#3A4D54"))
    fill_poly(ctx, [(42, 178), (168, 232), (168, 508), (42, 562)], hex_rgb("#B8DCE2"), 0.88)
    for si in range(9):
        u = si / 8.0
        y_l = lerp(192, 540, u)
        y_r = lerp(244, 494, u)
        stroke_poly(ctx, [(42, y_l), (168, y_r)], hex_rgb("#445D66"), lw=6.5)
    draw_soft_glow_circle(gctx, 112, 370, 180.0, hex_rgb("#A8E6EE"), 0.30)

    # 3. Back focal sage-cream acoustic wall (mid-light tone so black stick arms pop cleanly!)
    bw_g = cairo.LinearGradient(BW_L, BW_T, BW_R, BW_B)
    bw_g.add_color_stop_rgb(0.00, *hex_rgb("#A9BFBE"))
    bw_g.add_color_stop_rgb(0.50, *hex_rgb("#C4D5D0"))
    bw_g.add_color_stop_rgb(1.00, *hex_rgb("#9EB5B4"))
    ctx.rectangle(BW_L, BW_T, BW_R - BW_L, BW_B - BW_T)
    ctx.set_source(bw_g)
    ctx.fill()

    # Subtle vertical acoustic panel seams
    ctx.set_source_rgba(*hex_rgb("#688284"), 0.22)
    ctx.set_line_width(1.4)
    for px in range(int(BW_L + 88), int(BW_R), 118):
        ctx.move_to(px, BW_T + 14)
        ctx.line_to(px, BW_B - 122)
        ctx.stroke()

    # Structural top timber beam + warm oak lower dado on back wall
    fill_poly(ctx, [(BW_L, BW_T - 4), (BW_R, BW_T - 4), (BW_R, BW_T + 15), (BW_L, BW_T + 15)], hex_rgb("#543D2F"))
    fill_poly(ctx, [(BW_L, BW_B - 122), (BW_R, BW_B - 122), (BW_R, BW_B), (BW_L, BW_B)], hex_rgb("#8C6A4E"))
    stroke_poly(ctx, [(BW_L, BW_B - 122), (BW_R, BW_B - 122)], hex_rgb("#DFBF98"), lw=2.8)
    for px in range(int(BW_L + 30), int(BW_R - 140), 156):
        rounded_rect(ctx, px, BW_B - 106, 134, 80, 4)
        ctx.set_source_rgba(*hex_rgb("#664A35"), 0.42)
        ctx.set_line_width(1.8)
        ctx.stroke()

    # Cut out the recessed left-back one-way observation window (x=302..598, y=228..452)
    wx, wy, ww, wh = 302.0, 228.0, 296.0, 224.0
    fill_poly(ctx, [(wx - 10, wy - 10), (wx + ww + 10, wy - 10), (wx + ww + 10, wy + wh + 10), (wx - 10, wy + wh + 10)], hex_rgb("#48545A"))
    ctx.save()
    ctx.rectangle(wx, wy, ww, wh)
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.fill()
    ctx.restore()
    # Subtle glass glare diagonal + brushed frame
    ctx.save()
    ctx.rectangle(wx, wy, ww, wh)
    ctx.clip()
    fill_poly(ctx, [(wx + 35, wy), (wx + 115, wy), (wx + 25, wy + wh), (wx - 25, wy + wh)], hex_rgb("#D8F4F8"), alpha=0.12)
    fill_poly(ctx, [(wx + 145, wy), (wx + 178, wy), (wx + 88, wy + wh), (wx + 55, wy + wh)], hex_rgb("#D8F4F8"), alpha=0.08)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#38444A"))
    ctx.set_line_width(6.0)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.stroke()

    # Soft rounded "REC 00:59" badge in Nunito (ZERO harsh Consolas!)
    _bx, _by, _bw, _bh, dot_cx = draw_badge_label(
        ctx,
        right_x=wx + ww,
        center_y=wy - 28,
        text="REC 00:59",
        dot_hex="#FF4B4B",
        bg_hex="#212C33",
        text_hex="#FFE2E2",
        size=18.0,
        weight=800,
    )
    if dot_cx is not None:
        draw_soft_glow_circle(gctx, dot_cx, wy - 28, 24.0, hex_rgb("#FF4545"), 0.85)

    # 4. Warm sunlit honey-oak perspective floor + pale sand-cream woven rug (high contrast for black shoes!)
    fl_g = cairo.LinearGradient(0, BW_B, 0, H)
    fl_g.add_color_stop_rgb(0.00, *hex_rgb("#C49A6E"))
    fl_g.add_color_stop_rgb(0.45, *hex_rgb("#AC8058"))
    fl_g.add_color_stop_rgb(1.00, *hex_rgb("#7C583B"))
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
    tones = [hex_rgb("#BD9166"), hex_rgb("#CAA074"), hex_rgb("#AC8056"), hex_rgb("#B68A60")]
    for i in range(n_planks):
        bx0 = lerp(BW_L - 280, BW_R + 280, i / n_planks)
        bx1 = lerp(BW_L - 280, BW_R + 280, (i + 1) / n_planks)
        p0_n, p1_n = persp_ray(bx0, BW_B, 2.50, VP_X, VP_Y), persp_ray(bx1, BW_B, 2.50, VP_X, VP_Y)
        fill_poly(ctx, [(bx0, BW_B), (bx1, BW_B), p1_n, p0_n], tones[i % len(tones)], alpha=0.35)
        stroke_poly(ctx, [(bx0, BW_B), p0_n], hex_rgb("#5D4029"), lw=1.3, alpha=0.42)

    # Woven sand-cream psychological study rug (keeps character shoes 100% readable!)
    r_fl, r_fr = persp_ray(455, BW_B, 1.12, VP_X, VP_Y), persp_ray(1465, BW_B, 1.12, VP_X, VP_Y)
    r_nr, r_nl = persp_ray(1465, BW_B, 1.98, VP_X, VP_Y), persp_ray(455, BW_B, 1.98, VP_X, VP_Y)
    fill_poly(ctx, [r_fl, r_fr, r_nr, r_nl], hex_rgb("#E7DDD0"), alpha=0.94)
    for sc_in, col_h, lw in [(0.045, "#2F5A62", 4.6), (0.082, "#B36846", 2.4)]:
        q_fl = persp_ray(lerp(455, 1465, sc_in), BW_B, lerp(1.12, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_fr = persp_ray(lerp(1465, 455, sc_in), BW_B, lerp(1.12, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_nr = persp_ray(lerp(1465, 455, sc_in), BW_B, lerp(1.98, 1.12, sc_in * 0.9), VP_X, VP_Y)
        q_nl = persp_ray(lerp(455, 1465, sc_in), BW_B, lerp(1.98, 1.12, sc_in * 0.9), VP_X, VP_Y)
        stroke_poly(ctx, [q_fl, q_fr, q_nr, q_nl], hex_rgb(col_h), lw=lw, alpha=0.75, closed=True)
    ctx.restore()

    # Overhead mid-century frosted clinical pendant lamp hanging cleanly below ceiling header
    px_l, py_l = 960.0, 166.0
    stroke_poly(ctx, [(px_l, 0), (px_l, py_l - 8)], hex_rgb("#353F44"), lw=4.0)
    fill_poly(ctx, [(px_l - 64, py_l + 8), (px_l + 64, py_l + 8), (px_l + 30, py_l - 12), (px_l - 30, py_l - 12)], hex_rgb("#4A5C63"))
    ctx.set_source_rgb(*hex_rgb("#FFF5D6"))
    ctx.arc(px_l, py_l + 10, 14.0, 0, math.pi)
    ctx.fill()
    draw_soft_glow_circle(gctx, px_l, py_l + 14, 160.0, hex_rgb("#FFE5AA"), 0.36)


def draw_rorschach_wall_frame(ctx: cairo.Context, fx: float, fy: float, fw: float, fh: float):
    """Framed authentic symmetrical winged Rorschach inkblot plate on the right back wall."""
    fill_poly(ctx, [(fx + 5, fy + 7), (fx + fw + 5, fy + 7), (fx + fw + 5, fy + fh + 7), (fx + 5, fy + fh + 7)], hex_rgb("#3D4E50"), 0.24)
    fill_poly(ctx, [(fx, fy), (fx + fw, fy), (fx + fw, fy + fh), (fx, fy + fh)], hex_rgb("#5A4030"))
    fill_poly(ctx, [(fx + 10, fy + 10), (fx + fw - 10, fy + 10), (fx + fw - 10, fy + fh - 10), (fx + 10, fy + fh - 10)], hex_rgb("#F4EFE3"))

    cx = fx + fw * 0.5
    cy = fy + fh * 0.49
    # Classic symmetrical organic winged Rorschach Plate I silhouette + fine ink flecks
    for side in (-1, 1):
        ctx.new_path()
        ctx.move_to(cx, cy - 52)
        ctx.curve_to(cx + side * 14, cy - 56, cx + side * 26, cy - 36, cx + side * 34, cy - 42)
        ctx.curve_to(cx + side * 58, cy - 54, cx + side * 68, cy - 28, cx + side * 56, cy - 10)
        ctx.curve_to(cx + side * 66, cy + 4, cx + side * 50, cy + 28, cx + side * 30, cy + 20)
        ctx.curve_to(cx + side * 40, cy + 44, cx + side * 22, cy + 62, cx + side * 10, cy + 44)
        ctx.curve_to(cx + side * 6, cy + 56, cx + side * 2, cy + 52, cx, cy + 36)
        ctx.close_path()
        ctx.set_source_rgba(*hex_rgb("#243036"), 0.90)
        ctx.fill()
        # Symmetrical negative cutouts & tiny peripheral inkblot droplets
        ctx.set_source_rgb(*hex_rgb("#F4EFE3"))
        ctx.arc(cx + side * 22, cy - 16, 6.0, 0, 2 * math.pi)
        ctx.fill()
        ctx.arc(cx + side * 14, cy + 12, 4.5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(*hex_rgb("#243036"), 0.80)
        for dx_f, dy_f, fr in [(44, -48, 3.2), (62, -26, 2.5), (48, 34, 3.0)]:
            ctx.arc(cx + side * dx_f, cy + dy_f, fr, 0, 2 * math.pi)
            ctx.fill()


def draw_uncanny_cheval_mirror(ctx: cairo.Context, gctx: cairo.Context):
    """
    Centerpiece antique walnut standing cheval mirror (cx=965, y=218..820) containing the
    uncanny smiling reflection of the terrified female subject!
    """
    mx, my, mw, mh = 805.0, 220.0, 320.0, 510.0
    cx = mx + mw * 0.5

    # Ground contact shadow beneath cheval stand feet
    ctx.save()
    ctx.translate(cx, 836)
    ctx.scale(215, 22)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.18, 0.14, 0.10, 0.34)
    ctx.fill()

    # Turned walnut support pillars & splayed feet
    for side in (-1, 1):
        px = cx + side * (mw * 0.5 + 16)
        stroke_poly(ctx, [(px, my + mh * 0.38), (px, 810)], hex_rgb("#5A3B28"), lw=12.0)
        stroke_poly(ctx, [(px, 800), (px + side * 34, 834)], hex_rgb("#4B3020"), lw=11.0)
        stroke_poly(ctx, [(px, 800), (px - side * 26, 826)], hex_rgb("#4B3020"), lw=10.0)
        # Brass pivot knob
        ctx.set_source_rgb(*hex_rgb("#D2A44E"))
        ctx.arc(px, my + mh * 0.50, 8.5, 0, 2 * math.pi)
        ctx.fill()
    # Horizontal lower wood stretcher bar
    stroke_poly(ctx, [(cx - mw * 0.5 - 16, 774), (cx + mw * 0.5 + 16, 774)], hex_rgb("#5A3B28"), lw=9.0)

    def trace_mirror_arch(c_ctx, x, y, w, h):
        r = w * 0.5
        c_ctx.new_path()
        c_ctx.move_to(x, y + h)
        c_ctx.line_to(x, y + r * 0.64)
        c_ctx.curve_to(x, y + r * 0.10, x + w * 0.22, y, x + w * 0.5, y)
        c_ctx.curve_to(x + w * 0.78, y, x + w, y + r * 0.10, x + w, y + r * 0.64)
        c_ctx.line_to(x + w, y + h)
        c_ctx.close_path()

    # Outer carved walnut frame
    trace_mirror_arch(ctx, mx - 18, my - 18, mw + 36, mh + 36)
    fg = cairo.LinearGradient(mx - 18, my, mx + mw + 18, my + mh)
    fg.add_color_stop_rgb(0.0, *hex_rgb("#8C6040"))
    fg.add_color_stop_rgb(0.5, *hex_rgb("#65422B"))
    fg.add_color_stop_rgb(1.0, *hex_rgb("#452B1B"))
    ctx.set_source(fg)
    ctx.fill()

    # Inner antique brass molding trim
    trace_mirror_arch(ctx, mx - 5, my - 5, mw + 10, mh + 10)
    ctx.set_source_rgb(*hex_rgb("#C99E4E"))
    ctx.set_line_width(4.5)
    ctx.stroke()

    # --- CLIPPED MIRROR WORLD (Cool eerie cyan-silver reflection!) ---
    ctx.save()
    trace_mirror_arch(ctx, mx, my, mw, mh)
    ctx.clip()

    # Eerie silvered-cyan mirror depth gradient (mid-light so reflection's black limbs read clearly!)
    mg = cairo.LinearGradient(mx, my, mx + mw, my + mh)
    mg.add_color_stop_rgb(0.00, *hex_rgb("#6F9AA3"))
    mg.add_color_stop_rgb(0.42, *hex_rgb("#A6CBD0"))
    mg.add_color_stop_rgb(0.78, *hex_rgb("#79A3AC"))
    mg.add_color_stop_rgb(1.00, *hex_rgb("#4E727D"))
    ctx.set_source(mg)
    ctx.rectangle(mx, my, mw, mh)
    ctx.fill()

    # Subtle mirrored room horizon + warm reflected candlelight glow on left rim
    fill_poly(ctx, [(mx, my + mh * 0.76), (mx + mw, my + mh * 0.76), (mx + mw, my + mh), (mx, my + mh)], hex_rgb("#5D7D84"), alpha=0.45)
    draw_soft_glow_circle(ctx, mx + 52, my + mh * 0.68, 130.0, hex_rgb("#FFD996"), 0.32)

    # Eerie subtle concentric perceptual distortion rings (Troxler's fading illusion!)
    for rr in (78, 118, 158):
        ctx.set_source_rgba(*hex_rgb("#D4F8FF"), 0.16)
        ctx.set_line_width(2.0)
        ctx.arc(cx, my + 205, rr, 0, 2 * math.pi)
        ctx.stroke()

    # Subtle ghosted double-exposure neural echo behind the reflection!
    draw_canonical_character(
        ctx,
        cx=cx + 22,
        foot_y=my + mh + 120,
        gender="female",
        yaw_deg=352,
        scale=1.24,
        outfit="casual",
        outfit_colors={"main": "#6FA0AD", "shirt": "#DDF2F6", "skirt": "#395D68"},
        hair_color="#536878",
        skirt=True,
        hair_clip=False,
        expr="surprised",
        anim="idle",
        t=2.4,
        shadow=False,
        alpha=0.22,
    )

    # THE UNCANNY REFLECTION: While the real woman outside is terrified & looking right,
    # her mirror double faces STRAIGHT OUT with an unsettling wide happy smile!
    draw_canonical_character(
        ctx,
        cx=cx,
        foot_y=my + mh + 115,
        gender="female",
        yaw_deg=6,
        head_yaw_off=-8,
        scale=1.24,
        outfit="casual",
        outfit_colors={"main": "#B56E6C", "shirt": "#E4EFF0", "skirt": "#33525E"},
        hair_color="#78443C",
        skirt=True,
        hair_clip=True,
        expr="happy",
        anim="wave",
        motion_arcs=False,
        t=2.4,
        head_tilt=4.5,
        shadow=False,
        alpha=0.92,
    )

    # Subtle cool cyan mirror glass tint + diagonal glass specular sheen
    ctx.set_source_rgba(*hex_rgb("#8CD8E6"), 0.14)
    ctx.rectangle(mx, my, mw, mh)
    ctx.fill()
    fill_poly(ctx, [(mx + 30, my), (mx + 112, my), (mx - 10, my + 275), (mx - 10, my + 165)], hex_rgb("#FFFFFF"), alpha=0.14)
    fill_poly(ctx, [(mx + 145, my), (mx + 178, my), (mx - 10, my + 410), (mx - 10, my + 360)], hex_rgb("#FFFFFF"), alpha=0.09)
    ctx.restore()

    # Eerie pale-cyan shimmer glow around mirror glass perimeter
    gctx.save()
    trace_mirror_arch(gctx, mx, my, mw, mh)
    gctx.set_source_rgba(*hex_rgb("#8CECF5"), 0.24)
    gctx.set_line_width(14.0)
    gctx.stroke()
    gctx.restore()


def draw_psych_props(ctx: cairo.Context, gctx: cairo.Context):
    """Caputo warm dim candle-lamp table, potted Monstera, and glowing vintage EEG polygraph console."""
    # 1. Potted fenestrated Monstera plant in far-left midground (grounded cleanly)
    px, py = 186.0, 818.0
    ctx.save()
    ctx.translate(px, py + 48)
    ctx.scale(56, 16)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.16, 0.11, 0.08, 0.34)
    ctx.fill()
    # Ceramic planter pot
    fill_poly(ctx, [(px - 42, py - 24), (px + 42, py - 24), (px + 32, py + 48), (px - 32, py + 48)], hex_rgb("#B8744E"))
    fill_poly(ctx, [(px - 46, py - 32), (px + 46, py - 32), (px + 44, py - 18), (px - 44, py - 18)], hex_rgb("#CE8960"))
    # Stems & Monstera leaves from official environment_engine!
    for lx, ly, rot, rx, ry in [
        (px - 48, py - 118, -0.55, 42, 54),
        (px + 2, py - 155, 0.05, 46, 58),
        (px + 54, py - 108, 0.62, 40, 50),
        (px - 18, py - 84, -0.22, 34, 42),
    ]:
        stroke_poly(ctx, [(px, py - 26), (lx, ly + 12)], hex_rgb("#2C5D3D"), lw=4.5)
        draw_monstera_leaf(ctx, lx, ly, rot, rx, ry, dark_hex="#23543A", lit_hex="#68A464")

    # 2. Small round vintage candle-lamp side table cleanly left of mirror legs (x=698, y=682..848)
    tx, ty = 698.0, 686.0
    ctx.save()
    ctx.translate(tx, 846)
    ctx.scale(52, 13)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.20, 0.13, 0.07, 0.34)
    ctx.fill()
    # Central pedestal & feet
    stroke_poly(ctx, [(tx, ty + 14), (tx, 838)], hex_rgb("#5A3B26"), lw=11.0)
    stroke_poly(ctx, [(tx, 822), (tx - 34, 846)], hex_rgb("#4A301F"), lw=8.5)
    stroke_poly(ctx, [(tx, 822), (tx + 34, 846)], hex_rgb("#4A301F"), lw=8.5)
    # Round tabletop
    ctx.save()
    ctx.translate(tx, ty + 8)
    ctx.scale(56, 15)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#8C5D3C"))
    ctx.fill()
    ctx.set_source_rgba(*hex_rgb("#DFB484"), 0.55)
    ctx.set_line_width(2.0)
    ctx.stroke()

    # Dim warm glass candle-lamp (Caputo's iconic low-light setup!)
    fill_poly(ctx, [(tx - 15, ty + 4), (tx + 15, ty + 4), (tx + 10, ty - 12), (tx - 10, ty - 12)], hex_rgb("#C49442"))
    rounded_rect(ctx, tx - 14, ty - 52, 28, 40, 10)
    ctx.set_source_rgba(*hex_rgb("#FFF4C2"), 0.88)
    ctx.fill()
    ctx.set_source_rgb(*hex_rgb("#FFFFFF"))
    ctx.arc(tx, ty - 30, 6.5, 0, 2 * math.pi)
    ctx.fill()
    draw_soft_glow_circle(gctx, tx, ty - 30, 195.0, hex_rgb("#FFB44E"), 0.56)
    draw_soft_glow_circle(gctx, tx, ty - 30, 58.0, hex_rgb("#FFF4CC"), 0.92)

    # 3. Right Vintage EEG / Polygraph Brainwave Monitor Console (x=1470..1695, y=585..862)
    ex, ey, ew, eh = 1475.0, 590.0, 215.0, 265.0
    ctx.save()
    ctx.translate(ex + ew * 0.5, ey + eh + 8)
    ctx.scale(ew * 0.56, 18)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.16, 0.12, 0.08, 0.34)
    ctx.fill()

    # Brushed steel legs & cabinet housing
    for lx in (ex + 22, ex + ew - 22):
        stroke_poly(ctx, [(lx, ey + eh - 40), (lx, ey + eh + 8)], hex_rgb("#3C4C52"), lw=10.0)
    rounded_rect(ctx, ex, ey, ew, eh - 34, 10)
    eg = cairo.LinearGradient(ex, ey, ex + ew, ey + eh)
    eg.add_color_stop_rgb(0.0, *hex_rgb("#5A737A"))
    eg.add_color_stop_rgb(1.0, *hex_rgb("#394D54"))
    ctx.set_source(eg)
    ctx.fill()
    rounded_rect(ctx, ex, ey, ew, eh - 34, 10)
    ctx.set_source_rgb(*hex_rgb("#26353A"))
    ctx.set_line_width(3.0)
    ctx.stroke()

    # Glowing CRT Oscilloscope Brainwave Screen
    sx, sy, sw, sh = ex + 20, ey + 22, ew - 40, 112
    rounded_rect(ctx, sx, sy, sw, sh, 8)
    ctx.set_source_rgb(*hex_rgb("#10282C"))
    ctx.fill()
    # Subtle oscilloscope grid
    ctx.set_source_rgba(*hex_rgb("#3CD6B0"), 0.20)
    ctx.set_line_width(1.0)
    for gx in range(int(sx + 22), int(sx + sw), 22):
        ctx.move_to(gx, sy)
        ctx.line_to(gx, sy + sh)
    for gy in range(int(sy + 22), int(sy + sh), 22):
        ctx.move_to(sx, gy)
        ctx.line_to(sx + sw, gy)
    ctx.stroke()
    # Spiking EEG gamma wave trace!
    wave_pts = []
    for i in range(44):
        u = i / 43.0
        wx_p = sx + 8 + u * (sw - 16)
        spike = math.exp(-((u - 0.62) / 0.09) ** 2) * 32.0 * math.sin(u * 48.0)
        wy_p = sy + sh * 0.52 + math.sin(u * 26.0) * 9.0 + spike
        wave_pts.append((wx_p, wy_p))
    stroke_poly(ctx, wave_pts, hex_rgb("#68FFCC"), lw=2.8, alpha=0.96)
    stroke_poly(gctx, wave_pts, hex_rgb("#48FFB8"), lw=6.0, alpha=0.68)
    draw_soft_glow_circle(gctx, sx + sw * 0.55, sy + sh * 0.5, 92.0, hex_rgb("#48FFB8"), 0.30)

    # Dials & glowing amber/red indicator lamps below CRT
    for di, dx in enumerate([ex + 44, ex + 88, ex + 132]):
        ctx.set_source_rgb(*hex_rgb("#27353B"))
        ctx.arc(dx, ey + 174, 14, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#C9D6D8"))
        ctx.set_line_width(2.2)
        ctx.move_to(dx, ey + 174)
        ctx.line_to(dx + math.cos(-0.8 + di * 0.7) * 10, ey + 174 + math.sin(-0.8 + di * 0.7) * 10)
        ctx.stroke()
    for li, (lx_b, lcol) in enumerate([(ex + 168, "#FFB84D"), (ex + 188, "#FF5252")]):
        ctx.set_source_rgb(*hex_rgb(lcol))
        ctx.arc(lx_b, ey + 174, 5.2, 0, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, lx_b, ey + 174, 22.0, hex_rgb(lcol), 0.55)


def render_frame(out_path: str):
    # Pass 1: Softly blurred observation booth behind one-way window
    booth_rgb = build_observation_booth_vista()

    # Pass 2: Psychology chamber architecture, Rorschach print, uncanny cheval mirror & props
    room_surf, rctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    draw_psych_room_architecture(rctx, gctx)
    draw_rorschach_wall_frame(rctx, 1348.0, 228.0, 178.0, 224.0)
    draw_uncanny_cheval_mirror(rctx, gctx)
    draw_psych_props(rctx, gctx)

    env_rgb = composite_premul_over(booth_rgb, room_surf, blur_radius=0.0)

    # Pass 3: Soft cool diagonal Venetian-blind moonlight shafts contrasting with warm candle-lamp bloom
    beam_surf, bctx = make_surface(W, H)
    beams = [
        (165, 170, 135, 320, 0.13),
        (320, 140, 115, 290, 0.10),
    ]
    draw_animated_god_rays(bctx, t=1.5, rays=beams, slope=420.0, col_top="#CFF4FA", col_mid="#7DC8D6")
    beam_blur = blur_rgba_f32(surface_to_premul_rgba_f32(beam_surf)[:, :, :3], radius=14.0)
    env_rgb = 1.0 - (1.0 - env_rgb) * (1.0 - np.clip(beam_blur, 0.0, 1.0))

    env_lit = add_bloom(env_rgb, glow_surf, layers=((6.0, 0.45), (22.0, 0.36), (54.0, 0.26)))

    env_graded = apply_film_grade(
        env_lit,
        vignette_strength=0.22,
        grain_sigma=0.0066,
        contrast=1.05,
        saturation=1.06,
        warm_highlights=(1.03, 1.00, 0.96),
        cool_shadows=(0.95, 0.99, 1.04),
        seed=202,
    )

    # Pass 4: Composite cached graded room plate + living 100% canonical characters + dust motes + caption
    plate_surf, _buf = rgba_f32_to_cairo_surface(env_graded, cache_key="frame2_psych_plate")
    final_surf, fctx = make_surface(W, H)
    fctx.set_source_surface(plate_surf, 0, 0)
    fctx.paint()

    # Warm amber contrast pool behind female subject & soft cool-amber pool behind psychologist
    draw_character_contrast_pool(fctx, cx=552, foot_y=926, radius_x=225, radius_y=275, col_hex="#FFE2A8", alpha=0.30)
    draw_character_contrast_pool(fctx, cx=1326, foot_y=926, radius_x=215, radius_y=265, col_hex="#D6EFF2", alpha=0.24)

    # Canonical Female Subject (left of mirror, looking intently right in cold-sweat shock!)
    draw_canonical_character(
        fctx,
        cx=552,
        foot_y=926,
        gender="female",
        yaw_deg=64,
        scale=1.24,
        outfit="casual",
        outfit_colors={
            "main": "#CC6E5E",
            "shirt": "#FAF3EA",
            "skirt": "#344E5C",
        },
        skirt=True,
        hair_clip=True,
        expr="worried",
        sweat=True,
        anim="thinking",
        t=2.4,
        head_tilt=-2.5,
        shadow=True,
        shadow_col="#493C32",
        shadow_alpha=0.34,
    )

    # Canonical Male Psychologist (right beside EEG console, thoughtfully analyzing!)
    draw_canonical_character(
        fctx,
        cx=1326,
        foot_y=926,
        gender="male",
        yaw_deg=312,
        scale=1.24,
        outfit="suit",
        outfit_colors={
            "main": "#415D70",
            "lapel": "#53748A",
            "shirt": "#F6F8FA",
            "accent": "#B83B3B",
        },
        tie=True,
        glasses="rect",
        expr="thinking",
        anim="thinking",
        t=2.4,
        blink_phase=1.6,
        shadow=True,
        shadow_col="#493C32",
        shadow_alpha=0.34,
    )

    # Subtle drifting room dust motes catching lamp & moonlight
    draw_animated_dust_motes(fctx, t=2.4, count=48, x_range=(280, 1620), y_range=(180, 900), col_hex="#FFF2CA", seed=404)

    # Clean floating Vietnamese kinetic caption & official KÌ LẠ watermark
    draw_kinetic_caption(
        fctx,
        tokens=[
            ("Sau đúng", False, "#F4F7FA"),
            ("60 GIÂY", True, "#F5B841"),
            ("nhìn vào gương — não bạn tự vẽ ra", False, "#F4F7FA"),
            ("KẺ LẠ MẶT.", True, "#F5B841"),
        ],
        grad_rgb=(0.04, 0.04, 0.05),
        grad_alpha=0.48,
    )
    draw_kila_watermark(fctx)

    out_rgb = surface_to_premul_rgba_f32(final_surf)[:, :, :3]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(out_rgb, out_path)
    print(f"Saved Frame 2 (Psychology Mirror) -> {out_path}")


if __name__ == "__main__":
    render_frame(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frame_2_psychology_mirror.png"))
