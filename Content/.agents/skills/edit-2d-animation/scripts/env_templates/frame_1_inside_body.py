"""
Frame 1 — BÊN TRONG CƠ THỂ NGƯỜI (Inside the Human Body: Immune System Battlefield)
1920x1080 procedural 2D vector documentary frame built with Edit-2d-animation engines.

Story Concept: "CUỘC CHIẾN ĐẪM MÁU TRONG MẠCH MÁU? — Hàng triệu tế bào bạch cầu
đang tử chiến âm thầm bên trong cơ thể bạn ngay lúc này."
"""

import math
import os
import random
import cairo
import numpy as np

from frame_common import draw_kinetic_caption, draw_callout_note, draw_kila_watermark
from environment_engine import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, adjust_rgb,
    make_surface, surface_to_premul_rgba_f32, rgba_f32_to_cairo_surface,
    blur_rgba_f32, add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    rounded_rect, draw_soft_glow_circle, fill_poly, stroke_poly,
    draw_character_contrast_pool, draw_animated_god_rays, draw_animated_dust_motes,
)
from character_rig import draw_canonical_character


def draw_red_blood_cell(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    rot_deg: float,
    base_hex: str = "#C92D3C",
    rim_hex: str = "#F56E6E",
    dimple_hex: str = "#7C1524",
    alpha: float = 1.0,
):
    """Richly cel-shaded biconcave erythrocyte (red blood cell) with glossy specular arc."""
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(math.radians(rot_deg))

    # Outer soft drop shadow in plasma
    ctx.save()
    ctx.translate(rx * 0.08, ry * 0.14)
    ctx.scale(rx * 1.02, ry * 1.02)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.24, 0.03, 0.08, 0.22 * alpha)
    ctx.fill()

    # Main torus-disc body gradient
    g = cairo.RadialGradient(-rx * 0.25, -ry * 0.25, rx * 0.08, 0, 0, max(rx, ry) * 1.05)
    g.add_color_stop_rgba(0.00, *hex_rgb(rim_hex), alpha)
    g.add_color_stop_rgba(0.58, *hex_rgb(base_hex), alpha)
    g.add_color_stop_rgba(1.00, *hex_rgb(dimple_hex), alpha)
    ctx.save()
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source(g)
    ctx.fill()

    # Central biconcave sunken dimple
    dg = cairo.RadialGradient(rx * 0.06, ry * 0.08, rx * 0.04, 0, 0, max(rx, ry) * 0.56)
    dg.add_color_stop_rgba(0.00, *hex_rgb("#5A0D19"), 0.85 * alpha)
    dg.add_color_stop_rgba(0.72, *hex_rgb(dimple_hex), 0.55 * alpha)
    dg.add_color_stop_rgba(1.00, *hex_rgb(base_hex), 0.0)
    ctx.save()
    ctx.scale(rx * 0.54, ry * 0.52)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source(dg)
    ctx.fill()

    # Translucent glossy rim highlight
    ctx.save()
    ctx.scale(rx * 0.84, ry * 0.84)
    ctx.set_source_rgba(*hex_rgb("#FFD6C9"), 0.42 * alpha)
    ctx.set_line_width(2.4 / max(rx, ry) * 28.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.arc(0, 0, 0.86, math.radians(-148), math.radians(-42))
    ctx.stroke()
    ctx.restore()

    # Subtle lower rim catchlight
    ctx.save()
    ctx.scale(rx * 0.90, ry * 0.90)
    ctx.set_source_rgba(*hex_rgb("#FFA596"), 0.24 * alpha)
    ctx.set_line_width(1.6 / max(rx, ry) * 28.0)
    ctx.arc(0, 0, 0.92, math.radians(32), math.radians(122))
    ctx.stroke()
    ctx.restore()
    ctx.restore()


def draw_arterial_tunnel(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    """5-layer curved translucent arterial bloodstream tunnel with warm coral-gold plasma core."""
    vp_x, vp_y = 760.0, 455.0

    # Deep warm backlit plasma core (bright warm coral-peach center so black limbs NEVER dissolve!)
    bg = cairo.RadialGradient(vp_x, vp_y, 35, vp_x, vp_y, 1340)
    bg.add_color_stop_rgb(0.00, *hex_rgb("#FFE4C4"))
    bg.add_color_stop_rgb(0.20, *hex_rgb("#F4A488"))
    bg.add_color_stop_rgb(0.45, *hex_rgb("#C9555A"))
    bg.add_color_stop_rgb(0.75, *hex_rgb("#7A2334"))
    bg.add_color_stop_rgb(1.00, *hex_rgb("#3C0F1E"))
    ctx.set_source(bg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Luminous arterial vanishing point bloom
    draw_soft_glow_circle(gctx, vp_x, vp_y, 460.0, hex_rgb("#FFDAB5"), 0.56)
    draw_soft_glow_circle(gctx, vp_x, vp_y, 210.0, hex_rgb("#FFF4DF"), 0.72)

    # Organic concentric endothelial vessel muscle ribs receding into the lumen
    for ri in range(11):
        u = ri / 10.0
        rx = lerp(165.0, 1280.0, u ** 1.38)
        ry = lerp(112.0, 810.0, u ** 1.38)
        cx_r = lerp(vp_x, 960.0, u * 0.45) + math.sin(u * 4.5) * 24.0
        cy_r = lerp(vp_y, 520.0, u * 0.35) + math.cos(u * 3.8) * 14.0
        col = lerp_rgb("#F7B398", "#5A1628", u ** 0.85)
        lw = lerp(2.2, 22.0, u ** 1.4)

        # Wavy organic rib path
        pts = []
        n_seg = 48
        for k in range(n_seg):
            ang = (k / n_seg) * 2.0 * math.pi
            wob = 1.0 + 0.045 * math.sin(ang * 5.0 + ri * 1.1) + 0.025 * math.cos(ang * 8.0 - ri)
            pts.append((cx_r + math.cos(ang) * rx * wob, cy_r + math.sin(ang) * ry * wob))

        ctx.new_path()
        ctx.move_to(*pts[0])
        for k in range(n_seg):
            p0, p1 = pts[k], pts[(k + 1) % n_seg]
            mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            ctx.curve_to(lerp(p0[0], mx, 0.7), lerp(p0[1], my, 0.7), lerp(mx, p1[0], 0.3), lerp(my, p1[1], 0.3), p1[0], p1[1])
        ctx.close_path()
        ctx.set_source_rgba(col[0], col[1], col[2], 0.28 + 0.16 * u)
        ctx.set_line_width(lw)
        ctx.stroke()

        # Subtle glowing inner translucent rim edge
        ctx.set_source_rgba(*hex_rgb("#FFD4BC"), 0.18 * (1.0 - 0.55 * u))
        ctx.set_line_width(max(1.2, lw * 0.24))
        ctx.stroke()

    # Sweeping curved upper & lower vessel wall canopies framing the screen
    def trace_upper_wall():
        ctx.new_path()
        ctx.move_to(0, 0)
        ctx.line_to(W, 0)
        ctx.line_to(W, 212)
        ctx.curve_to(1560, 140, 1220, 88, 860, 112)
        ctx.curve_to(520, 134, 240, 178, 0, 252)
        ctx.close_path()

    top_g = cairo.LinearGradient(0, 0, 0, 265)
    top_g.add_color_stop_rgb(0.0, *hex_rgb("#441120"))
    top_g.add_color_stop_rgb(0.6, *hex_rgb("#88273A"))
    top_g.add_color_stop_rgb(1.0, *hex_rgb("#C44B54"))
    trace_upper_wall()
    ctx.set_source(top_g)
    ctx.fill()

    # Delicate branching capillary venules clipped STRICTLY inside the upper endothelial wall!
    ctx.save()
    trace_upper_wall()
    ctx.clip()
    for pts in [
        [(110, 165), (270, 112), (435, 86), (620, 52)],
        [(270, 112), (355, 138), (470, 122)],
        [(690, 92), (890, 62), (1140, 48), (1380, 86)],
        [(890, 62), (1020, 84), (1185, 92)],
        [(1310, 110), (1540, 86), (1790, 135)],
    ]:
        stroke_poly(ctx, pts, hex_rgb("#FFBCA8"), lw=2.4, alpha=0.22)
    ctx.restore()

    # Warm translucent wet rim highlight under upper arterial wall
    ctx.new_path()
    ctx.move_to(0, 252)
    ctx.curve_to(240, 178, 520, 134, 860, 112)
    ctx.curve_to(1220, 88, 1560, 140, W, 212)
    ctx.set_source_rgba(*hex_rgb("#FFAE9A"), 0.44)
    ctx.set_line_width(5.5)
    ctx.stroke()

    # Subtle lower arterial floor bed (mid-crimson-rose so bottom gradient blends smoothly)
    bot_g = cairo.LinearGradient(0, 865, 0, H)
    bot_g.add_color_stop_rgb(0.0, *hex_rgb("#B54450"))
    bot_g.add_color_stop_rgb(0.45, *hex_rgb("#7D2534"))
    bot_g.add_color_stop_rgb(1.0, *hex_rgb("#4B1422"))
    ctx.new_path()
    ctx.move_to(0, 912)
    ctx.curve_to(420, 862, 860, 918, 1280, 895)
    ctx.curve_to(1560, 880, 1760, 855, W, 878)
    ctx.line_to(W, H)
    ctx.line_to(0, H)
    ctx.close_path()
    ctx.set_source(bot_g)
    ctx.fill()


def draw_endothelial_platform(ctx: cairo.Context, gctx: cairo.Context):
    """
    Organic backlit endothelial valvular tissue shelf curving seamlessly out of the
    lower-left arterial wall (x=0..715, y=820..1080) — grounded organically in the vessel
    while giving our canonical scientist luminous peach-ivory contrast for black limbs!
    """
    # Deep organic root blending from lower-left arterial wall underneath the shelf
    root_g = cairo.LinearGradient(0, 830, 720, 1020)
    root_g.add_color_stop_rgb(0.0, *hex_rgb("#7A2334"))
    root_g.add_color_stop_rgb(0.55, *hex_rgb("#9B3846"))
    root_g.add_color_stop_rgb(1.0, *hex_rgb("#5A1727"))
    ctx.new_path()
    ctx.move_to(0, 808)
    ctx.curve_to(110, 832, 220, 845, 360, 842)
    ctx.curve_to(540, 838, 685, 862, 718, 902)
    ctx.curve_to(742, 932, 680, 976, 565, 995)
    ctx.curve_to(380, 1024, 150, 1035, 0, 1045)
    ctx.close_path()
    ctx.set_source(root_g)
    ctx.fill()

    def trace_top():
        ctx.new_path()
        ctx.move_to(0, 824)
        ctx.curve_to(120, 844, 245, 836, 465, 840)
        ctx.curve_to(625, 844, 715, 870, 708, 904)
        ctx.curve_to(700, 940, 565, 956, 395, 954)
        ctx.curve_to(220, 952, 95, 945, 0, 958)
        ctx.close_path()

    # Bright warm peach-ivory backlit top endothelial surface (high contrast for black shoes & legs!)
    top_g = cairo.RadialGradient(448, 882, 25, 420, 895, 390)
    top_g.add_color_stop_rgb(0.00, *hex_rgb("#FDE3D1"))
    top_g.add_color_stop_rgb(0.52, *hex_rgb("#F2B8A2"))
    top_g.add_color_stop_rgb(0.88, *hex_rgb("#D67D76"))
    top_g.add_color_stop_rgb(1.00, *hex_rgb("#B2545C"))
    trace_top()
    ctx.set_source(top_g)
    ctx.fill()

    # Subtle endothelial cellular membrane tiles clipped onto the sunlit tissue shelf
    ctx.save()
    trace_top()
    ctx.clip()
    for cx_c, cy_c, rx_c, ry_c in [
        (95, 896, 56, 20), (205, 878, 54, 19), (322, 870, 56, 20),
        (445, 868, 58, 20), (562, 878, 54, 19), (648, 902, 44, 16),
        (158, 926, 56, 19), (288, 922, 54, 18), (425, 928, 58, 19), (552, 922, 50, 17),
    ]:
        ctx.save()
        ctx.translate(cx_c, cy_c)
        ctx.scale(rx_c, ry_c)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(*hex_rgb("#B55658"), 0.24)
        ctx.set_line_width(1.7)
        ctx.stroke()
        ctx.save()
        ctx.translate(cx_c - 6, cy_c - 2)
        ctx.scale(rx_c * 0.24, ry_c * 0.24)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(*hex_rgb("#D47570"), 0.26)
        ctx.fill()
    ctx.restore()

    # Crisp wet specular rim along outer edge of endothelial ridge
    ctx.new_path()
    ctx.move_to(110, 842)
    ctx.curve_to(260, 838, 490, 840, 625, 855)
    ctx.curve_to(705, 868, 725, 904, 678, 932)
    ctx.set_source_rgba(*hex_rgb("#FFF0E2"), 0.56)
    ctx.set_line_width(2.8)
    ctx.stroke()
    draw_soft_glow_circle(gctx, 456, 882, 265.0, hex_rgb("#FFE4CA"), 0.28)


def draw_macrophage_sentinel(ctx: cairo.Context, gctx: cairo.Context, cx: float, cy: float, R: float = 152.0):
    """
    Translucent pearlescent cyan-white White Blood Cell (Macrophage) sentinel extending
    undulating amoeboid pseudopods toward invading pathogens, with glowing lobed nucleus.
    """
    # Strong bioluminescent cyan aura on bloom surface
    draw_soft_glow_circle(gctx, cx, cy, R * 2.15, hex_rgb("#5CE6FF"), 0.42)
    draw_soft_glow_circle(gctx, cx + R * 0.65, cy - R * 0.05, R * 1.15, hex_rgb("#B8F8FF"), 0.48)

    def trace_amoeboid():
        # Smooth organic amoeboid contour with 3 active reaching pseudopods toward the right
        ctx.new_path()
        ctx.move_to(cx - R * 0.88, cy - R * 0.42)
        # Top dome + upper-right reaching pseudopod
        ctx.curve_to(cx - R * 0.62, cy - R * 1.14, cx + R * 0.16, cy - R * 1.16, cx + R * 0.62, cy - R * 0.72)
        ctx.curve_to(cx + R * 0.96, cy - R * 0.96, cx + R * 1.56, cy - R * 0.88, cx + R * 1.66, cy - R * 0.60)
        ctx.curve_to(cx + R * 1.72, cy - R * 0.36, cx + R * 1.24, cy - R * 0.36, cx + R * 1.06, cy - R * 0.18)
        # Middle lunging pseudopod reaching straight toward pathogen
        ctx.curve_to(cx + R * 1.48, cy - R * 0.12, cx + R * 1.94, cy - R * 0.04, cx + R * 1.96, cy + R * 0.14)
        ctx.curve_to(cx + R * 1.98, cy + R * 0.34, cx + R * 1.44, cy + R * 0.30, cx + R * 1.02, cy + R * 0.32)
        # Lower-right wrapping pseudopod
        ctx.curve_to(cx + R * 1.32, cy + R * 0.62, cx + R * 1.56, cy + R * 0.88, cx + R * 1.34, cy + R * 1.06)
        ctx.curve_to(cx + R * 1.10, cy + R * 1.22, cx + R * 0.68, cy + R * 0.86, cx + R * 0.42, cy + R * 0.92)
        # Rounded trailing bottom-left body
        ctx.curve_to(cx - R * 0.18, cy + R * 1.18, cx - R * 0.86, cy + R * 0.96, cx - R * 1.04, cy + R * 0.44)
        ctx.curve_to(cx - R * 1.18, cy + R * 0.02, cx - R * 1.08, cy - R * 0.24, cx - R * 0.88, cy - R * 0.42)
        ctx.close_path()

    # Soft translucent outer membrane halo
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(1.06, 1.06)
    ctx.translate(-cx, -cy)
    trace_amoeboid()
    ctx.set_source_rgba(*hex_rgb("#8CEEFF"), 0.26)
    ctx.fill()
    ctx.restore()

    # Main pearlescent cytoplasm fill
    cg = cairo.RadialGradient(cx - R * 0.22, cy - R * 0.28, R * 0.12, cx + R * 0.18, cy + R * 0.12, R * 1.75)
    cg.add_color_stop_rgba(0.00, *hex_rgb("#FFFFFF"), 0.94)
    cg.add_color_stop_rgba(0.40, *hex_rgb("#CFF7FF"), 0.90)
    cg.add_color_stop_rgba(0.76, *hex_rgb("#6ECBE3"), 0.84)
    cg.add_color_stop_rgba(1.00, *hex_rgb("#3586A8"), 0.88)
    trace_amoeboid()
    ctx.set_source(cg)
    ctx.fill()

    # Clipped internal organelle craft: multi-lobed kidney/horseshoe macrophage nucleus + glowing lysosomes
    ctx.save()
    trace_amoeboid()
    ctx.clip()

    # Internal rim depth shading
    ctx.set_source_rgba(*hex_rgb("#1E5678"), 0.28)
    ctx.set_line_width(18.0)
    trace_amoeboid()
    ctx.stroke()

    # Glowing multi-lobed purple-indigo macrophage nucleus
    ng = cairo.RadialGradient(cx - R * 0.18, cy - R * 0.06, 8, cx - R * 0.10, cy + R * 0.02, R * 0.68)
    ng.add_color_stop_rgba(0.00, *hex_rgb("#9B92F0"), 0.92)
    ng.add_color_stop_rgba(0.55, *hex_rgb("#5A4E9E"), 0.90)
    ng.add_color_stop_rgba(1.00, *hex_rgb("#342B6E"), 0.88)
    ctx.new_path()
    ctx.move_to(cx - R * 0.56, cy - R * 0.20)
    ctx.curve_to(cx - R * 0.60, cy - R * 0.62, cx - R * 0.02, cy - R * 0.66, cx + R * 0.18, cy - R * 0.34)
    ctx.curve_to(cx + R * 0.34, cy - R * 0.08, cx + R * 0.05, cy + R * 0.02, cx + R * 0.18, cy + R * 0.24)
    ctx.curve_to(cx + R * 0.34, cy + R * 0.52, cx - R * 0.22, cy + R * 0.68, cx - R * 0.48, cy + R * 0.44)
    ctx.curve_to(cx - R * 0.66, cy + R * 0.26, cx - R * 0.52, cy + R * 0.02, cx - R * 0.56, cy - R * 0.20)
    ctx.close_path()
    ctx.set_source(ng)
    ctx.fill()
    ctx.set_source_rgba(*hex_rgb("#C9C4FF"), 0.48)
    ctx.set_line_width(2.4)
    ctx.stroke()

    # Glowing digestive enzyme lysosomes & vesicles inside cytoplasm
    vesicles = [
        (cx + R * 0.58, cy - R * 0.42, 13, "#FFF5B8"),
        (cx + R * 0.72, cy + R * 0.12, 15, "#8CFFFF"),
        (cx + R * 0.45, cy + R * 0.56, 11, "#FFE49E"),
        (cx + R * 1.18, cy + R * 0.12, 9, "#FFFFFF"),
        (cx + R * 1.05, cy - R * 0.52, 8, "#B8F8FF"),
        (cx - R * 0.72, cy + R * 0.28, 10, "#A6F0FF"),
        (cx + R * 0.24, cy - R * 0.74, 9, "#FFF2BA"),
    ]
    for vx, vy, vr, vc in vesicles:
        draw_soft_glow_circle(ctx, vx, vy, vr * 1.7, hex_rgb(vc), 0.55)
        ctx.set_source_rgba(*hex_rgb(vc), 0.90)
        ctx.arc(vx, vy, vr * 0.62, 0, 2 * math.pi)
        ctx.fill()

    # Crisp glass-like specular curved highlight across top-left dome
    ctx.new_path()
    ctx.move_to(cx - R * 0.72, cy - R * 0.32)
    ctx.curve_to(cx - R * 0.52, cy - R * 0.90, cx + R * 0.12, cy - R * 0.95, cx + R * 0.44, cy - R * 0.66)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.70)
    ctx.set_line_width(6.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()

    # Crisp luminous outer plasma membrane border
    trace_amoeboid()
    ctx.set_source_rgba(*hex_rgb("#E8FCFF"), 0.88)
    ctx.set_line_width(3.2)
    ctx.stroke()


def draw_pathogen_virus(
    ctx: cairo.Context,
    gctx: cairo.Context,
    cx: float,
    cy: float,
    R: float,
    rot_deg: float = 0.0,
    seed: int = 11,
):
    """Spiky bio-luminescent emerald-jade pathogen virus with glowing crimson-lime receptor spikes."""
    rng = random.Random(seed)
    draw_soft_glow_circle(gctx, cx, cy, R * 2.1, hex_rgb("#48F098"), 0.34)

    n_spikes = 14
    # Back & radial spikes with clubbed glowing tips
    for i in range(n_spikes):
        ang = math.radians(rot_deg) + (i / n_spikes) * 2.0 * math.pi + rng.uniform(-0.07, 0.07)
        s_len = R * rng.uniform(1.36, 1.54)
        bx, by = cx + math.cos(ang) * (R * 0.86), cy + math.sin(ang) * (R * 0.86)
        tx, ty = cx + math.cos(ang) * s_len, cy + math.sin(ang) * s_len
        nx, ny = -math.sin(ang), math.cos(ang)

        # Tapered stalk
        fill_poly(ctx, [
            (bx - nx * R * 0.085, by - ny * R * 0.085),
            (bx + nx * R * 0.085, by + ny * R * 0.085),
            (tx + nx * R * 0.045, ty + ny * R * 0.045),
            (tx - nx * R * 0.045, ty - ny * R * 0.045),
        ], hex_rgb("#1E5C4D"))

        # Glowing club crown
        ctx.save()
        ctx.translate(tx, ty)
        ctx.rotate(ang)
        ctx.scale(R * 0.14, R * 0.20)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        crown_col = "#A8FF68" if (i % 3 != 0) else "#FF6B6B"
        ctx.set_source_rgb(*hex_rgb(crown_col))
        ctx.fill()
        ctx.set_source_rgba(*hex_rgb("#102924"), 0.72)
        ctx.set_line_width(1.8)
        ctx.stroke()
        draw_soft_glow_circle(gctx, tx, ty, R * 0.36, hex_rgb(crown_col), 0.38)

    # Faceted dark-emerald capsid sphere
    cg = cairo.RadialGradient(cx - R * 0.30, cy - R * 0.30, R * 0.10, cx, cy, R * 1.05)
    cg.add_color_stop_rgb(0.00, *hex_rgb("#68E8A4"))
    cg.add_color_stop_rgb(0.45, *hex_rgb("#248C6A"))
    cg.add_color_stop_rgb(0.82, *hex_rgb("#134F43"))
    cg.add_color_stop_rgb(1.00, *hex_rgb("#0A2C2A"))
    ctx.set_source(cg)
    ctx.arc(cx, cy, R, 0, 2 * math.pi)
    ctx.fill()

    # Subtle icosahedral geometric facets on capsid surface
    ctx.save()
    ctx.arc(cx, cy, R, 0, 2 * math.pi)
    ctx.clip()
    hex_pts = [(cx + math.cos(math.radians(rot_deg + k * 60)) * R * 0.52, cy + math.sin(math.radians(rot_deg + k * 60)) * R * 0.52) for k in range(6)]
    stroke_poly(ctx, hex_pts, hex_rgb("#96FFBC"), lw=1.8, alpha=0.40, closed=True)
    for px, py in hex_pts:
        ox = cx + (px - cx) * 2.1
        oy = cy + (py - cy) * 2.1
        stroke_poly(ctx, [(px, py), (ox, oy)], hex_rgb("#96FFBC"), lw=1.4, alpha=0.30)
    # Interior glossy front-facing receptor buds
    for bx_o, by_o, br in [(-0.24, -0.22, 0.14), (0.28, -0.10, 0.12), (-0.06, 0.30, 0.13), (0.20, 0.24, 0.10)]:
        ctx.set_source_rgba(*hex_rgb("#B8FF78"), 0.82)
        ctx.arc(cx + bx_o * R, cy + by_o * R, br * R, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()

    # Outer rim crisp definition
    ctx.set_source_rgba(*hex_rgb("#88FFC0"), 0.55)
    ctx.set_line_width(2.4)
    ctx.arc(cx, cy, R, 0, 2 * math.pi)
    ctx.stroke()


def draw_antibody_y(ctx: cairo.Context, gctx: cairo.Context, x: float, y: float, scale: float, angle_deg: float):
    """Golden glowing Y-shaped antibody protein with crisp warm-amber outline so it pops over bright plasma."""
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(math.radians(angle_deg))
    ctx.scale(scale, scale)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    # Dark warm amber contrast casing
    ctx.set_source_rgba(*hex_rgb("#7A420C"), 0.78)
    ctx.set_line_width(8.2)
    ctx.move_to(0, 18)
    ctx.line_to(0, 0)
    ctx.line_to(-13, -14)
    ctx.move_to(0, 0)
    ctx.line_to(13, -14)
    ctx.stroke()
    # Bright golden core
    ctx.set_source_rgb(*hex_rgb("#FFD954"))
    ctx.set_line_width(4.8)
    ctx.move_to(0, 18)
    ctx.line_to(0, 0)
    ctx.line_to(-13, -14)
    ctx.move_to(0, 0)
    ctx.line_to(13, -14)
    ctx.stroke()
    # Specular white highlight
    ctx.set_source_rgb(*hex_rgb("#FFFCE6"))
    ctx.set_line_width(1.8)
    ctx.move_to(0, 15)
    ctx.line_to(0, 0)
    ctx.line_to(-11, -12)
    ctx.move_to(0, 0)
    ctx.line_to(11, -12)
    ctx.stroke()
    ctx.restore()
    draw_soft_glow_circle(gctx, x, y, 26.0 * scale, hex_rgb("#FFE07D"), 0.42)


def draw_bio_hud_callouts(ctx: cairo.Context):
    """Soft, plump, generously-scaled Nunito documentary note boxes (via official typography_engine)."""
    draw_callout_note(
        ctx,
        target_x=1035,
        target_y=328,
        anchor_x=965,
        anchor_y=218,
        title="ĐẠI THỰC BÀO (BẠCH CẦU)",
        subtitle="Đường kính 21 µm • Đang bao vây",
        accent_hex="#8CEEFF",
        title_size=26.0,
        sub_size=20.0,
        side="left",
    )
    draw_callout_note(
        ctx,
        target_x=1455,
        target_y=368,
        anchor_x=1488,
        anchor_y=222,
        title="VI-RÚT XÂM NHẬP",
        subtitle="Thụ thể gai • Bị khóa mục tiêu",
        accent_hex="#9BFF7A",
        title_size=26.0,
        sub_size=20.0,
        side="right",
    )


def render_frame(out_path: str):
    rng = random.Random(10101)

    # Pass 1: Arterial bloodstream tunnel + softly DOF-blurred background blood cells
    base_surf, ctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    draw_arterial_tunnel(ctx, gctx, rng)

    bg_cells_surf, bctx = make_surface(W, H)
    bg_cells = [
        (235, 345, 58, 34, -22), (430, 268, 44, 24, 18), (620, 372, 34, 20, -14),
        (760, 290, 28, 17, 30), (920, 345, 36, 22, -28), (1185, 295, 42, 24, 15),
        (1375, 278, 52, 30, -18), (1680, 262, 62, 36, 24), (1790, 520, 68, 38, -32),
        (1245, 760, 56, 32, 16), (860, 742, 46, 26, -12), (295, 585, 54, 30, 25),
        (145, 695, 64, 36, -15), (710, 565, 30, 18, 12), (1135, 650, 38, 22, -22),
    ]
    for cx_b, cy_b, rx_b, ry_b, rot_b in bg_cells:
        draw_red_blood_cell(bctx, cx_b, cy_b, rx_b, ry_b, rot_b, alpha=0.82)

    base_rgb = surface_to_premul_rgba_f32(base_surf)[:, :, :3]
    base_rgb = composite_premul_over(base_rgb, bg_cells_surf, blur_radius=4.2, opacity=0.86)

    # Pass 2: Volumetric arterial plasma light rays streaming out from the lumen depth
    ray_surf, rctx = make_surface(W, H)
    rays = [
        (540, 80, 160, 380, 0.14),
        (780, 60, 220, 440, 0.18),
        (1060, 80, 180, 360, 0.13),
    ]
    draw_animated_god_rays(rctx, t=0.8, rays=rays, slope=230.0, col_top="#FFF0D4", col_mid="#FF9C84")
    ray_blur = blur_rgba_f32(surface_to_premul_rgba_f32(ray_surf)[:, :, :3], radius=14.0)
    base_rgb = 1.0 - (1.0 - base_rgb) * (1.0 - np.clip(ray_blur, 0.0, 1.0))

    # Pass 3: Sharp midground hero action (endothelial deck, crisp erythrocytes, macrophage, pathogens, antibodies)
    mid_surf, mctx = make_surface(W, H)
    draw_endothelial_platform(mctx, gctx)

    # Crisp midground red blood cells framing the immune clash
    for cx_m, cy_m, rx_m, ry_m, rot_m in [
        (195, 470, 58, 34, -26),
        (795, 818, 62, 34, 14),
        (1245, 845, 58, 33, -18),
        (1755, 760, 66, 38, 22),
    ]:
        draw_red_blood_cell(mctx, cx_m, cy_m, rx_m, ry_m, rot_m, alpha=0.96)

    # Hero Macrophage Sentinel (center-right) & Invading Pathogen Cluster (right)
    draw_macrophage_sentinel(mctx, gctx, cx=1018.0, cy=515.0, R=148.0)

    # Back-right & lower-right secondary pathogens
    draw_pathogen_virus(mctx, gctx, cx=1645.0, cy=368.0, R=54.0, rot_deg=18.0, seed=21)
    draw_pathogen_virus(mctx, gctx, cx=1598.0, cy=698.0, R=60.0, rot_deg=-24.0, seed=33)
    # Main front pathogen being engaged by pseudopods!
    draw_pathogen_virus(mctx, gctx, cx=1448.0, cy=518.0, R=90.0, rot_deg=12.0, seed=7)

    # Glowing immune engagement energy sparks where macrophage meets pathogen!
    for sx, sy, sr, sc in [
        (1312, 524, 58, "#B8FFFF"),
        (1292, 466, 46, "#FFE88A"),
        (1335, 578, 42, "#9CFF9E"),
    ]:
        draw_soft_glow_circle(gctx, sx, sy, sr, hex_rgb(sc), 0.72)
        mctx.set_source_rgba(*hex_rgb("#FFFFFF"), 0.90)
        mctx.arc(sx, sy, 4.5, 0, 2 * math.pi)
        mctx.fill()

    # Golden Y-shaped antibodies homing in from left to lock onto pathogen spikes
    for ax, ay, asc, aang in [
        (782, 412, 0.92, 62),
        (838, 362, 0.80, 74),
        (1265, 392, 0.96, 108),
        (1322, 438, 1.02, 118),
        (1348, 608, 0.94, 58),
        (1498, 628, 0.84, -36),
        (1538, 412, 0.82, -142),
    ]:
        draw_antibody_y(mctx, gctx, ax, ay, asc, aang)

    # Minimalist scientific callout tags
    draw_bio_hud_callouts(mctx)

    env_rgb = composite_premul_over(base_rgb, mid_surf, blur_radius=0.0)
    env_lit = add_bloom(env_rgb, glow_surf, layers=((6.0, 0.44), (22.0, 0.36), (56.0, 0.28)))

    # Pass 4: Softly DOF-blurred extreme foreground erythrocytes (edges only — clear of characters & captions!)
    fg_surf, fgctx = make_surface(W, H)
    draw_red_blood_cell(fgctx, 64, 138, 115, 68, -32, base_hex="#9C1D2D", rim_hex="#DF565C", dimple_hex="#540A18", alpha=0.92)
    draw_red_blood_cell(fgctx, 1872, 868, 122, 70, 26, base_hex="#921828", rim_hex="#D64E54", dimple_hex="#4A0915", alpha=0.90)
    env_dof = composite_premul_over(env_lit, fg_surf, blur_radius=5.2, opacity=0.92)

    # Split-tone film grading + organic zero-banding micro-grain
    env_graded = apply_film_grade(
        env_dof,
        vignette_strength=0.22,
        grain_sigma=0.0068,
        contrast=1.05,
        saturation=1.08,
        warm_highlights=(1.03, 1.00, 0.96),
        cool_shadows=(0.97, 0.98, 1.03),
        seed=101,
    )

    # Pass 5: Blit graded plate into Cairo & draw 100% canonical scientist + floating plasma motes + caption + watermark
    plate_surf, _buf = rgba_f32_to_cairo_surface(env_graded, cache_key="frame1_body_plate")
    final_surf, fctx = make_surface(W, H)
    fctx.set_source_surface(plate_surf, 0, 0)
    fctx.paint()

    # Luminous peach-gold limb-contrast pool directly behind scientist so black limbs read at 100%!
    draw_character_contrast_pool(fctx, cx=456, foot_y=912, radius_x=230, radius_y=270, col_hex="#FFE2C8", alpha=0.34)

    # 100% Canonical Male Scientist (from character_rig.py) in crisp white labcoat pointing at the immune clash!
    draw_canonical_character(
        fctx,
        cx=456,
        foot_y=912,
        gender="male",
        yaw_deg=36,
        scale=1.24,
        outfit="labcoat",
        outfit_colors={
            "main": "#F2F6FA",
            "lapel": "#FFFFFF",
            "shirt": "#3D7A96",
            "accent": "#D6453A",
        },
        tie=True,
        glasses="round",
        expr="surprised",
        anim="present",
        sparkle=False,
        t=1.8,
        lean=4.5,
        shadow=True,
        shadow_col="#7C2E36",
        shadow_alpha=0.34,
    )

    # Drifting bioluminescent plasma particles across the scene
    draw_animated_dust_motes(fctx, t=1.8, count=58, x_range=(180, 1780), y_range=(140, 900), col_hex="#FFEBC8", seed=303)

    # Clean floating Vietnamese kinetic caption & official top-right KÌ LẠ watermark
    draw_kinetic_caption(
        fctx,
        tokens=[
            ("Mỗi giây trôi qua, hàng", False, "#F4F7FA"),
            ("TRIỆU TẾ BÀO", True, "#F5B841"),
            ("đang tử chiến", False, "#F4F7FA"),
            ("BÊN TRONG BẠN.", True, "#F5B841"),
        ],
        grad_rgb=(0.12, 0.02, 0.04),
        grad_alpha=0.52,
    )
    draw_kila_watermark(fctx)

    out_rgb = surface_to_premul_rgba_f32(final_surf)[:, :, :3]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(out_rgb, out_path)
    print(f"Saved Frame 1 (Inside Body) -> {out_path}")


if __name__ == "__main__":
    render_frame(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frame_1_inside_body.png"))
