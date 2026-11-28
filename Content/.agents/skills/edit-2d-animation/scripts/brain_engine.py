"""
Canonical 2D Multi-Angle Human Brain Engine for `Edit-2d-animation` (PyCairo).

Official Reference Plate:
  - references/anatomy/brain_all_angles.png

Provides museum-grade, anatomically faithful, 3D-shaded 2D human brain rendering
across ALL 6 canonical camera angles so neuroscience, psychology, perception, and
medical documentary scenes NEVER fall back to crude bean/potato shapes:
  - "lateral"       : Side view (Frontal, Parietal, Occipital, Temporal, Sylvian fissure,
                      striated Cerebellum folia, Pons + Medulla Brainstem, 3D-sculpted gyri)
  - "medial"        : Sagittal cross-section (Corpus Callosum, Fornix, Thalamus, Hypothalamus,
                      Hippocampus, Amygdala, Midbrain/Pons/Medulla, Cerebellar Arbor Vitae)
  - "top"           : Superior / Dorsal view (Twin hemispheres + Longitudinal fissure)
  - "front"         : Anterior / Frontal view (Frontal poles, Temporal flares, Brainstem)
  - "back"          : Posterior / Occipital view (Occipital poles, bi-lobed Cerebellum + Vermis)
  - "three_quarter" : Dramatic 3/4 oblique hero view (Foreground hemisphere + peeking far lobe)

Supports 3 documentary styles (`"anatomical"`, `"blueprint"`, `"lobe_map"`), left/right flip
(`flip_x=True`), named brain region highlighting (`highlight_regions`), animated 30fps
neural pathway pulses (`neural_paths`, `t`), and exact anchor lookup (`get_brain_region_anchor`)
for callout arrows and HUD reticles.
"""

import math
import os
import sys
import cairo

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from environment_engine import hex_rgb, lerp, clamp


# ------------------------------------------------------------------------------
# Palettes (Anatomical Coral-Rose, Dark-Science Blueprint, Educational Lobe Map)
# ------------------------------------------------------------------------------

STYLE_PALETTES = {
    "anatomical": {
        "ink": "#29181D",
        "crease": "#5E2B32",
        "crease_soft": "#8B4249",
        "cortex_hi": "#FFD7CD",
        "cortex_base": "#F0A79A",
        "cortex_mid": "#DF877B",
        "cortex_shadow": "#A94F4E",
        "ridge_hi": "#FFE7DF",
        "cerebellum_base": "#D77B72",
        "cerebellum_hi": "#ECA299",
        "cerebellum_dark": "#8F3D3D",
        "stem_hi": "#F6DFD2",
        "stem_base": "#E3BEAC",
        "stem_shadow": "#B28373",
        "inner_wall": "#D4847B",
        "callosum_hi": "#FFF6EE",
        "callosum_base": "#F3DEC9",
        "callosum_shadow": "#C9A58F",
        "thalamus": "#E0978B",
        "hippocampus": "#D88276",
        "amygdala": "#C96A63",
        "arbor_white": "#FBEFE3",
        "glow_default": "#F5B841",
        "path_default": "#FFD166",
    },
    "blueprint": {
        "ink": "#4BE3FF",
        "crease": "#36C5F0",
        "crease_soft": "#1F8EC2",
        "cortex_hi": "#297CA8",
        "cortex_base": "#174B70",
        "cortex_mid": "#113A59",
        "cortex_shadow": "#092136",
        "ridge_hi": "#78EBFF",
        "cerebellum_base": "#134062",
        "cerebellum_hi": "#236894",
        "cerebellum_dark": "#081C2E",
        "stem_hi": "#2A7AA6",
        "stem_base": "#16486B",
        "stem_shadow": "#0A253B",
        "inner_wall": "#10334F",
        "callosum_hi": "#8EF0FF",
        "callosum_base": "#2A84B5",
        "callosum_shadow": "#124263",
        "thalamus": "#2476A3",
        "hippocampus": "#32A0CC",
        "amygdala": "#3BC4ED",
        "arbor_white": "#7CEBFF",
        "glow_default": "#38D9FF",
        "path_default": "#F5C242",
    },
    "lobe_map": {
        "ink": "#251A24",
        "crease": "#4A313D",
        "crease_soft": "#704B5A",
        "cortex_hi": "#FFE1D6",
        "cortex_base": "#EBB09E",
        "cortex_mid": "#D68E7E",
        "cortex_shadow": "#9C5752",
        "ridge_hi": "#FFF0EA",
        "cerebellum_base": "#C67D84",
        "cerebellum_hi": "#DF9BA1",
        "cerebellum_dark": "#81434B",
        "stem_hi": "#EFE1D6",
        "stem_base": "#D9C2B3",
        "stem_shadow": "#A58A7B",
        "inner_wall": "#CA8B83",
        "callosum_hi": "#FFF7F0",
        "callosum_base": "#F0DEC9",
        "callosum_shadow": "#C3A38E",
        "thalamus": "#E6A96E",
        "hippocampus": "#6EC4B8",
        "amygdala": "#E66D6D",
        "arbor_white": "#FFF3E8",
        "glow_default": "#F5B841",
        "path_default": "#38D9FF",
        "lobes": {
            "frontal": ("#F5BE6B", "#D8943A"),
            "parietal": ("#6DC6C9", "#3B8F96"),
            "temporal": ("#EB8B7B", "#BA564A"),
            "occipital": ("#A58EE0", "#6E57AE"),
        },
    },
}

VALID_VIEWS = ("lateral", "medial", "top", "front", "back", "three_quarter")
VALID_STYLES = ("anatomical", "blueprint", "lobe_map")


# ------------------------------------------------------------------------------
# Named Region Anchor Coordinates in Local Brain Space (canonical unit radius ~200px)
# ------------------------------------------------------------------------------

_REGION_ANCHORS = {
    "lateral": {
        "frontal": (-108, -42),
        "prefrontal": (-155, -8),
        "broca": (-96, 12),
        "motor": (-28, -96),
        "parietal": (38, -92),
        "tpj": (72, -10),
        "wernicke": (72, -4),
        "temporal": (-8, 34),
        "occipital": (146, -12),
        "visual": (162, 2),
        "cerebellum": (98, 86),
        "brainstem": (24, 128),
        "amygdala": (-42, 34),
        "hippocampus": (8, 36),
        "thalamus": (10, -10),
        "corpus_callosum": (0, -34),
    },
    "medial": {
        "frontal": (-105, -52),
        "prefrontal": (-154, -12),
        "motor": (-22, -105),
        "parietal": (52, -92),
        "occipital": (145, -24),
        "visual": (158, -10),
        "temporal": (-30, 52),
        "tpj": (62, -16),
        "corpus_callosum": (-2, -26),
        "thalamus": (14, 14),
        "hippocampus": (8, 44),
        "amygdala": (-34, 46),
        "cerebellum": (92, 76),
        "brainstem": (18, 118),
        "broca": (-98, 12),
        "wernicke": (66, -12),
    },
    "top": {
        "frontal": (-48, -110),
        "prefrontal": (-38, -155),
        "motor": (-56, -24),
        "parietal": (56, 46),
        "occipital": (44, 140),
        "visual": (34, 158),
        "temporal": (-110, 12),
        "tpj": (100, 48),
        "cerebellum": (0, 126),
        "brainstem": (0, 108),
        "corpus_callosum": (0, -10),
        "thalamus": (0, 10),
        "amygdala": (-58, -28),
        "hippocampus": (-54, 16),
        "broca": (-98, -48),
        "wernicke": (98, 40),
    },
    "front": {
        "frontal": (-56, -42),
        "prefrontal": (-42, -18),
        "motor": (-54, -104),
        "parietal": (62, -96),
        "temporal": (-120, 26),
        "tpj": (122, 18),
        "occipital": (48, -82),
        "visual": (48, -72),
        "cerebellum": (-68, 86),
        "brainstem": (0, 124),
        "amygdala": (-52, 24),
        "hippocampus": (56, 30),
        "thalamus": (0, 4),
        "corpus_callosum": (0, -34),
        "broca": (-108, 4),
        "wernicke": (114, 18),
    },
    "back": {
        "occipital": (-52, -46),
        "visual": (48, -32),
        "parietal": (56, -104),
        "frontal": (-54, -108),
        "prefrontal": (-44, -112),
        "motor": (50, -112),
        "temporal": (-118, -12),
        "tpj": (110, -24),
        "cerebellum": (58, 72),
        "brainstem": (0, 134),
        "amygdala": (-68, 22),
        "hippocampus": (64, 24),
        "thalamus": (0, -12),
        "corpus_callosum": (0, -56),
        "broca": (-112, -18),
        "wernicke": (106, -24),
    },
    "three_quarter": {
        "frontal": (-96, -42),
        "prefrontal": (-140, -6),
        "broca": (-84, 16),
        "motor": (-24, -96),
        "parietal": (44, -88),
        "tpj": (74, -6),
        "wernicke": (74, 2),
        "temporal": (-4, 34),
        "occipital": (138, -10),
        "visual": (152, 4),
        "cerebellum": (88, 82),
        "brainstem": (18, 128),
        "amygdala": (-36, 34),
        "hippocampus": (12, 38),
        "thalamus": (14, -6),
        "corpus_callosum": (-6, -46),
    },
}


def get_brain_region_anchor(
    view: str,
    region: str,
    cx: float,
    cy: float,
    scale: float = 1.0,
    flip_x: bool = False,
):
    """Return exact `(x, y)` screen-space coordinates for a named brain region."""
    v = view if view in _REGION_ANCHORS else "lateral"
    r_key = (region or "frontal").strip().lower()
    table = _REGION_ANCHORS[v]
    lx, ly = table.get(r_key, table.get("frontal", (0.0, 0.0)))
    if flip_x:
        lx = -lx
    return (cx + lx * scale, cy + ly * scale)


# ------------------------------------------------------------------------------
# Geometry & 3D Fold Primitives
# ------------------------------------------------------------------------------

def _trace_poly_bezier(ctx: cairo.Context, segments, start_pt=None, close: bool = False):
    """Trace a sequence of cubic Bezier tuples `(c1x, c1y, c2x, c2y, ex, ey)`."""
    if start_pt is not None:
        ctx.move_to(start_pt[0], start_pt[1])
    for seg in segments:
        ctx.curve_to(seg[0], seg[1], seg[2], seg[3], seg[4], seg[5])
    if close:
        ctx.close_path()


def _draw_sulci_3d(
    ctx: cairo.Context,
    paths,
    pal: dict,
    is_blueprint: bool = False,
    base_lw: float = 2.6,
    highlight_offset=(-1.5, -1.7),
    alpha: float = 1.0,
):
    """
    Render 3-pass 3D-sculpted gyri & sulci folds:
      Pass 1: Wide soft valley ambient occlusion shadow
      Pass 2: Offset warm specular ridge highlight along upper-left light-facing bank
      Pass 3: Crisp tapered sulcus crease stroke
    """
    crease_rgb = hex_rgb(pal["crease"])
    shadow_rgb = hex_rgb(pal["cortex_shadow"])
    hi_rgb = hex_rgb(pal["ridge_hi"])
    ox, oy = highlight_offset

    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Pass 1: Deep sulcus valley shadow
    for pts, lw_mul in paths:
        _trace_poly_bezier(ctx, pts[1:], start_pt=pts[0])
        ctx.set_source_rgba(shadow_rgb[0], shadow_rgb[1], shadow_rgb[2], (0.42 if is_blueprint else 0.34) * alpha)
        ctx.set_line_width(base_lw * lw_mul * 2.55)
        ctx.stroke()

    # Pass 2: Adjacent gyrus ridge highlight (gives unmistakable 3D volume)
    for pts, lw_mul in paths:
        ctx.save()
        ctx.translate(ox, oy)
        _trace_poly_bezier(ctx, pts[1:], start_pt=pts[0])
        ctx.set_source_rgba(hi_rgb[0], hi_rgb[1], hi_rgb[2], (0.34 if is_blueprint else 0.56) * alpha)
        ctx.set_line_width(base_lw * lw_mul * 1.15)
        ctx.stroke()
        ctx.restore()

    # Pass 3: Crisp sulcus crease
    for pts, lw_mul in paths:
        _trace_poly_bezier(ctx, pts[1:], start_pt=pts[0])
        ctx.set_source_rgba(crease_rgb[0], crease_rgb[1], crease_rgb[2], (0.92 if is_blueprint else 0.88) * alpha)
        ctx.set_line_width(base_lw * lw_mul)
        ctx.stroke()

    ctx.restore()


def _fill_and_outline_cortex(
    ctx: cairo.Context,
    trace_fn,
    pal: dict,
    is_blueprint: bool = False,
    grad_center=(-45.0, -55.0),
    grad_radius: float = 210.0,
    lw: float = 3.2,
    lobe_overlays=None,
):
    """Fill cortical silhouette with 3D dome radial gradient, optional lobe map tints, rim & ink."""
    ctx.save()
    trace_fn(ctx)
    rg = cairo.RadialGradient(
        grad_center[0], grad_center[1], 14.0,
        grad_center[0] + 28.0, grad_center[1] + 45.0, grad_radius,
    )
    rg.add_color_stop_rgb(0.00, *hex_rgb(pal["cortex_hi"]))
    rg.add_color_stop_rgb(0.42, *hex_rgb(pal["cortex_base"]))
    rg.add_color_stop_rgb(0.80, *hex_rgb(pal["cortex_mid"]))
    rg.add_color_stop_rgb(1.00, *hex_rgb(pal["cortex_shadow"]))
    ctx.set_source(rg)
    ctx.fill_preserve()

    # Clipped interior shading, lobe tints, and upper-left inner rim highlight
    ctx.save()
    ctx.clip()

    if lobe_overlays:
        for lx, ly, rx, ry, col_pair in lobe_overlays:
            ctx.save()
            ctx.translate(lx, ly)
            ctx.scale(rx, ry)
            lg = cairo.RadialGradient(0, -0.15, 0.1, 0, 0, 1.0)
            lg.add_color_stop_rgba(0.0, *hex_rgb(col_pair[0]), 0.86)
            lg.add_color_stop_rgba(0.75, *hex_rgb(col_pair[1]), 0.65)
            lg.add_color_stop_rgba(1.0, *hex_rgb(col_pair[1]), 0.0)
            ctx.set_source(lg)
            ctx.arc(0, 0, 1.0, 0, math.tau)
            ctx.fill()
            ctx.restore()

    # Subtle bottom-right ambient occlusion vignette
    ao = cairo.LinearGradient(-40, -80, 95, 130)
    ao.add_color_stop_rgba(0.0, 0, 0, 0, 0.0)
    ao.add_color_stop_rgba(0.65, *hex_rgb(pal["cortex_shadow"]), 0.05)
    ao.add_color_stop_rgba(1.0, *hex_rgb(pal["cortex_shadow"]), 0.34 if not is_blueprint else 0.45)
    ctx.set_source(ao)
    ctx.paint()

    # Subtle soft specular crown glow inside silhouette
    ctx.save()
    ctx.translate(-35, -75)
    ctx.scale(1.35, 0.85)
    sg = cairo.RadialGradient(0, 0, 6, 0, 0, 95)
    sg.add_color_stop_rgba(0.0, *hex_rgb(pal["ridge_hi"]), 0.28 if not is_blueprint else 0.24)
    sg.add_color_stop_rgba(1.0, *hex_rgb(pal["ridge_hi"]), 0.0)
    ctx.set_source(sg)
    ctx.arc(0, 0, 95, 0, math.tau)
    ctx.fill()
    ctx.restore()

    ctx.restore()  # unclip

    # Crisp refined outer stroke
    ink_rgb = hex_rgb(pal["ink"])
    ctx.set_source_rgba(ink_rgb[0], ink_rgb[1], ink_rgb[2], 0.96)
    ctx.set_line_width(lw)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# View 1: LATERAL (Side View — Left Hemisphere by default; flip_x=True for Right)
# ------------------------------------------------------------------------------

def _trace_lateral_cortex(ctx: cairo.Context):
    """Anatomical lateral cortex contour (Frontal -> Parietal -> Occipital -> Temporal)."""
    _trace_poly_bezier(
        ctx,
        [
            # Frontal pole sweeping up to motor/parietal crown
            (-182, -26, -158, -104, -74, -124),
            (-16, -138, 62, -132, 122, -92),
            # Parietal down to occipital pole
            (168, -60, 190, -14, 178, 22),
            (170, 46, 134, 52, 100, 44),
            # Pre-occipital notch dipping into inferior temporal lobe
            (66, 38, 34, 62, -16, 70),
            # Inferior temporal belly forward to temporal pole
            (-64, 78, -102, 68, -106, 38),
            # Deep notch between temporal pole and orbital frontal lobe
            (-108, 20, -136, 22, -158, 18),
            (-182, 14, -190, -4, -182, -26),
        ],
        start_pt=(-182, -26),
        close=True,
    )


def _draw_lateral_brainstem_and_cerebellum(ctx: cairo.Context, pal: dict, is_blueprint: bool):
    ink = hex_rgb(pal["ink"])
    crease = hex_rgb(pal["crease"])

    # 1. Brainstem (anteriorly tilted Pons bulge + tapering Medulla Oblongata)
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (22, 46, 42, 86, 54, 152),
            (36, 160, 20, 158, 8, 154),
            (-2, 114, -14, 96, -24, 78),
            (-30, 62, -20, 42, -6, 32),
            (6, 26, 18, 34, 22, 46),
        ],
        start_pt=(-6, 32),
        close=True,
    )
    lg = cairo.LinearGradient(-22, 48, 42, 148)
    lg.add_color_stop_rgb(0.0, *hex_rgb(pal["stem_hi"]))
    lg.add_color_stop_rgb(0.55, *hex_rgb(pal["stem_base"]))
    lg.add_color_stop_rgb(1.0, *hex_rgb(pal["stem_shadow"]))
    ctx.set_source(lg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.92)
    ctx.set_line_width(2.8)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()

    # Subtle pons/medulla anatomical crease
    _trace_poly_bezier(ctx, [(-10, 74, 4, 82, 22, 84)], start_pt=(-10, 74))
    ctx.set_source_rgba(*crease, 0.45)
    ctx.set_line_width(1.9)
    ctx.stroke()
    _trace_poly_bezier(ctx, [(6, 94, 16, 120, 24, 148)], start_pt=(6, 94))
    ctx.set_source_rgba(*crease, 0.35)
    ctx.set_line_width(1.6)
    ctx.stroke()
    ctx.restore()

    # 2. Cerebellum tucked beneath occipital lobe
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (92, 34, 148, 40, 156, 76),
            (162, 108, 122, 128, 76, 120),
            (46, 114, 26, 94, 24, 68),
            (22, 44, 52, 30, 92, 34),
        ],
        start_pt=(24, 68),
        close=True,
    )
    cg = cairo.RadialGradient(90, 62, 10, 96, 80, 78)
    cg.add_color_stop_rgb(0.0, *hex_rgb(pal["cerebellum_hi"]))
    cg.add_color_stop_rgb(0.58, *hex_rgb(pal["cerebellum_base"]))
    cg.add_color_stop_rgb(1.0, *hex_rgb(pal["cerebellum_dark"]))
    ctx.set_source(cg)
    ctx.fill_preserve()

    # Layered horizontal folia striations clipped inside cerebellum
    ctx.save()
    ctx.clip()
    folia = [
        ((30, 50), (74, 44, 116, 48, 152, 58)),
        ((26, 62), (72, 56, 118, 60, 156, 70)),
        ((26, 74), (74, 70, 122, 74, 156, 84)),
        ((32, 86), (76, 84, 120, 88, 150, 96)),
        ((40, 98), (80, 98, 116, 100, 140, 108)),
        ((54, 110), (84, 112, 108, 112, 126, 116)),
    ]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for sp, seg in folia:
        ctx.save()
        ctx.translate(0, -1.2)
        _trace_poly_bezier(ctx, [seg], start_pt=sp)
        ctx.set_source_rgba(*hex_rgb(pal["cerebellum_hi"]), 0.55 if not is_blueprint else 0.35)
        ctx.set_line_width(1.6)
        ctx.stroke()
        ctx.restore()

        _trace_poly_bezier(ctx, [seg], start_pt=sp)
        ctx.set_source_rgba(*crease, 0.72)
        ctx.set_line_width(1.7)
        ctx.stroke()
    ctx.restore()

    ctx.set_source_rgba(*ink, 0.94)
    ctx.set_line_width(2.8)
    ctx.stroke()
    ctx.restore()


# Detailed interlocking cortical sulci for lateral view (each item: ([p0, segs...], lw_mul))
_LATERAL_SULCI = [
    # Major Lateral (Sylvian) Fissure — deep diagonal cleft separating temporal & frontal/parietal
    ([(-104, 34), (-64, 14, -8, 4, 58, -12), (82, -18, 96, -32, 104, -44)], 1.48),
    # Central Sulcus (Rolando) — descending boundary between frontal & parietal
    ([(-18, -126), (-22, -96, -36, -64, -40, -32), (-42, -16, -34, -4, -26, 4)], 1.25),
    # Pre-central & Frontal gyri folds (interlocking organic curves + outer rim notches)
    ([(-166, -12), (-142, -26, -118, -18, -94, -28), (-76, -34, -64, -22, -52, -14)], 1.0),
    ([(-156, -54), (-126, -66, -104, -48, -76, -56), (-58, -62, -48, -80, -56, -98)], 1.0),
    ([(-124, -88), (-96, -98, -78, -82, -52, -90)], 0.95),
    ([(-92, -112), (-68, -116, -56, -102, -38, -108)], 0.9),
    ([(-138, 4), (-118, -6, -98, 2, -82, -6)], 0.9),
    ([(-172, -34), (-154, -38, -144, -28, -134, -36)], 0.85),
    ([(-144, -74), (-132, -68, -122, -74, -112, -66)], 0.85),
    # Post-central & Parietal gyri folds
    ([(18, -122), (8, -94, -4, -64, 2, -32), (8, -14, 22, -20, 32, -34)], 1.05),
    ([(58, -112), (44, -86, 30, -68, 46, -48), (60, -34, 80, -48, 86, -68)], 1.0),
    ([(96, -96), (82, -74, 94, -56, 114, -48), (132, -42, 142, -58, 134, -74)], 0.95),
    ([(46, -126), (52, -108, 66, -104, 74, -88)], 0.85),
    # Occipital folds
    ([(114, -18), (134, -26, 152, -18, 166, -6)], 0.98),
    ([(120, 12), (140, 6, 156, 16, 164, 28)], 0.95),
    ([(84, 16), (104, 10, 116, 26, 128, 34)], 0.9),
    ([(148, -56), (134, -46, 146, -34, 158, -28)], 0.85),
    # Superior & Inferior Temporal sulci
    ([(-86, 46), (-46, 34, -2, 28, 46, 16), (66, 10, 82, 0, 92, -14)], 1.12),
    ([(-66, 62), (-32, 52, 12, 48, 44, 34)], 0.95),
    ([(-96, 26), (-80, 22, -72, 32, -58, 28)], 0.85),
    # Subtle micro-gyri hooks for rich organic density
    ([(-118, -36), (-106, -44, -96, -34, -86, -40)], 0.82),
    ([(18, -74), (32, -80, 42, -70, 54, -76)], 0.82),
    ([(-12, 16), (8, 10, 22, 18, 36, 10)], 0.82),
]


def _draw_view_lateral(ctx: cairo.Context, pal: dict, is_blueprint: bool, style: str):
    _draw_lateral_brainstem_and_cerebellum(ctx, pal, is_blueprint)
    lobes = None
    if style == "lobe_map":
        lb = pal["lobes"]
        lobes = [
            (-105, -45, 92, 76, lb["frontal"]),
            (38, -78, 84, 62, lb["parietal"]),
            (-20, 26, 86, 44, lb["temporal"]),
            (138, -8, 56, 52, lb["occipital"]),
        ]
    _fill_and_outline_cortex(ctx, _trace_lateral_cortex, pal, is_blueprint=is_blueprint, lobe_overlays=lobes)
    _draw_sulci_3d(ctx, _LATERAL_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.55)


# ------------------------------------------------------------------------------
# View 2: MEDIAL (Sagittal Cross-Section — Corpus Callosum, Thalamus, Arbor Vitae)
# ------------------------------------------------------------------------------

def _trace_medial_cortex(ctx: cairo.Context):
    _trace_poly_bezier(
        ctx,
        [
            (-180, -24, -156, -104, -70, -124),
            (-12, -138, 66, -132, 124, -90),
            (168, -58, 188, -14, 176, 24),
            (164, 52, 124, 56, 92, 42),
            (58, 28, 34, 44, 14, 54),
            (-16, 68, -68, 74, -100, 44),
            (-126, 20, -160, 22, -176, 8),
            (-186, -4, -184, -14, -180, -24),
        ],
        start_pt=(-180, -24),
        close=True,
    )


_MEDIAL_SULCI = [
    # Cingulate Sulcus hugging above Corpus Callosum
    ([(-124, -22), (-106, -68, -44, -84, 22, -78), (64, -74, 88, -56, 102, -32)], 1.2),
    # Parieto-occipital & Calcarine fissures
    ([(84, -102), (92, -72, 102, -46, 114, -16)], 1.1),
    ([(96, -8), (124, -14, 148, -6, 170, 4)], 1.15),
    # Radial medial frontal & paracentral folds
    ([(-152, -38), (-132, -44, -118, -32, -104, -38)], 0.92),
    ([(-136, -78), (-112, -82, -98, -68, -82, -74)], 0.92),
    ([(-92, -112), (-74, -102, -70, -88, -56, -84)], 0.92),
    ([(-46, -124), (-38, -104, -26, -92, -18, -82)], 0.92),
    ([(2, -126), (8, -104, 18, -94, 24, -82)], 0.92),
    ([(46, -118), (44, -96, 56, -84, 62, -72)], 0.92),
    ([(118, -74), (112, -52, 128, -42, 142, -38)], 0.9),
    ([(120, 22), (138, 16, 152, 24, 162, 32)], 0.9),
    ([(-76, 48), (-54, 42, -38, 52, -22, 48)], 0.88),
]


def _draw_view_medial(ctx: cairo.Context, pal: dict, is_blueprint: bool):
    ink = hex_rgb(pal["ink"])
    crease = hex_rgb(pal["crease"])

    # 1. Outer cortical wall
    _fill_and_outline_cortex(ctx, _trace_medial_cortex, pal, is_blueprint=is_blueprint, grad_center=(-20, -40))
    _draw_sulci_3d(ctx, _MEDIAL_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.3)

    # 2. Inner sub-cortical ventricular cavity shadow behind Corpus Callosum & Thalamus
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (-76, -12, -54, -64, 18, -62),
            (66, -60, 86, -24, 72, 12),
            (54, 44, 2, 58, -46, 44),
            (-78, 34, -88, 10, -76, -12),
        ],
        start_pt=(-76, -12),
        close=True,
    )
    ctx.set_source_rgba(*hex_rgb(pal["inner_wall"]), 0.72)
    ctx.fill()
    ctx.restore()

    # 3. C-shaped Corpus Callosum (Genu, Body, Splenium) + Fornix arch
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (-74, -8, -72, -58, -6, -60),
            (46, -62, 74, -42, 68, -18),
            (64, -2, 48, 2, 44, -14),
            (40, -34, 10, -40, -18, -38),
            (-48, -36, -54, -16, -46, -4),
            (-40, 6, -58, 10, -70, 2),
            (-74, 0, -75, -4, -74, -8),
        ],
        start_pt=(-74, -8),
        close=True,
    )
    cc_grad = cairo.LinearGradient(-68, -56, 62, 4)
    cc_grad.add_color_stop_rgb(0.0, *hex_rgb(pal["callosum_hi"]))
    cc_grad.add_color_stop_rgb(0.55, *hex_rgb(pal["callosum_base"]))
    cc_grad.add_color_stop_rgb(1.0, *hex_rgb(pal["callosum_shadow"]))
    ctx.set_source(cc_grad)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.88)
    ctx.set_line_width(2.4)
    ctx.stroke()

    # Fornix curved band beneath corpus callosum
    _trace_poly_bezier(ctx, [(-24, 10, -6, -28, 38, -26)], start_pt=(-24, 10))
    ctx.set_source_rgba(*hex_rgb(pal["callosum_hi"]), 0.85)
    ctx.set_line_width(4.2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()

    # 4. Thalamus (central egg) + Hypothalamus/Pituitary + Amygdala/Hippocampus
    ctx.save()
    # Hippocampal/parahippocampal curve
    _trace_poly_bezier(
        ctx,
        [(-34, 46, -6, 56, 26, 46), (44, 40, 44, 24, 24, 28), (-2, 34, -24, 34, -34, 46)],
        start_pt=(-34, 46),
        close=True,
    )
    ctx.set_source_rgba(*hex_rgb(pal["hippocampus"]), 0.92)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.78)
    ctx.set_line_width(1.8)
    ctx.stroke()

    # Amygdala almond node
    ctx.arc(-34, 44, 10.5, 0, math.tau)
    ctx.set_source_rgba(*hex_rgb(pal["amygdala"]), 0.94)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.82)
    ctx.set_line_width(1.8)
    ctx.stroke()

    # Thalamus oval
    ctx.save()
    ctx.translate(12, 6)
    ctx.rotate(-0.18)
    ctx.scale(28, 20)
    ctx.arc(0, 0, 1.0, 0, math.tau)
    ctx.restore()
    tg = cairo.RadialGradient(6, 0, 4, 12, 6, 30)
    tg.add_color_stop_rgb(0.0, *hex_rgb(pal["cortex_hi"]))
    tg.add_color_stop_rgb(1.0, *hex_rgb(pal["thalamus"]))
    ctx.set_source(tg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.85)
    ctx.set_line_width(2.0)
    ctx.stroke()
    # Interthalamic adhesion dot
    ctx.arc(14, 6, 4.5, 0, math.tau)
    ctx.set_source_rgba(*crease, 0.55)
    ctx.fill()
    ctx.restore()

    # 5. Midbrain, Pons, Medulla cut cross-section
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (-4, 26, -24, 48, -16, 78),
            (-6, 98, 10, 120, 16, 152),
            (32, 156, 44, 154, 48, 148),
            (38, 106, 32, 76, 34, 44),
            (36, 26, 18, 20, -4, 26),
        ],
        start_pt=(-4, 26),
        close=True,
    )
    sg = cairo.LinearGradient(-16, 42, 40, 146)
    sg.add_color_stop_rgb(0.0, *hex_rgb(pal["stem_hi"]))
    sg.add_color_stop_rgb(0.55, *hex_rgb(pal["stem_base"]))
    sg.add_color_stop_rgb(1.0, *hex_rgb(pal["stem_shadow"]))
    ctx.set_source(sg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.9)
    ctx.set_line_width(2.5)
    ctx.stroke()

    # Vertical cerebral aqueduct canal
    _trace_poly_bezier(ctx, [(16, 26, 20, 68, 26, 142)], start_pt=(16, 26))
    ctx.set_source_rgba(*hex_rgb(pal["callosum_hi"]), 0.72)
    ctx.set_line_width(2.4)
    ctx.stroke()
    ctx.restore()

    # 6. Sagittal Cut Cerebellum with Branching Arbor Vitae ("Tree of Life")
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (38, 44, 88, 28, 142, 48),
            (158, 72, 146, 114, 98, 120),
            (58, 124, 34, 96, 34, 68),
            (34, 54, 36, 48, 38, 44),
        ],
        start_pt=(38, 44),
        close=True,
    )
    cg = cairo.RadialGradient(84, 72, 8, 92, 78, 68)
    cg.add_color_stop_rgb(0.0, *hex_rgb(pal["cerebellum_base"]))
    cg.add_color_stop_rgb(1.0, *hex_rgb(pal["cerebellum_dark"]))
    ctx.set_source(cg)
    ctx.fill_preserve()

    ctx.save()
    ctx.clip()
    # White-matter Arbor Vitae branches
    arbor = [
        ((38, 72), (62, 68, 86, 60, 114, 54)),
        ((66, 66), (82, 54, 94, 46, 110, 42)),
        ((76, 64), (96, 72, 114, 74, 134, 72)),
        ((62, 70), (80, 84, 100, 94, 122, 98)),
        ((52, 74), (64, 92, 78, 104, 94, 112)),
        ((92, 58), (108, 56, 124, 58, 136, 62)),
        ((92, 84), (108, 84, 120, 86, 132, 88)),
    ]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for sp, seg in arbor:
        _trace_poly_bezier(ctx, [seg], start_pt=sp)
        ctx.set_source_rgba(*hex_rgb(pal["arbor_white"]), 0.90)
        ctx.set_line_width(3.1 if sp[0] < 70 else 2.0)
        ctx.stroke()
    ctx.restore()

    ctx.set_source_rgba(*ink, 0.92)
    ctx.set_line_width(2.6)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# View 3: TOP / DORSAL (Superior View — Left & Right Hemispheres + Central Fissure)
# ------------------------------------------------------------------------------

def _trace_top_hemisphere(ctx: cairo.Context, side: int = -1):
    """side = -1 for left hemisphere, +1 for right hemisphere."""
    s = side
    _trace_poly_bezier(
        ctx,
        [
            # Central midline at frontal pole -> sweeps out laterally -> wraps back to occipital pole
            (s * 2, -162, s * 56, -158, s * 98, -104),
            (s * 136, -54, s * 144, 14, s * 124, 78),
            (s * 102, 138, s * 56, 166, s * 3, 160),
            # Straight-organic central longitudinal fissure back to frontal pole
            (s * 2, 108, s * 2, 10, s * 2, -162),
        ],
        start_pt=(s * 2, -162),
        close=True,
    )


def _build_top_sulci():
    # Winding, branching S-shaped dorsal gyri + perimeter notches for realistic top view
    left_folds = [
        ([(-14, -146), (-36, -138, -28, -112, -52, -102), (-68, -96, -74, -114, -90, -106)], 1.02),
        ([(-10, -112), (-26, -98, -18, -74, -40, -64), (-60, -56, -78, -76, -106, -64)], 1.06),
        ([(-56, -138), (-58, -122, -46, -112, -52, -96)], 0.88),
        ([(-108, -74), (-92, -62, -94, -46, -118, -38)], 0.92),
        ([(-12, -62), (-34, -46, -54, -28, -82, -34), (-104, -38, -116, -20, -130, -16)], 1.18),
        ([(-28, -28), (-42, -10, -34, 8, -54, 16), (-74, 24, -88, 6, -108, 16)], 1.02),
        ([(-12, -6), (-26, 8, -18, 28, -42, 34), (-62, 40, -76, 56, -102, 50)], 1.04),
        ([(-122, 10), (-106, 22, -106, 38, -124, 46)], 0.90),
        ([(-14, 46), (-38, 52, -44, 72, -68, 76), (-90, 80, -98, 66, -114, 76)], 1.02),
        ([(-16, 82), (-40, 88, -46, 108, -70, 112), (-88, 114, -96, 100, -108, 108)], 0.98),
        ([(-14, 116), (-34, 122, -42, 138, -66, 138)], 0.94),
        ([(-22, 144), (-38, 146, -46, 154, -58, 152)], 0.86),
        ([(-62, -26), (-68, -10, -58, 4, -72, 14)], 0.86),
    ]
    all_folds = list(left_folds)
    for pts, lw in left_folds:
        m_pts = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                m_pts.append((-pt[0] + 2, pt[1] + 4))
            else:
                m_pts.append((-pt[0] + 2, pt[1] + 3, -pt[2] - 2, pt[3] - 2, -pt[4] + 1, pt[5] + 3))
        all_folds.append((m_pts, lw))
    return all_folds


_TOP_SULCI = _build_top_sulci()


def _draw_view_top(ctx: cairo.Context, pal: dict, is_blueprint: bool, style: str):
    ink = hex_rgb(pal["ink"])
    lobes_l = lobes_r = None
    if style == "lobe_map":
        lb = pal["lobes"]
        lobes_l = [(-58, -92, 68, 72, lb["frontal"]), (-68, 36, 72, 74, lb["parietal"]), (-48, 128, 52, 40, lb["occipital"])]
        lobes_r = [(58, -92, 68, 72, lb["frontal"]), (68, 36, 72, 74, lb["parietal"]), (48, 128, 52, 40, lb["occipital"])]

    _fill_and_outline_cortex(ctx, lambda c: _trace_top_hemisphere(c, -1), pal, is_blueprint=is_blueprint, grad_center=(-46, -55), grad_radius=205, lobe_overlays=lobes_l)
    _fill_and_outline_cortex(ctx, lambda c: _trace_top_hemisphere(c, 1), pal, is_blueprint=is_blueprint, grad_center=(32, -55), grad_radius=205, lobe_overlays=lobes_r)
    _draw_sulci_3d(ctx, _TOP_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.4)

    # Dark deep longitudinal fissure line down the center
    ctx.save()
    _trace_poly_bezier(ctx, [(0, -158, -2, -30, 2, 60), (1, 112, 0, 144, 0, 158)], start_pt=(0, -158))
    ctx.set_source_rgba(*ink, 0.96)
    ctx.set_line_width(4.2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# View 4: FRONT / ANTERIOR (Twin Frontal Lobes, Temporal Flares, Descending Stem)
# ------------------------------------------------------------------------------

def _trace_front_hemisphere(ctx: cairo.Context, side: int = -1):
    s = side
    _trace_poly_bezier(
        ctx,
        [
            (s * 2, -142, s * 66, -142, s * 116, -92),
            (s * 144, -62, s * 150, 2, s * 138, 46),
            (s * 126, 80, s * 86, 86, s * 46, 72),
            (s * 24, 64, s * 6, 62, s * 2, 48),
            (s * 2, 8, s * 2, -74, s * 2, -142),
        ],
        start_pt=(s * 2, -142),
        close=True,
    )


def _build_front_sulci():
    left = [
        ([(-14, -126), (-36, -118, -32, -94, -56, -86), (-74, -80, -84, -96, -104, -86)], 1.0),
        ([(-56, -128), (-58, -110, -46, -98, -56, -84)], 0.88),
        ([(-12, -88), (-34, -76, -26, -52, -52, -46), (-74, -40, -90, -56, -118, -42)], 1.04),
        ([(-102, -70), (-92, -54, -96, -40, -120, -28)], 0.92),
        ([(-14, -44), (-40, -34, -48, -14, -76, -12), (-98, -10, -114, -22, -134, -8)], 1.04),
        ([(-46, -20), (-56, -4, -48, 12, -68, 18)], 0.90),
        ([(-16, -2), (-40, 6, -50, 24, -78, 22), (-98, 20, -114, 34, -134, 24)], 1.0),
        ([(-14, 34), (-38, 38, -56, 52, -84, 52), (-102, 52, -116, 44, -126, 52)], 0.96),
        ([(-76, 6), (-86, -4, -98, 2, -110, -6)], 0.86),
        ([(-126, 10), (-112, 16, -110, 28, -128, 34)], 0.86),
    ]
    all_folds = list(left)
    for pts, lw in left:
        m = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                m.append((-pt[0] + 2, pt[1] + 2))
            else:
                m.append((-pt[0] + 2, pt[1] + 2, -pt[2] - 2, pt[3] - 2, -pt[4] + 1, pt[5] + 2))
        all_folds.append((m, lw))
    return all_folds


_FRONT_SULCI = _build_front_sulci()


def _draw_view_front(ctx: cairo.Context, pal: dict, is_blueprint: bool, style: str):
    ink = hex_rgb(pal["ink"])
    crease = hex_rgb(pal["crease"])

    # 1. Shadowed Cerebellum lobes peeking under temporal lobes
    for s in (-1, 1):
        ctx.save()
        _trace_poly_bezier(
            ctx,
            [
                (s * 24, 58, s * 86, 56, s * 116, 78),
                (s * 124, 96, s * 94, 114, s * 54, 110),
                (s * 30, 106, s * 18, 92, s * 24, 58),
            ],
            start_pt=(s * 24, 58),
            close=True,
        )
        cg = cairo.LinearGradient(0, 62, 0, 112)
        cg.add_color_stop_rgb(0.0, *hex_rgb(pal["cerebellum_base"]))
        cg.add_color_stop_rgb(1.0, *hex_rgb(pal["cerebellum_dark"]))
        ctx.set_source(cg)
        ctx.fill_preserve()
        ctx.set_source_rgba(*ink, 0.9)
        ctx.set_line_width(2.5)
        ctx.stroke()
        for fy in (80, 92, 102):
            _trace_poly_bezier(ctx, [(s * 34, fy, s * 74, fy + 4, s * 106, fy - 2)], start_pt=(s * 34, fy))
            ctx.set_source_rgba(*crease, 0.65)
            ctx.set_line_width(1.6)
            ctx.stroke()
        ctx.restore()

    # 2. Central Pons + Brainstem descending
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (-36, 46, -42, 74, -22, 92),
            (-18, 122, -16, 146, -14, 162),
            (0, 166, 10, 166, 14, 162),
            (16, 146, 18, 122, 22, 92),
            (42, 74, 36, 46, 26, 40),
            (0, 36, -26, 40, -36, 46),
        ],
        start_pt=(-36, 46),
        close=True,
    )
    sg = cairo.LinearGradient(-32, 52, 32, 152)
    sg.add_color_stop_rgb(0.0, *hex_rgb(pal["stem_hi"]))
    sg.add_color_stop_rgb(0.55, *hex_rgb(pal["stem_base"]))
    sg.add_color_stop_rgb(1.0, *hex_rgb(pal["stem_shadow"]))
    ctx.set_source(sg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.92)
    ctx.set_line_width(2.7)
    ctx.stroke()
    _trace_poly_bezier(ctx, [(0, 62, 0, 108, 0, 162)], start_pt=(0, 62))
    ctx.set_source_rgba(*crease, 0.48)
    ctx.set_line_width(1.8)
    ctx.stroke()
    ctx.restore()

    # 3. Twin Anterior Hemispheres
    lobes_l = lobes_r = None
    if style == "lobe_map":
        lb = pal["lobes"]
        lobes_l = [(-58, -46, 68, 86, lb["frontal"]), (-108, 34, 42, 48, lb["temporal"])]
        lobes_r = [(58, -46, 68, 86, lb["frontal"]), (108, 34, 42, 48, lb["temporal"])]
    _fill_and_outline_cortex(ctx, lambda c: _trace_front_hemisphere(c, -1), pal, is_blueprint=is_blueprint, grad_center=(-54, -48), grad_radius=195, lobe_overlays=lobes_l)
    _fill_and_outline_cortex(ctx, lambda c: _trace_front_hemisphere(c, 1), pal, is_blueprint=is_blueprint, grad_center=(42, -48), grad_radius=195, lobe_overlays=lobes_r)
    _draw_sulci_3d(ctx, _FRONT_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.35)

    ctx.save()
    _trace_poly_bezier(ctx, [(0, -138, -1, -40, 1, 24), (0, 42, 0, 52, 0, 58)], start_pt=(0, -138))
    ctx.set_source_rgba(*ink, 0.95)
    ctx.set_line_width(4.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# View 5: BACK / POSTERIOR (Occipital Hemispheres + Prominent Bi-Lobed Cerebellum)
# ------------------------------------------------------------------------------

def _trace_back_hemisphere(ctx: cairo.Context, side: int = -1):
    s = side
    _trace_poly_bezier(
        ctx,
        [
            (s * 2, -146, s * 68, -144, s * 116, -94),
            (s * 144, -64, s * 146, -8, s * 128, 32),
            (s * 112, 60, s * 62, 54, s * 18, 34),
            (s * 8, 28, s * 2, 18, s * 2, 4),
            (s * 2, -40, s * 2, -96, s * 2, -146),
        ],
        start_pt=(s * 2, -146),
        close=True,
    )


def _build_back_sulci():
    left = [
        ([(-14, -128), (-36, -120, -32, -96, -56, -88), (-76, -82, -88, -98, -110, -86)], 1.0),
        ([(-56, -130), (-60, -110, -48, -98, -58, -86)], 0.88),
        ([(-12, -88), (-34, -76, -26, -54, -56, -48), (-80, -42, -96, -58, -122, -44)], 1.04),
        ([(-106, -72), (-96, -56, -100, -42, -126, -30)], 0.92),
        ([(-14, -44), (-40, -34, -50, -16, -80, -18), (-102, -20, -116, -8, -132, 4)], 1.02),
        ([(-46, -24), (-56, -10, -48, 8, -68, 12)], 0.90),
        ([(-16, -6), (-42, 0, -56, 16, -84, 16), (-104, 16, -116, 26, -120, 34)], 0.98),
        ([(-76, -2), (-88, -10, -100, -4, -112, -12)], 0.86),
    ]
    all_folds = list(left)
    for pts, lw in left:
        m = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                m.append((-pt[0] + 2, pt[1] + 2))
            else:
                m.append((-pt[0] + 2, pt[1] + 2, -pt[2] - 2, pt[3] - 2, -pt[4] + 1, pt[5] + 2))
        all_folds.append((m, lw))
    return all_folds


_BACK_SULCI = _build_back_sulci()


def _draw_view_back(ctx: cairo.Context, pal: dict, is_blueprint: bool, style: str):
    ink = hex_rgb(pal["ink"])
    crease = hex_rgb(pal["crease"])

    # 1. Descending Brainstem under the cerebellum
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (-22, 86, -18, 126, -14, 162),
            (0, 166, 10, 166, 14, 162),
            (18, 126, 22, 86, 22, 74),
            (0, 70, -22, 74, -22, 86),
        ],
        start_pt=(-22, 86),
        close=True,
    )
    sg = cairo.LinearGradient(-20, 90, 20, 160)
    sg.add_color_stop_rgb(0.0, *hex_rgb(pal["stem_hi"]))
    sg.add_color_stop_rgb(0.6, *hex_rgb(pal["stem_base"]))
    sg.add_color_stop_rgb(1.0, *hex_rgb(pal["stem_shadow"]))
    ctx.set_source(sg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*ink, 0.92)
    ctx.set_line_width(2.6)
    ctx.stroke()
    _trace_poly_bezier(ctx, [(0, 98, 0, 130, 0, 162)], start_pt=(0, 98))
    ctx.set_source_rgba(*crease, 0.45)
    ctx.set_line_width(1.7)
    ctx.stroke()
    ctx.restore()

    # 2. Prominent Bi-Lobed Cerebellum + Central Vermis
    ctx.save()
    _trace_poly_bezier(
        ctx,
        [
            (0, 22, 46, 18, 108, 36),
            (126, 54, 122, 98, 78, 114),
            (46, 124, 16, 114, 0, 104),
            (-16, 114, -46, 124, -78, 114),
            (-122, 98, -126, 54, -108, 36),
            (-46, 18, 0, 22, 0, 22),
        ],
        start_pt=(0, 22),
        close=True,
    )
    cg = cairo.RadialGradient(-18, 52, 12, 0, 72, 118)
    cg.add_color_stop_rgb(0.0, *hex_rgb(pal["cerebellum_hi"]))
    cg.add_color_stop_rgb(0.58, *hex_rgb(pal["cerebellum_base"]))
    cg.add_color_stop_rgb(1.0, *hex_rgb(pal["cerebellum_dark"]))
    ctx.set_source(cg)
    ctx.fill_preserve()

    ctx.save()
    ctx.clip()
    # Horizontal curved folia across both cerebellar hemispheres
    for fy in (34, 46, 58, 70, 82, 94, 106):
        _trace_poly_bezier(ctx, [(-118, fy - 4, -46, fy + 6, -10, fy)], start_pt=(-118, fy - 4))
        ctx.set_source_rgba(*crease, 0.72)
        ctx.set_line_width(1.6)
        ctx.stroke()
        _trace_poly_bezier(ctx, [(10, fy, 46, fy + 6, 118, fy - 4)], start_pt=(10, fy))
        ctx.set_source_rgba(*crease, 0.72)
        ctx.set_line_width(1.6)
        ctx.stroke()
    # Central Vermis ridge column
    _trace_poly_bezier(ctx, [(-11, 24, -13, 64, -9, 106)], start_pt=(-11, 24))
    ctx.set_source_rgba(*crease, 0.55)
    ctx.set_line_width(1.6)
    ctx.stroke()
    _trace_poly_bezier(ctx, [(11, 24, 13, 64, 9, 106)], start_pt=(11, 24))
    ctx.set_source_rgba(*crease, 0.55)
    ctx.set_line_width(1.6)
    ctx.stroke()
    ctx.restore()

    ctx.set_source_rgba(*ink, 0.94)
    ctx.set_line_width(2.8)
    ctx.stroke()
    ctx.restore()

    # 3. Twin Posterior Occipital/Parietal Hemispheres
    lobes_l = lobes_r = None
    if style == "lobe_map":
        lb = pal["lobes"]
        lobes_l = [(-56, -86, 62, 54, lb["parietal"]), (-64, -8, 66, 56, lb["occipital"])]
        lobes_r = [(56, -86, 62, 54, lb["parietal"]), (64, -8, 66, 56, lb["occipital"])]
    _fill_and_outline_cortex(ctx, lambda c: _trace_back_hemisphere(c, -1), pal, is_blueprint=is_blueprint, grad_center=(-54, -55), grad_radius=190, lobe_overlays=lobes_l)
    _fill_and_outline_cortex(ctx, lambda c: _trace_back_hemisphere(c, 1), pal, is_blueprint=is_blueprint, grad_center=(42, -55), grad_radius=190, lobe_overlays=lobes_r)
    _draw_sulci_3d(ctx, _BACK_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.35)

    ctx.save()
    _trace_poly_bezier(ctx, [(0, -142, -1, -72, 0, 12)], start_pt=(0, -142))
    ctx.set_source_rgba(*ink, 0.95)
    ctx.set_line_width(4.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# View 6: THREE-QUARTER HERO VIEW (Foreground Hemisphere + Peeking Far Hemisphere)
# ------------------------------------------------------------------------------

def _trace_3q_far_hemisphere(ctx: cairo.Context):
    """Upper-back far hemisphere crest visible behind the longitudinal fissure."""
    _trace_poly_bezier(
        ctx,
        [
            (-164, -22, -136, -120, -42, -142),
            (28, -158, 102, -136, 146, -74),
            (162, -46, 150, -14, 120, -14),
            (22, -38, -78, -50, -164, -22),
        ],
        start_pt=(-164, -22),
        close=True,
    )


def _trace_3q_near_hemisphere(ctx: cairo.Context):
    _trace_poly_bezier(
        ctx,
        [
            (-168, -18, -144, -98, -62, -120),
            (-4, -134, 72, -124, 128, -82),
            (170, -48, 184, -8, 170, 26),
            (158, 50, 122, 54, 90, 44),
            (58, 36, 26, 62, -18, 70),
            (-64, 78, -96, 66, -100, 38),
            (-104, 22, -128, 22, -148, 18),
            (-168, 14, -176, 0, -168, -18),
        ],
        start_pt=(-168, -18),
        close=True,
    )


_3Q_FAR_SULCI = [
    ([(-92, -112), (-74, -122, -56, -116, -44, -124)], 0.9),
    ([(-24, -136), (-8, -128, 10, -134, 26, -124)], 0.9),
    ([(44, -128), (64, -122, 78, -110, 98, -112)], 0.9),
]


def _draw_view_three_quarter(ctx: cairo.Context, pal: dict, is_blueprint: bool, style: str):
    ink = hex_rgb(pal["ink"])

    # 1. Far hemisphere crest in upper background (slightly darker for depth separation)
    far_pal = dict(pal)
    far_pal["cortex_hi"] = pal["cortex_base"]
    far_pal["cortex_base"] = pal["cortex_mid"]
    _fill_and_outline_cortex(
        ctx, _trace_3q_far_hemisphere, far_pal, is_blueprint=is_blueprint,
        grad_center=(10, -110), grad_radius=160, lw=2.8,
    )
    _draw_sulci_3d(ctx, _3Q_FAR_SULCI, far_pal, is_blueprint=is_blueprint, base_lw=2.1, alpha=0.85)

    # 2. Brainstem + Cerebellum (shifted slightly inward for 3/4 foreshortening)
    ctx.save()
    ctx.translate(-8, 0)
    ctx.scale(0.94, 1.0)
    _draw_lateral_brainstem_and_cerebellum(ctx, pal, is_blueprint)
    ctx.restore()

    # 3. Foreground near hemisphere
    lobes = None
    if style == "lobe_map":
        lb = pal["lobes"]
        lobes = [
            (-96, -42, 86, 72, lb["frontal"]),
            (42, -74, 80, 60, lb["parietal"]),
            (-14, 28, 80, 42, lb["temporal"]),
            (132, -8, 52, 48, lb["occipital"]),
        ]
    _fill_and_outline_cortex(ctx, _trace_3q_near_hemisphere, pal, is_blueprint=is_blueprint, grad_center=(-38, -50), lobe_overlays=lobes)

    # Reuse slightly foreshortened lateral sulci cleanly
    ctx.save()
    ctx.translate(6, 2)
    ctx.scale(0.93, 0.97)
    _draw_sulci_3d(ctx, _LATERAL_SULCI, pal, is_blueprint=is_blueprint, base_lw=2.5)
    ctx.restore()

    # Deep dark longitudinal cleft separating near & far hemispheres
    ctx.save()
    _trace_poly_bezier(ctx, [(-162, -24, -92, -124, 34, -122), (86, -120, 128, -94, 152, -56)], start_pt=(-162, -24))
    ctx.set_source_rgba(*ink, 0.72)
    ctx.set_line_width(3.4)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------
# Highlights, Neural Pathway Pulses & Public `draw_canonical_brain` API
# ------------------------------------------------------------------------------

def _draw_region_highlights(
    ctx: cairo.Context,
    view: str,
    highlight_regions,
    pal: dict,
    t: float,
    glow_intensity: float,
):
    if not highlight_regions:
        return
    table = _REGION_ANCHORS.get(view, _REGION_ANCHORS["lateral"])
    pulse = 0.5 + 0.5 * math.sin(t * 4.2)

    for idx, item in enumerate(highlight_regions):
        if isinstance(item, (tuple, list)):
            reg_name = str(item[0]).strip().lower()
            col_hex = str(item[1]) if len(item) > 1 else pal["glow_default"]
        else:
            reg_name = str(item).strip().lower()
            col_hex = pal["glow_default"]

        if reg_name not in table:
            continue
        rx, ry = table[reg_name]
        rgb = hex_rgb(col_hex)

        # Multi-ring radial bioluminescent glow
        ctx.save()
        rad_outer = (44.0 + 7.0 * pulse) * clamp(glow_intensity, 0.3, 1.8)
        rg = cairo.RadialGradient(rx, ry, 2.0, rx, ry, rad_outer)
        rg.add_color_stop_rgba(0.00, 1.0, 0.98, 0.90, 0.90)
        rg.add_color_stop_rgba(0.26, rgb[0], rgb[1], rgb[2], 0.72)
        rg.add_color_stop_rgba(0.62, rgb[0], rgb[1], rgb[2], 0.25)
        rg.add_color_stop_rgba(1.00, rgb[0], rgb[1], rgb[2], 0.0)
        ctx.set_source(rg)
        ctx.arc(rx, ry, rad_outer, 0, math.tau)
        ctx.fill()

        # Expanding sonar ping ring
        ping_phase = (t * 0.85 + idx * 0.31) % 1.0
        ping_r = 12.0 + ping_phase * 36.0
        ctx.arc(rx, ry, ping_r, 0, math.tau)
        ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], (1.0 - ping_phase) * 0.72)
        ctx.set_line_width(2.2)
        ctx.stroke()

        # Crisp core hotspot dot
        ctx.arc(rx, ry, 5.5, 0, math.tau)
        ctx.set_source_rgba(1.0, 0.98, 0.92, 0.95)
        ctx.fill()
        ctx.restore()


def _draw_neural_paths(ctx: cairo.Context, view: str, neural_paths, pal: dict, t: float):
    if not neural_paths:
        return
    table = _REGION_ANCHORS.get(view, _REGION_ANCHORS["lateral"])

    for idx, item in enumerate(neural_paths):
        if len(item) < 2:
            continue
        r1 = str(item[0]).strip().lower()
        r2 = str(item[1]).strip().lower()
        col_hex = str(item[2]) if len(item) > 2 else pal["path_default"]
        if r1 not in table or r2 not in table:
            continue

        x1, y1 = table[r1]
        x2, y2 = table[r2]
        mx = (x1 + x2) * 0.5
        my = (y1 + y2) * 0.5 - max(28.0, abs(x2 - x1) * 0.22)
        rgb = hex_rgb(col_hex)

        ctx.save()
        # Soft luminous pathway arc
        ctx.move_to(x1, y1)
        ctx.curve_to((x1 + mx) * 0.5, my, (x2 + mx) * 0.5, my, x2, y2)
        ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], 0.26)
        ctx.set_line_width(6.5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

        ctx.move_to(x1, y1)
        ctx.curve_to((x1 + mx) * 0.5, my, (x2 + mx) * 0.5, my, x2, y2)
        ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], 0.92)
        ctx.set_line_width(2.4)
        ctx.stroke()

        # Animated traveling synaptic pulse spark along cubic Bezier
        u = (t * 0.72 + idx * 0.27) % 1.0
        iu = 1.0 - u
        cx1, cy1 = (x1 + mx) * 0.5, my
        cx2, cy2 = (x2 + mx) * 0.5, my
        px = (iu ** 3) * x1 + 3 * (iu ** 2) * u * cx1 + 3 * iu * (u ** 2) * cx2 + (u ** 3) * x2
        py = (iu ** 3) * y1 + 3 * (iu ** 2) * u * cy1 + 3 * iu * (u ** 2) * cy2 + (u ** 3) * y2

        sg = cairo.RadialGradient(px, py, 1.0, px, py, 14.0)
        sg.add_color_stop_rgba(0.0, 1.0, 1.0, 0.95, 1.0)
        sg.add_color_stop_rgba(0.35, rgb[0], rgb[1], rgb[2], 0.85)
        sg.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
        ctx.set_source(sg)
        ctx.arc(px, py, 14.0, 0, math.tau)
        ctx.fill()
        ctx.restore()


def draw_canonical_brain(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    scale: float = 1.0,
    view: str = "lateral",
    style: str = "anatomical",
    flip_x: bool = False,
    highlight_regions=None,
    neural_paths=None,
    t: float = 0.0,
    show_shadow: bool = True,
    glow_intensity: float = 1.0,
):
    """
    Draw the official canonical 2D human brain centered at `(cx, cy)`.

    Args:
        view: "lateral" | "medial" | "top" | "front" | "back" | "three_quarter"
        style: "anatomical" | "blueprint" | "lobe_map"
        flip_x: Mirror horizontally (e.g., show right hemisphere in "lateral" / "three_quarter")
        highlight_regions: List of region names (e.g. ["visual", "tpj"]) or (region, "#HEX")
        neural_paths: List of (region_a, region_b) or (region_a, region_b, "#HEX")
        t: Live animation time in seconds (drives pulsing region glow & traveling sparks)
    """
    v = view if view in VALID_VIEWS else "lateral"
    st = style if style in VALID_STYLES else "anatomical"
    pal = STYLE_PALETTES[st]
    is_bp = st == "blueprint"

    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(-scale if flip_x else scale, scale)

    # Soft grounded drop shadow / ambient stage halo
    if show_shadow:
        ctx.save()
        if is_bp:
            hg = cairo.RadialGradient(0, 0, 20, 0, 0, 215)
            hg.add_color_stop_rgba(0.0, 0.15, 0.72, 0.95, 0.22)
            hg.add_color_stop_rgba(1.0, 0.04, 0.20, 0.36, 0.0)
            ctx.set_source(hg)
            ctx.arc(0, 0, 215, 0, math.tau)
            ctx.fill()
        else:
            ctx.translate(6, 152)
            ctx.scale(1.45, 0.22)
            sg = cairo.RadialGradient(0, 0, 8, 0, 0, 115)
            sg.add_color_stop_rgba(0.0, 0.02, 0.03, 0.06, 0.42)
            sg.add_color_stop_rgba(1.0, 0.02, 0.03, 0.06, 0.0)
            ctx.set_source(sg)
            ctx.arc(0, 0, 115, 0, math.tau)
            ctx.fill()
        ctx.restore()

    if v == "lateral":
        _draw_view_lateral(ctx, pal, is_bp, st)
    elif v == "medial":
        _draw_view_medial(ctx, pal, is_bp)
    elif v == "top":
        _draw_view_top(ctx, pal, is_bp, st)
    elif v == "front":
        _draw_view_front(ctx, pal, is_bp, st)
    elif v == "back":
        _draw_view_back(ctx, pal, is_bp, st)
    elif v == "three_quarter":
        _draw_view_three_quarter(ctx, pal, is_bp, st)

    _draw_neural_paths(ctx, v, neural_paths, pal, t)
    _draw_region_highlights(ctx, v, highlight_regions, pal, t, glow_intensity)

    ctx.restore()


# ------------------------------------------------------------------------------
# Reference Sheet Generator (`references/anatomy/brain_all_angles.png`)
# ------------------------------------------------------------------------------

def render_brain_reference_sheet(out_path: str = None) -> str:
    """Render the official multi-angle canonical brain turnaround & style reference sheet."""
    from environment_engine import make_surface, rounded_rect, surface_to_premul_rgba_f32, apply_film_grade
    from typography_engine import draw_ft_text, draw_callout_note, draw_badge_label, draw_kila_watermark
    from PIL import Image
    import numpy as np

    if out_path is None:
        out_path = os.path.abspath(
            os.path.join(_SCRIPTS_DIR, "..", "references", "anatomy", "brain_all_angles.png")
        )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    W, H = 2400, 1520
    surf, ctx = make_surface(W, H)

    # Dark slate documentary studio background + subtle blueprint grid
    bg = cairo.LinearGradient(0, 0, 0, H)
    bg.add_color_stop_rgb(0.0, *hex_rgb("#0A1726"))
    bg.add_color_stop_rgb(1.0, *hex_rgb("#06101B"))
    ctx.set_source(bg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    ctx.save()
    ctx.set_source_rgba(0.28, 0.62, 0.88, 0.06)
    ctx.set_line_width(1.0)
    for gx in range(0, W, 60):
        ctx.move_to(gx, 0); ctx.line_to(gx, H); ctx.stroke()
    for gy in range(0, H, 60):
        ctx.move_to(0, gy); ctx.line_to(W, gy); ctx.stroke()
    ctx.restore()

    # Header
    draw_ft_text(
        ctx, "KÌ LẠ · CANONICAL HUMAN BRAIN ENGINE (6 GÓC ĐỘ & 3 PHONG CÁCH)",
        64, 72, size=34, weight=900, color_hex="#F5F8FA",
    )
    draw_ft_text(
        ctx, "Chuẩn dựng hình não bộ 2D bắt buộc trong scripts/brain_engine.py — thay thế hoàn toàn hình vẽ thô sơ",
        64, 108, size=20, weight=600, color_hex="#9CC3DF",
    )
    draw_kila_watermark(ctx, corner="top_right", target_h=44, margin_x=1920 - (W - 64), margin_y=36, alpha=0.55)

    # Row 1 & Row 2: All 6 anatomical angles
    cards = [
        ("lateral", "1. MẶT BÊN (LATERAL)", "Thùy Trán · Đỉnh · Chẩm · Thái Dương · Tiểu não", False),
        ("medial", "2. MẶT CẮT DỌC GIỮA (MEDIAL)", "Thể chai · Đồi thị · Hồi hải mã · Hạch hạnh nhân · Arbor Vitae", False),
        ("top", "3. NHÌN TỪ TRÊN (TOP / DORSAL)", "Hai bán cầu đối xứng & Rãnh liên bán cầu", False),
        ("front", "4. NHÌN CHÍNH DIỆN (FRONT)", "Hai thùy trán · Cực thái dương · Thân não", False),
        ("back", "5. NHÌN TỪ SAU (BACK)", "Thùy chẩm · Tiểu não 2 bán cầu & Thùy nhộng", False),
        ("three_quarter", "6. GÓC NGHIÊNG 3/4 (3/4 HERO)", "Góc phối cảnh nổi khối hai bán cầu cho cảnh giải mã", False),
    ]

    card_w, card_h = 736, 420
    gap_x, gap_y = 32, 26
    start_x, start_y = 64, 140

    for idx, (view_id, title_vi, sub_vi, flip_flag) in enumerate(cards):
        col = idx % 3
        row = idx // 3
        x = start_x + col * (card_w + gap_x)
        y = start_y + row * (card_h + gap_y)

        # Card panel
        rounded_rect(ctx, x, y, card_w, card_h, 18)
        ctx.set_source_rgba(0.06, 0.13, 0.22, 0.85)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.32, 0.65, 0.90, 0.24)
        ctx.set_line_width(1.6)
        ctx.stroke()

        draw_ft_text(ctx, title_vi, x + 24, y + 40, size=22, weight=800, color_hex="#F5C242")
        draw_ft_text(ctx, sub_vi, x + 24, y + 66, size=15.5, weight=600, color_hex="#B5CEE3")

        draw_canonical_brain(
            ctx,
            cx=x + card_w * 0.5,
            cy=y + 242,
            scale=0.84,
            view=view_id,
            style="anatomical",
            flip_x=flip_flag,
        )

    # Row 3: 3 Documentary Styles + Live Region Callout Demo
    row3_y = start_y + 2 * (card_h + gap_y) + 6
    row3_h = 448

    demos = [
        ("lobe_map", "PHÂN VÙNG THÙY NÃO (LOBE MAP)", "style='lobe_map' · Dễ phân biệt Trán / Đỉnh / Thái dương / Chẩm", ["frontal", "tpj"]),
        ("blueprint", "HỒ SƠ KHOA HỌC (BLUEPRINT HUD)", "style='blueprint' + neural_paths · Đèn xung thần kinh động 30fps", ["prefrontal", "amygdala", "visual"]),
        ("anatomical", "VÍ DỤ GỌI TÊN VÙNG (SACCADIC SUPPRESSION)", "get_brain_region_anchor('lateral', 'visual') + highlight_regions", [("visual", "#F05442")]),
    ]

    for col, (st_name, d_title, d_sub, hi) in enumerate(demos):
        x = start_x + col * (card_w + gap_x)
        y = row3_y

        rounded_rect(ctx, x, y, card_w, row3_h, 18)
        ctx.set_source_rgba(0.04, 0.10, 0.18, 0.92)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.96, 0.76, 0.26, 0.28) if col == 2 else ctx.set_source_rgba(0.28, 0.76, 0.96, 0.26)
        ctx.set_line_width(1.8)
        ctx.stroke()

        draw_ft_text(ctx, d_title, x + 24, y + 40, size=21, weight=800, color_hex="#38D9FF" if col == 1 else "#F5C242")
        draw_ft_text(ctx, d_sub, x + 24, y + 66, size=15.5, weight=600, color_hex="#B5CEE3")

        bcx = x + (card_w * 0.36 if col == 2 else card_w * 0.5)
        bcy = y + 258
        paths = [("prefrontal", "amygdala"), ("amygdala", "visual")] if col == 1 else (
            [("frontal", "visual", "#F5B841")] if col == 2 else None
        )
        draw_canonical_brain(
            ctx,
            cx=bcx,
            cy=bcy,
            scale=0.82 if col == 2 else 0.86,
            view="lateral",
            style=st_name,
            highlight_regions=hi,
            neural_paths=paths,
            t=0.42,
        )

        if col == 0:
            draw_badge_label(ctx, x + card_w - 22, y + 96, "LOBE MAP", dot_hex="#6DC6C9", bg_hex="#10273B", text_hex="#EBF6FA")
        elif col == 1:
            draw_badge_label(ctx, x + card_w - 22, y + 96, "30FPS PULSE", dot_hex="#38D9FF", bg_hex="#081E30", text_hex="#EBF6FA")
        elif col == 2:
            vx, vy = get_brain_region_anchor("lateral", "visual", bcx, bcy, scale=0.82)
            # Clean frosted callout box matching typography_engine.draw_callout_note aesthetics
            bx_c, by_c, bw_c, bh_c = x + 402, y + 178, 304, 86
            ex_c, ey_c = bx_c, by_c + bh_c * 0.5
            col_c = hex_rgb("#F5B841")
            ctx.save()
            ctx.set_source_rgba(*col_c, 0.92)
            ctx.set_line_width(2.2)
            ctx.arc(vx, vy, 8.5, 0, math.tau); ctx.stroke()
            ctx.arc(vx, vy, 3.2, 0, math.tau); ctx.fill()
            ctx.move_to(vx + 9.0, vy)
            ctx.line_to(vx + (ex_c - vx) * 0.45, ey_c)
            ctx.line_to(ex_c, ey_c)
            ctx.stroke()
            rounded_rect(ctx, bx_c + 4, by_c + 6, bw_c, bh_c, 14.0)
            ctx.set_source_rgba(0, 0, 0, 0.36); ctx.fill()
            rounded_rect(ctx, bx_c, by_c, bw_c, bh_c, 14.0)
            ctx.set_source_rgba(0.07, 0.11, 0.17, 0.85); ctx.fill_preserve()
            ctx.set_source_rgba(*col_c, 0.72); ctx.set_line_width(1.8); ctx.stroke()
            rounded_rect(ctx, bx_c + 9, by_c + 12, 5, bh_c - 24, 2.5)
            ctx.set_source_rgba(*col_c, 0.95); ctx.fill()
            ctx.restore()
            draw_ft_text(ctx, "Mù vận nhãn (Saccadic)", bx_c + 24, by_c + 38, size=20, weight=800, color_hex="#F5B841")
            draw_ft_text(ctx, "Tạm giảm độ nhạy thị giác", bx_c + 24, by_c + 66, size=16.5, weight=600, color_hex="#F2F6FA")

    # Subtle film grade for zero gradient banding
    premul = surface_to_premul_rgba_f32(surf)
    rgb = np.clip(premul[:, :, :3], 0.0, 1.0)
    graded = apply_film_grade(rgb, vignette_strength=0.14, grain_sigma=0.004, seed=42)
    u8 = np.clip(graded * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(out_path, optimize=True)
    return out_path


if __name__ == "__main__":
    out = render_brain_reference_sheet()
    print(f"Generated canonical brain reference sheet: {out}")
