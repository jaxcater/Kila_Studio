"""
Random Cinematic 2D Documentary Video Frame Showcase (1920x1080)
Built 100% with the official `.agents/skills/edit-2d-animation` engines:
  - `environment_engine.py` (4-pass atmospheric rendering, 1-pt perspective, bloom,
    animated water reflection, soft DOF outdoor vista, film grade + grain)
  - `character_rig.py` (100% canonical Male & Female 360° human character models)
  - Reference-style word-by-word kinetic typography & official `KÌ LẠ` watermark.

Scene: 1920s Coastal Observatory Archive Study at Golden-Violet Twilight —
Two investigators examine a mysterious vanished maritime coordinate by oil lamp
as sunset light pours through vaulted triple-arch sea windows.
"""

import math
import os
import random
import sys
import cairo
import numpy as np
from PIL import Image

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SKILL_SCRIPTS = os.path.join(_ROOT, ".agents", "skills", "edit-2d-animation", "scripts")
_BRAND_DIR = os.path.join(_ROOT, ".agents", "skills", "edit-2d-animation", "references", "brand")
if _SKILL_SCRIPTS not in sys.path:
    sys.path.insert(0, _SKILL_SCRIPTS)

from environment_engine import (
    W, H, hex_rgb, lerp, lerp_rgb, clamp, adjust_rgb, persp_ray,
    make_surface, surface_to_premul_rgba_f32, rgba_f32_to_cairo_surface,
    blur_rgba_f32, add_bloom, composite_premul_over, apply_film_grade, save_rgb_png,
    synthesize_water_reflection, rounded_rect, draw_soft_glow_circle,
    fill_poly, stroke_poly, draw_character_contrast_pool,
    draw_painterly_cloud_ribbon, draw_clean_crescent_moon,
    draw_animated_god_rays, draw_animated_dust_motes, draw_fern,
)
from character_rig import draw_canonical_character


VP_X, VP_Y = 960.0, 492.0
BW_L, BW_R = 250.0, 1670.0
BW_T, BW_B = 138.0, 742.0
SEA_HORIZON_Y = 508

# 3 vaulted panoramic arched windows across the back wall
ARCH_WINDOWS = [
    (468.0, 204.0, 286.0, 412.0),
    (817.0, 188.0, 286.0, 428.0),
    (1166.0, 204.0, 286.0, 412.0),
]


def trace_arched_window(ctx: cairo.Context, x: float, y: float, w: float, h: float):
    r = w * 0.5
    arch_cy = y + r * 0.68
    ctx.new_path()
    ctx.move_to(x, y + h)
    ctx.line_to(x, arch_cy)
    ctx.curve_to(x, y + r * 0.12, x + w * 0.22, y, x + w * 0.5, y)
    ctx.curve_to(x + w * 0.78, y, x + w, y + r * 0.12, x + w, arch_cy)
    ctx.line_to(x + w, y + h)
    ctx.close_path()


def build_outdoor_twilight_sea_vista(rng: random.Random) -> np.ndarray:
    """Softly DOF-blurred dramatic twilight sea, distant misty cliffs, lighthouse beam & rippled sunset bay."""
    surf, ctx = make_surface(W, H)
    glow, gctx = make_surface(W, H)

    # Luminous golden-rose-violet sunset sky
    sky = cairo.LinearGradient(0, 140, 0, SEA_HORIZON_Y + 12)
    sky.add_color_stop_rgb(0.00, *hex_rgb("#1C224A"))
    sky.add_color_stop_rgb(0.28, *hex_rgb("#483364"))
    sky.add_color_stop_rgb(0.58, *hex_rgb("#A84B66"))
    sky.add_color_stop_rgb(0.80, *hex_rgb("#E88558"))
    sky.add_color_stop_rgb(0.94, *hex_rgb("#FFCA74"))
    sky.add_color_stop_rgb(1.00, *hex_rgb("#FFF0B8"))
    ctx.set_source(sky)
    ctx.rectangle(420, 140, 1100, SEA_HORIZON_Y - 120)
    ctx.fill()

    # Radiant setting sun resting right above the ocean horizon through the center arch!
    sun_x, sun_y = 955.0, float(SEA_HORIZON_Y - 14)
    sg = cairo.RadialGradient(sun_x, sun_y, 8, sun_x, sun_y, 380)
    sg.add_color_stop_rgba(0.00, *hex_rgb("#FFFBE2"), 0.96)
    sg.add_color_stop_rgba(0.22, *hex_rgb("#FFD282"), 0.65)
    sg.add_color_stop_rgba(0.55, *hex_rgb("#E8765A"), 0.22)
    sg.add_color_stop_rgba(1.00, *hex_rgb("#483364"), 0.0)
    ctx.set_source(sg)
    ctx.rectangle(420, 140, 1100, SEA_HORIZON_Y - 120)
    ctx.fill()
    draw_soft_glow_circle(gctx, sun_x, sun_y, 210, hex_rgb("#FFE194"), 0.62)

    # Crisp twilight stars + clean crescent moon visible through right arch
    for _ in range(42):
        sx, sy = rng.uniform(470, 1450), rng.uniform(195, 345)
        fade = clamp(1.0 - (sy - 190) / 165.0)
        ctx.set_source_rgba(1.0, 0.98, 0.92, rng.uniform(0.3, 0.85) * fade)
        ctx.arc(sx, sy, rng.uniform(0.8, 1.8), 0, 2 * math.pi)
        ctx.fill()
    draw_clean_crescent_moon(ctx, gctx, 1308.0, 272.0, mr=22.0)

    # Painterly blurred sunset cloud ribbons
    c_surf, cctx = make_surface(W, H)
    for cx, cy, cw, ch, ctop, cbot, crim, a in [
        (640, 315, 340, 38, "#4B305D", "#A74C64", "#FFBF75", 0.72),
        (1010, 285, 390, 42, "#3E2C5A", "#934662", "#FFCA7D", 0.68),
        (1320, 340, 300, 34, "#3B2956", "#8A4460", "#F5A86C", 0.64),
        (820, 405, 420, 32, "#6B385C", "#D66C5A", "#FFE099", 0.78),
        (1180, 418, 340, 28, "#5A3358", "#C45E5E", "#FFD084", 0.72),
    ]:
        draw_painterly_cloud_ribbon(cctx, cx, cy, cw, ch, ctop, cbot, crim, a, rng)

    sky_rgb = surface_to_premul_rgba_f32(surf)[:, :, :3]
    sky_rgb = composite_premul_over(sky_rgb, c_surf, blur_radius=4.5, opacity=0.90)

    # Distant misty cliffs & tiny lighthouse on far right headland
    land_surf, lctx = make_surface(W, H)
    # Left sea headland
    fill_poly(lctx, [
        (430, SEA_HORIZON_Y + 2), (430, 438), (520, 444), (585, 466), (665, 488), (745, SEA_HORIZON_Y + 2)
    ], hex_rgb("#483358"), 0.85)
    # Right craggy rocky promontory + distant lighthouse
    fill_poly(lctx, [
        (1175, SEA_HORIZON_Y + 2), (1238, 478), (1298, 452), (1368, 436), (1475, 428), (1475, SEA_HORIZON_Y + 2)
    ], hex_rgb("#35284B"), 0.90)
    # Distant coastal lighthouse silhouette + sweeping golden searchlight beam!
    lh_x, lh_y = 1326.0, 446.0
    fill_poly(lctx, [(lh_x - 8, lh_y), (lh_x - 5, lh_y - 38), (lh_x + 5, lh_y - 38), (lh_x + 8, lh_y)], hex_rgb("#261F3E"))
    lctx.set_source_rgb(*hex_rgb("#FFF6CE"))
    lctx.arc(lh_x, lh_y - 42, 4.2, 0, 2 * math.pi)
    lctx.fill()
    draw_soft_glow_circle(gctx, lh_x, lh_y - 42, 34.0, hex_rgb("#FFE69A"), 0.85)
    # Sweeping light beam extending left across twilight clouds
    bg = cairo.LinearGradient(lh_x, lh_y - 42, lh_x - 280, lh_y - 98)
    bg.add_color_stop_rgba(0.0, *hex_rgb("#FFF4C2"), 0.55)
    bg.add_color_stop_rgba(1.0, *hex_rgb("#FFE094"), 0.0)
    fill_poly(gctx, [(lh_x, lh_y - 45), (lh_x - 280, lh_y - 118), (lh_x - 275, lh_y - 68), (lh_x, lh_y - 39)], None)
    gctx.set_source(bg)
    gctx.fill()

    sky_land = composite_premul_over(sky_rgb, land_surf, blur_radius=0.8)
    sky_lit = add_bloom(sky_land, glow, layers=((5.0, 0.45), (18.0, 0.36)))

    # Rippled twilight sea below horizon using our official engine!
    vista = synthesize_water_reflection(
        sky_lit, SEA_HORIZON_Y, sun_x=sun_x, t=0.4,
        near_hex="#182246", far_hex="#3A315A", shimmer_hex="#FFDC8F",
    )
    # Soft photographic DOF blur behind interior window panes
    return blur_rgba_f32(vista, radius=2.6)


def draw_observatory_architecture(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    """Exact 1-point perspective vaulted stone-and-timber maritime observatory room."""
    # 1. Vaulted timber ceiling
    ceil_g = cairo.LinearGradient(0, 0, 0, BW_T)
    ceil_g.add_color_stop_rgb(0.0, *hex_rgb("#3C2E2B"))
    ceil_g.add_color_stop_rgb(1.0, *hex_rgb("#654D41"))
    fill_poly(ctx, [(0, 0), (W, 0), (BW_R, BW_T), (BW_L, BW_T)], None)
    ctx.set_source(ceil_g)
    ctx.fill()

    # Perspective ceiling timber rafters
    for bx in (420.0, 720.0, 1200.0, 1500.0):
        p_nl, p_nr = persp_ray(bx - 18, BW_T, 1.58, VP_X, VP_Y), persp_ray(bx + 18, BW_T, 1.58, VP_X, VP_Y)
        fill_poly(ctx, [p_nl, p_nr, (bx + 18, BW_T), (bx - 18, BW_T)], hex_rgb("#4E382C"))
        if bx < VP_X:
            fill_poly(ctx, [p_nr, (p_nr[0], p_nr[1] + 22), (bx + 18, BW_T + 14), (bx + 18, BW_T)], hex_rgb("#36251E"))
        else:
            fill_poly(ctx, [p_nl, (p_nl[0], p_nl[1] + 22), (bx - 18, BW_T + 14), (bx - 18, BW_T)], hex_rgb("#36251E"))

    # 2. Left & right perspective walls (warm sunset-lit limestone plaster + lower mahogany wainscoting!)
    lw_g = cairo.LinearGradient(0, 0, BW_L, 0)
    lw_g.add_color_stop_rgb(0.0, *hex_rgb("#6C5952"))
    lw_g.add_color_stop_rgb(1.0, *hex_rgb("#B29682"))
    fill_poly(ctx, [(0, 0), (BW_L, BW_T), (BW_L, BW_B), (0, H)], None)
    ctx.set_source(lw_g)
    ctx.fill()

    rw_g = cairo.LinearGradient(BW_R, 0, W, 0)
    rw_g.add_color_stop_rgb(0.0, *hex_rgb("#A68C79"))
    rw_g.add_color_stop_rgb(1.0, *hex_rgb("#5D4C48"))
    fill_poly(ctx, [(BW_R, BW_T), (W, 0), (W, H), (BW_R, BW_B)], None)
    ctx.set_source(rw_g)
    ctx.fill()

    # Lower warm mahogany wainscoting on left & right walls
    fill_poly(ctx, [(0, H - 300), (BW_L, BW_B - 185), (BW_L, BW_B), (0, H)], hex_rgb("#5E4132"))
    stroke_poly(ctx, [(0, H - 300), (BW_L, BW_B - 185)], hex_rgb("#9E7758"), lw=4.0)
    fill_poly(ctx, [(BW_R, BW_B - 185), (W, H - 300), (W, H), (BW_R, BW_B)], hex_rgb("#543A2D"))
    stroke_poly(ctx, [(BW_R, BW_B - 185), (W, H - 300)], hex_rgb("#926E52"), lw=4.0)

    # 3. Back focal sandstone wall (warm mid-light parchment-ochre tone for crisp character contrast!)
    bw_g = cairo.LinearGradient(BW_L, BW_T, BW_R, BW_B)
    bw_g.add_color_stop_rgb(0.00, *hex_rgb("#CBB299"))
    bw_g.add_color_stop_rgb(0.50, *hex_rgb("#DEC5A8"))
    bw_g.add_color_stop_rgb(1.00, *hex_rgb("#BA9F86"))
    ctx.rectangle(BW_L, BW_T, BW_R - BW_L, BW_B - BW_T)
    ctx.set_source(bw_g)
    ctx.fill()

    # Subtle sandstone ashlar block masonry lines on upper back wall
    ctx.set_source_rgba(*hex_rgb("#8B705A"), 0.16)
    ctx.set_line_width(1.2)
    for my in range(int(BW_T + 34), int(BW_B - 135), 42):
        ctx.move_to(BW_L, my)
        ctx.line_to(BW_R, my)
        ctx.stroke()

    # Structural timber header beam across back wall top
    fill_poly(ctx, [(BW_L, BW_T - 4), (BW_R, BW_T - 4), (BW_R, BW_T + 15), (BW_L, BW_T + 15)], hex_rgb("#5A3E2F"))
    fill_poly(ctx, [(BW_L, BW_T + 15), (BW_R, BW_T + 15), (BW_R, BW_T + 22), (BW_L, BW_T + 22)], hex_rgb("#2F1E16"), 0.35)

    # Back wall warm oak lower dado paneling (mid-warm oak, well above dark threshold!)
    fill_poly(ctx, [(BW_L, BW_B - 124), (BW_R, BW_B - 124), (BW_R, BW_B), (BW_L, BW_B)], hex_rgb("#9C7654"))
    stroke_poly(ctx, [(BW_L, BW_B - 124), (BW_R, BW_B - 124)], hex_rgb("#E5C093"), lw=3.0)
    # Recessed decorative wood panels beneath windows
    for px in range(int(BW_L + 30), int(BW_R - 140), 156):
        rounded_rect(ctx, px, BW_B - 108, 134, 82, 4)
        ctx.set_source_rgba(*hex_rgb("#735237"), 0.45)
        ctx.set_line_width(2.0)
        ctx.stroke()

    # 4. Warm sunlit oak plank hardwood floor (bright warm honey-oak so black stick legs pop 100%!)
    fl_g = cairo.LinearGradient(0, BW_B, 0, H)
    fl_g.add_color_stop_rgb(0.00, *hex_rgb("#C89B6E"))
    fl_g.add_color_stop_rgb(0.45, *hex_rgb("#B28256"))
    fl_g.add_color_stop_rgb(1.00, *hex_rgb("#885D3B"))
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
    tones = [hex_rgb("#C49668"), hex_rgb("#D2A576"), hex_rgb("#B38357"), hex_rgb("#BC8D60")]
    for i in range(n_planks):
        bx0 = lerp(BW_L - 280, BW_R + 280, i / n_planks)
        bx1 = lerp(BW_L - 280, BW_R + 280, (i + 1) / n_planks)
        p0_f, p1_f = (bx0, BW_B), (bx1, BW_B)
        p0_n, p1_n = persp_ray(bx0, BW_B, 2.50, VP_X, VP_Y), persp_ray(bx1, BW_B, 2.50, VP_X, VP_Y)
        fill_poly(ctx, [p0_f, p1_f, p1_n, p0_n], tones[i % len(tones)], alpha=0.38)
        stroke_poly(ctx, [p0_f, p0_n], hex_rgb("#68452A"), lw=1.35, alpha=0.45)
        for j in range(3):
            u = ((j + 0.30 + (i % 3) * 0.28) % 0.92) + 0.05
            sd = 1.0 + (u ** 1.45) * 1.50
            stroke_poly(ctx, [persp_ray(bx0, BW_B, sd, VP_X, VP_Y), persp_ray(bx1, BW_B, sd, VP_X, VP_Y)], hex_rgb("#68452A"), lw=1.1, alpha=0.32)

    # Woven warm Persian-style study runner rug in center floor (light cream-gold center for ultra-clean character shoes!)
    r_fl, r_fr = persp_ray(485, BW_B, 1.12, VP_X, VP_Y), persp_ray(1435, BW_B, 1.12, VP_X, VP_Y)
    r_nr, r_nl = persp_ray(1435, BW_B, 1.98, VP_X, VP_Y), persp_ray(485, BW_B, 1.98, VP_X, VP_Y)
    fill_poly(ctx, [r_fl, r_fr, r_nr, r_nl], hex_rgb("#E3D2B6"), alpha=0.92)
    for sc_in, col_h, lw in [(0.045, "#9C463B", 5.0), (0.085, "#2F545A", 2.6)]:
        q_fl = persp_ray(lerp(485, 1435, sc_in), BW_B, lerp(1.12, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_fr = persp_ray(lerp(1435, 485, sc_in), BW_B, lerp(1.12, 1.98, sc_in * 0.9), VP_X, VP_Y)
        q_nr = persp_ray(lerp(1435, 485, sc_in), BW_B, lerp(1.98, 1.12, sc_in * 0.9), VP_X, VP_Y)
        q_nl = persp_ray(lerp(485, 1435, sc_in), BW_B, lerp(1.98, 1.12, sc_in * 0.9), VP_X, VP_Y)
        stroke_poly(ctx, [q_fl, q_fr, q_nr, q_nl], hex_rgb(col_h), lw=lw, alpha=0.78, closed=True)
    ctx.restore()

    # 5. Cut out the 3 Grand Vaulted Arched Sea Windows + crisp dark bronze tracery mullions!
    for wx, wy, ww, wh in ARCH_WINDOWS:
        # Outer warm sandstone arch surround
        ctx.save()
        trace_arched_window(ctx, wx - 11, wy - 11, ww + 22, wh + 18)
        ctx.set_source_rgb(*hex_rgb("#8C694D"))
        ctx.fill()
        ctx.restore()

        # Clear window opening so blurred sunset ocean shines through!
        ctx.save()
        trace_arched_window(ctx, wx, wy, ww, wh)
        ctx.set_operator(cairo.OPERATOR_CLEAR)
        ctx.fill()
        ctx.restore()

        # Crisp bronze gothic-nautical mullions & arch rosette ribs
        ctx.save()
        trace_arched_window(ctx, wx, wy, ww, wh)
        ctx.clip()
        m_col = hex_rgb("#4B372B")
        ctx.set_source_rgb(*m_col)
        ctx.set_line_width(5.5)
        # Vertical center & side muntins
        for frac in (0.33, 0.67):
            ctx.move_to(wx + ww * frac, wy)
            ctx.line_to(wx + ww * frac, wy + wh)
        # Horizontal transoms
        for fy in (0.34, 0.66):
            ctx.move_to(wx, wy + wh * fy)
            ctx.line_to(wx + ww, wy + wh * fy)
        ctx.stroke()
        # Graceful decorative arch circle near apex
        ctx.set_line_width(4.0)
        ctx.arc(wx + ww * 0.5, wy + ww * 0.28, ww * 0.16, 0, 2 * math.pi)
        ctx.stroke()
        ctx.restore()

        # Crisp arch outline + sunlit stone sill
        trace_arched_window(ctx, wx, wy, ww, wh)
        ctx.set_source_rgb(*hex_rgb("#4A3427"))
        ctx.set_line_width(7.0)
        ctx.stroke()
        fill_poly(ctx, [(wx - 16, wy + wh), (wx + ww + 16, wy + wh), (wx + ww + 20, wy + wh + 16), (wx - 20, wy + wh + 16)], hex_rgb("#B5895D"))
        stroke_poly(ctx, [(wx - 16, wy + wh), (wx + ww + 16, wy + wh)], hex_rgb("#FFE6AE"), lw=2.2, alpha=0.8)

        # Window horizon bloom onto glow layer
        gctx.save()
        trace_arched_window(gctx, wx, wy, ww, wh)
        gctx.set_source_rgba(*hex_rgb("#FFD482"), 0.28)
        gctx.fill()
        gctx.restore()


def draw_observatory_props(ctx: cairo.Context, gctx: cairo.Context, rng: random.Random):
    """Brass telescope, archive specimen shelf with glowing jars, wall star-chart, chandelier & central nautical chart table."""
    # 1. Left back-wall antique celestial star-chart + brass wall barometer (x=275..432)
    fx, fy, fw, fh = 278.0, 232.0, 152.0, 212.0
    fill_poly(ctx, [(fx + 6, fy + 8), (fx + fw + 6, fy + 8), (fx + fw + 6, fy + fh + 8), (fx + 6, fy + fh + 8)], hex_rgb("#4B3322"), 0.25)
    fill_poly(ctx, [(fx, fy), (fx + fw, fy), (fx + fw, fy + fh), (fx, fy + fh)], hex_rgb("#68472F"))
    fill_poly(ctx, [(fx + 10, fy + 10), (fx + fw - 10, fy + 10), (fx + fw - 10, fy + fh - 10), (fx + 10, fy + fh - 10)], hex_rgb("#192B45"))
    # Celestial star hemisphere rings in gold ink
    scx, scy = fx + fw * 0.5, fy + fh * 0.48
    ctx.set_source_rgba(*hex_rgb("#EBC674"), 0.72)
    ctx.set_line_width(1.4)
    for rr in (22, 42, 54):
        ctx.arc(scx, scy, rr, 0, 2 * math.pi)
        ctx.stroke()
    ctx.move_to(scx - 56, scy)
    ctx.line_to(scx + 56, scy)
    ctx.move_to(scx, scy - 56)
    ctx.line_to(scx, scy + 56)
    ctx.stroke()
    for _ in range(18):
        ctx.set_source_rgba(*hex_rgb("#FFF0B8"), 0.85)
        ctx.arc(scx + rng.uniform(-44, 44), scy + rng.uniform(-44, 44), rng.uniform(1.0, 2.2), 0, 2 * math.pi)
        ctx.fill()

    # 2. Classic Brass Refractor Telescope on Mahogany Tripod (left foreground-midground, grounded with shadows)
    tx, ty = 282.0, 648.0
    tripod_feet = [(178, 886), (294, 910), (388, 862)]
    for lx, ly in tripod_feet:
        ctx.save()
        ctx.translate(lx + 4, ly + 3)
        ctx.scale(18, 6)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.20, 0.12, 0.06, 0.34)
        ctx.fill()
    for lx, ly in tripod_feet:
        ctx.set_source_rgb(*hex_rgb("#5A3924"))
        ctx.set_line_width(9.5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(tx, ty + 18)
        ctx.line_to(lx, ly)
        ctx.stroke()
        stroke_poly(ctx, [(tx, ty + 18), (lx, ly)], hex_rgb("#966844"), lw=2.2, alpha=0.5)
        # Brass foot ferrule
        ctx.set_source_rgb(*hex_rgb("#C99E4E"))
        ctx.arc(lx, ly, 4.5, 0, 2 * math.pi)
        ctx.fill()
    # Brass mount hub
    ctx.set_source_rgb(*hex_rgb("#C99E4E"))
    ctx.arc(tx, ty + 14, 15, 0, 2 * math.pi)
    ctx.fill()
    # Angled tapered brass optical tube pointing toward sunset ocean!
    ctx.save()
    ctx.translate(tx, ty + 8)
    ctx.rotate(math.radians(-26))
    # Main optical barrel
    bg = cairo.LinearGradient(0, -18, 0, 18)
    bg.add_color_stop_rgb(0.0, *hex_rgb("#F7DC94"))
    bg.add_color_stop_rgb(0.45, *hex_rgb("#C99844"))
    bg.add_color_stop_rgb(1.0, *hex_rgb("#785522"))
    fill_poly(ctx, [(-115, -10), (145, -22), (145, 22), (-115, 10)], None)
    ctx.set_source(bg)
    ctx.fill()
    # Brass lens hood & eyepiece
    fill_poly(ctx, [(142, -25), (176, -26), (176, 26), (142, 25)], hex_rgb("#B88738"))
    fill_poly(ctx, [(-148, -6), (-114, -7), (-114, 7), (-148, 6)], hex_rgb("#68481D"))
    # Objective lens cyan-gold glint
    ctx.set_source_rgba(*hex_rgb("#FFF6D4"), 0.85)
    ctx.set_line_width(2.5)
    ctx.move_to(-100, -9)
    ctx.line_to(140, -19)
    ctx.stroke()
    ctx.restore()

    # 3. Right Archival Oak Bookcase & Glowing Specimen Jars (x=1488..1658, y=200..742)
    bx, by, bw, bh = 1488.0, 200.0, 170.0, 542.0
    fill_poly(ctx, [(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], hex_rgb("#5D3F2A"))
    fill_poly(ctx, [(bx + 10, by + 10), (bx + bw - 10, by + 10), (bx + bw - 10, by + bh - 10), (bx + 10, by + bh - 10)], hex_rgb("#422C1D"))
    book_cols = ["#9C3E35", "#2F5E5B", "#C9923E", "#384E73", "#784C35", "#D8C29C", "#546E4E"]
    for si, sy in enumerate([by + 108, by + 216, by + 324, by + 432]):
        ctx.set_source_rgb(*hex_rgb("#8C623F"))
        ctx.rectangle(bx + 8, sy, bw - 16, 10)
        ctx.fill()
        if si == 1:
            # 2 glowing bioluminescent marine specimen jars!
            for jx, jcol in [(bx + 46, "#5CE4FF"), (bx + 114, "#FFD26E")]:
                jc = hex_rgb(jcol)
                rounded_rect(ctx, jx - 16, sy - 58, 32, 56, 8)
                ctx.set_source_rgba(jc[0], jc[1], jc[2], 0.42)
                ctx.fill()
                rounded_rect(ctx, jx - 16, sy - 58, 32, 56, 8)
                ctx.set_source_rgba(0.95, 0.98, 1.0, 0.55)
                ctx.set_line_width(1.6)
                ctx.stroke()
                fill_poly(ctx, [(jx - 13, sy - 66), (jx + 13, sy - 66), (jx + 14, sy - 56), (jx - 14, sy - 56)], hex_rgb("#7A5233"))
                draw_soft_glow_circle(gctx, jx, sy - 30, 52.0, jc, 0.52)
        elif si == 2:
            # Antique brass terrestrial globe + rolled parchment charts
            gx, gy = bx + 54, sy - 38
            ctx.set_source_rgb(*hex_rgb("#C99E4E"))
            ctx.set_line_width(3.0)
            ctx.arc(gx, gy, 28, -math.pi * 0.45, math.pi * 0.65)
            ctx.stroke()
            ctx.set_source_rgb(*hex_rgb("#48737A"))
            ctx.arc(gx, gy, 24, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(*hex_rgb("#9EAB6B"))
            ctx.arc(gx - 6, gy - 4, 10, 0, 2 * math.pi)
            ctx.fill()
            ctx.arc(gx + 10, gy + 8, 7, 0, 2 * math.pi)
            ctx.fill()
            fill_poly(ctx, [(gx - 14, sy), (gx + 14, sy), (gx + 6, sy - 10), (gx - 6, sy - 10)], hex_rgb("#9B7238"))
            # Books next to globe
            cx_b = bx + 98
            for _ in range(4):
                w_b = rng.uniform(11, 15)
                h_b = rng.uniform(56, 80)
                ctx.set_source_rgb(*hex_rgb(rng.choice(book_cols)))
                ctx.rectangle(cx_b, sy - h_b, w_b, h_b)
                ctx.fill()
                cx_b += w_b + 1.5
        else:
            cx_b = bx + 16
            while cx_b < bx + bw - 26:
                w_b = rng.uniform(10, 17)
                h_b = rng.uniform(58, 86)
                ctx.set_source_rgb(*hex_rgb(rng.choice(book_cols)))
                ctx.rectangle(cx_b, sy - h_b, w_b, h_b)
                ctx.fill()
                cx_b += w_b + 1.5

    # 4. Warm Brass Wall Sconce on Right Perspective Wall (with connected curved brass arm!)
    sx_w, sy_w = 1776.0, 388.0
    fill_poly(ctx, [(sx_w - 6, sy_w - 22), (sx_w + 10, sy_w - 18), (sx_w + 10, sy_w + 26), (sx_w - 6, sy_w + 22)], hex_rgb("#9E7436"))
    ctx.set_source_rgb(*hex_rgb("#C99E4E"))
    ctx.set_line_width(4.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(sx_w, sy_w + 6)
    ctx.curve_to(sx_w - 20, sy_w + 10, sx_w - 32, sy_w + 2, sx_w - 32, sy_w - 10)
    ctx.stroke()
    # Brass cup & glowing frosted globe
    fill_poly(ctx, [(sx_w - 42, sy_w - 10), (sx_w - 22, sy_w - 10), (sx_w - 26, sy_w - 2), (sx_w - 38, sy_w - 2)], hex_rgb("#8B642C"))
    ctx.set_source_rgb(*hex_rgb("#FFF6D2"))
    ctx.arc(sx_w - 32, sy_w - 22, 15, 0, 2 * math.pi)
    ctx.fill()
    draw_soft_glow_circle(gctx, sx_w - 32, sy_w - 22, 145.0, hex_rgb("#FFBE5C"), 0.45)
    draw_soft_glow_circle(gctx, sx_w - 32, sy_w - 22, 42.0, hex_rgb("#FFF4CC"), 0.85)

    # 5. Overhead Antique Bronze 3-Globe Observatory Chandelier
    ch_x, ch_y = 960.0, 152.0
    ctx.set_source_rgb(*hex_rgb("#3C2B20"))
    ctx.set_line_width(4.5)
    ctx.move_to(ch_x, 0)
    ctx.line_to(ch_x, ch_y)
    ctx.stroke()
    # Curved chandelier arms
    for dx in (-112, 0, 112):
        gx, gy = ch_x + dx, ch_y + (24 if dx == 0 else 10)
        if dx != 0:
            ctx.set_source_rgb(*hex_rgb("#5A412C"))
            ctx.set_line_width(3.8)
            ctx.move_to(ch_x, ch_y - 12)
            ctx.curve_to(ch_x + dx * 0.45, ch_y + 18, ch_x + dx * 0.85, gy + 16, gx, gy + 8)
            ctx.stroke()
        ctx.set_source_rgb(*hex_rgb("#FFF6D4"))
        ctx.arc(gx, gy, 15.0 if dx == 0 else 12.5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(*hex_rgb("#4B3424"))
        ctx.arc(gx, gy - 8, 13.0 if dx == 0 else 10.5, math.pi, 2 * math.pi)
        ctx.fill()
        draw_soft_glow_circle(gctx, gx, gy, 118.0, hex_rgb("#FFC462"), 0.36)
        draw_soft_glow_circle(gctx, gx, gy, 36.0, hex_rgb("#FFF4CC"), 0.78)

    # 6. Central Oak Nautical Chart Table sitting cleanly BETWEEN the two investigators (x=760..1160)
    tx, ty, tw = 768.0, 774.0, 384.0
    # Ground shadow under table
    ctx.save()
    ctx.translate(tx + tw * 0.5, ty + 148)
    ctx.scale(tw * 0.56, 28)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.22, 0.13, 0.06, 0.34)
    ctx.fill()

    # Turned oak legs
    for lx, ly_b in [(tx + 36, ty + 150), (tx + tw - 36, ty + 150), (tx + 78, ty + 118), (tx + tw - 78, ty + 118)]:
        ctx.set_source_rgb(*hex_rgb("#5B3A23"))
        ctx.set_line_width(12.0)
        ctx.move_to(lx, ty + 28)
        ctx.line_to(lx, ly_b)
        ctx.stroke()
    # Apron & desktop
    fill_poly(ctx, [(tx - 16, ty + 32), (tx + tw + 16, ty + 32), (tx + tw + 12, ty + 52), (tx - 12, ty + 52)], hex_rgb("#644026"))
    tg = cairo.LinearGradient(tx, ty - 18, tx + tw, ty + 32)
    tg.add_color_stop_rgb(0.0, *hex_rgb("#B88454"))
    tg.add_color_stop_rgb(0.5, *hex_rgb("#9B6A40"))
    tg.add_color_stop_rgb(1.0, *hex_rgb("#7B5230"))
    fill_poly(ctx, [(tx + 32, ty - 18), (tx + tw - 32, ty - 18), (tx + tw + 16, ty + 32), (tx - 16, ty + 32)], None)
    ctx.set_source(tg)
    ctx.fill()
    stroke_poly(ctx, [(tx - 16, ty + 32), (tx + tw + 16, ty + 32)], hex_rgb("#DFB07D"), lw=2.0, alpha=0.65)

    # Unrolled vintage parchment maritime map spread across tabletop!
    fill_poly(ctx, [(tx + 54, ty - 10), (tx + tw - 76, ty - 10), (tx + tw - 54, ty + 24), (tx + 34, ty + 24)], hex_rgb("#F4E5C4"))
    # Map sea-grid & crimson mystery coordinate X + glowing target ring!
    stroke_poly(ctx, [(tx + 82, ty + 6), (tx + tw - 95, ty + 6)], hex_rgb("#8C7A5B"), lw=1.2, alpha=0.55)
    stroke_poly(ctx, [(tx + 178, ty - 8), (tx + 172, ty + 22)], hex_rgb("#8C7A5B"), lw=1.2, alpha=0.55)
    # Dashed mysterious voyage path + crimson target marker
    ctx.set_source_rgb(*hex_rgb("#C93B2B"))
    ctx.set_line_width(2.2)
    ctx.set_dash([5, 4])
    ctx.move_to(tx + 72, ty + 16)
    ctx.curve_to(tx + 125, ty + 2, tx + 165, ty + 14, tx + 215, ty + 4)
    ctx.stroke()
    ctx.set_dash([])
    ctx.arc(tx + 218, ty + 4, 6.5, 0, 2 * math.pi)
    ctx.stroke()
    draw_soft_glow_circle(gctx, tx + 218, ty + 4, 34.0, hex_rgb("#FF664B"), 0.50)

    # Warm glowing brass oil lantern on right edge of chart table!
    lx, ly = tx + tw - 48, ty + 8
    fill_poly(ctx, [(lx - 18, ly + 4), (lx + 18, ly + 4), (lx + 12, ly - 10), (lx - 12, ly - 10)], hex_rgb("#B58438"))
    # Glass chimney & bright flame
    rounded_rect(ctx, lx - 11, ly - 48, 22, 38, 8)
    ctx.set_source_rgba(*hex_rgb("#FFF5C8"), 0.85)
    ctx.fill()
    ctx.set_source_rgb(*hex_rgb("#FFFFFF"))
    ctx.arc(lx, ly - 28, 6.0, 0, 2 * math.pi)
    ctx.fill()
    fill_poly(ctx, [(lx - 14, ly - 48), (lx + 14, ly - 48), (lx + 9, ly - 58), (lx - 9, ly - 58)], hex_rgb("#7A5226"))
    draw_soft_glow_circle(gctx, lx, ly - 28, 165.0, hex_rgb("#FFB854"), 0.56)
    draw_soft_glow_circle(gctx, lx, ly - 28, 52.0, hex_rgb("#FFF4C8"), 0.90)


def draw_kinetic_documentary_caption(ctx: cairo.Context):
    """Official soft rounded Nunito floating kinetic caption via typography_engine (ZERO rigid Segoe UI!)."""
    from typography_engine import draw_kinetic_caption
    draw_kinetic_caption(
        ctx,
        tokens=[
            ("Tọa độ biến mất lúc", False, "#F4F7FA"),
            ("18:42", True, "#F5B841"),
            ("— giữa vùng biển", False, "#F4F7FA"),
            ("KHÔNG DẤU VẾT.", True, "#F5B841"),
        ],
        grad_rgb=(0.05, 0.03, 0.02),
        grad_alpha=0.44,
    )


def draw_kila_watermark(ctx: cairo.Context):
    """Official subtle top-right KÌ LẠ lockup watermark (target_h=46, alpha=0.24)."""
    wm_path = os.path.join(_BRAND_DIR, "watermark_kila_lockup.png")
    if not os.path.exists(wm_path):
        return
    img = Image.open(wm_path).convert("RGBA")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    surf, _buf = rgba_f32_to_cairo_surface(arr, cache_key="wm_kila", is_premultiplied=False)
    sw, sh = img.size
    s = 46.0 / max(1.0, float(sh))
    dw = sw * s
    ctx.save()
    ctx.translate(W - dw - 38.0, 30.0)
    ctx.scale(s, s)
    ctx.set_source_surface(surf, 0, 0)
    ctx.paint_with_alpha(0.24)
    ctx.restore()


def render_random_video_frame(out_path: str):
    rng = random.Random(20261126)

    # Pass 1: Softly DOF-blurred twilight sunset sea & lighthouse vista behind arched windows
    vista_rgb = build_outdoor_twilight_sea_vista(rng)

    # Pass 2: Vaulted observatory architecture, oak floorboards, runner rug, telescope, specimen shelf & chart table
    room_surf, rctx = make_surface(W, H)
    glow_surf, gctx = make_surface(W, H)
    draw_observatory_architecture(rctx, gctx, rng)
    draw_observatory_props(rctx, gctx, rng)

    # Composite room architecture over sunset ocean vista
    env_rgb = composite_premul_over(vista_rgb, room_surf, blur_radius=0.0)

    # Pass 3: Softly feathered sunset sunbeams streaming diagonally from the 3 arched windows!
    beam_surf, bctx = make_surface(W, H)
    beams = [
        (580, 220, 210, 340, 0.14),
        (955, 200, 250, 390, 0.18),
        (1290, 220, 195, 310, 0.12),
    ]
    draw_animated_god_rays(bctx, t=1.2, rays=beams, slope=195.0, col_top="#FFEFA8", col_mid="#FFC870")
    beam_blur = blur_rgba_f32(surface_to_premul_rgba_f32(beam_surf)[:, :, :3], radius=12.0)
    env_rgb = 1.0 - (1.0 - env_rgb) * (1.0 - np.clip(beam_blur, 0.0, 1.0))

    # Multi-radius screen bloom on sunset arches, lamp, specimen jars & chandelier
    env_lit = add_bloom(env_rgb, glow_surf, layers=((6.0, 0.44), (22.0, 0.36), (56.0, 0.26)))

    # Film grading & organic micro-grain on the environment plate
    env_graded = apply_film_grade(
        env_lit,
        vignette_strength=0.22,
        grain_sigma=0.0065,
        contrast=1.04,
        saturation=1.07,
        warm_highlights=(1.03, 1.00, 0.95),
        cool_shadows=(0.96, 0.98, 1.03),
        seed=888,
    )

    # Pass 4: Convert cached graded environment plate to Cairo surface & render 30fps living elements on top!
    env_surf, _ebuf = rgba_f32_to_cairo_surface(env_graded, cache_key="obs_plate")
    final_surf, fctx = make_surface(W, H)
    fctx.set_source_surface(env_surf, 0, 0)
    fctx.paint()

    # Subtle golden contrast glow behind both canonical characters so black limbs stay razor-sharp!
    draw_character_contrast_pool(fctx, cx=625, foot_y=934, radius_x=210, radius_y=260, col_hex="#FFE2A4", alpha=0.26)
    draw_character_contrast_pool(fctx, cx=1300, foot_y=934, radius_x=210, radius_y=260, col_hex="#FFE2A4", alpha=0.24)

    # Canonical Male Historian/Investigator (left of central map table, gesturing excitedly!)
    draw_canonical_character(
        fctx, cx=625, foot_y=934, gender="male", yaw_deg=36, scale=1.24,
        outfit="shirt",
        outfit_colors={"base": "#E8DFC8", "shadow": "#C7BA9C", "accent": "#9E3B33"},
        tie=True, glasses="round",
        expr="talking", anim="present", t=2.1, talk=0.72, lean=3.5,
        shadow=True, shadow_col="#543822", shadow_alpha=0.34,
    )

    # Canonical Female Scientist/Investigator (right of central map table, analyzing evidence intently!)
    draw_canonical_character(
        fctx, cx=1300, foot_y=934, gender="female", yaw_deg=324, scale=1.24,
        outfit="labcoat",
        outfit_colors={"base": "#F2F5F8", "shadow": "#D0DAE3", "accent": "#2E6F78"},
        skirt=True, hair_clip=True,
        expr="thinking", anim="thinking", t=2.1, head_tilt=-3.5, blink_phase=1.4,
        shadow=True, shadow_col="#543822", shadow_alpha=0.34,
    )

    # Live drifting golden dust motes dancing gently in front of the characters & sunbeams
    draw_animated_dust_motes(fctx, t=2.1, count=52, x_range=(360, 1560), y_range=(180, 920), col_hex="#FFF4C2", seed=512)

    # Clean floating documentary kinetic subtitle & official subtle top-right KÌ LẠ watermark
    draw_kinetic_documentary_caption(fctx)
    draw_kila_watermark(fctx)

    out_rgb = surface_to_premul_rgba_f32(final_surf)[:, :, :3]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    save_rgb_png(out_rgb, out_path)
    print(f"Saved random video frame -> {out_path}")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "random_video_frame.png")
    render_random_video_frame(out)
