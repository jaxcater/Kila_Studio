"""
Official Reference Benchmark Scene Presets for `Edit-2d-animation`.

Wraps our 3 approved 1920x1080 procedural benchmark scenes (City Twilight,
Morning Mist Forest, Golden-Hour Living Room Interior) so any 30fps documentary
video script can either:
  - Load a cached pre-rendered 1920x1080 `cairo.ImageSurface` plate in ~1.5s once
    per shot and animate camera zoom/pan + canonical characters + live motes/beams at 30fps, OR
  - Study and extend the exact multi-pass architecture to craft custom historical,
    scientific, urban, wilderness, or architectural interior worlds at the same visual bar.
"""

import os
import sys

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import numpy as np
from PIL import Image
import cairo

from environment_engine import (
    W, H,
    rgba_f32_to_cairo_surface,
)

_ENV_REF_DIR = os.path.abspath(os.path.join(_THIS_DIR, "..", "references", "environments"))


def load_environment_plate_surface(path_or_preset: str):
    """
    Load a pre-rendered environment plate (either a preset key: 'city', 'forest', 'interior',
    or any custom PNG path) into a cached `cairo.ImageSurface` ready for 30fps blitting.
    """
    presets = {
        "city": os.path.join(_ENV_REF_DIR, "env_city_twilight.png"),
        "forest": os.path.join(_ENV_REF_DIR, "env_forest_morning.png"),
        "interior": os.path.join(_ENV_REF_DIR, "env_interior_golden_hour.png"),
        "observatory": os.path.join(_ENV_REF_DIR, "env_video_frame_observatory.png"),
        "inside_body": os.path.join(_ENV_REF_DIR, "env_video_frame_inside_body.png"),
        "psychology_mirror": os.path.join(_ENV_REF_DIR, "env_video_frame_psychology_mirror.png"),
        "sleep_paralysis": os.path.join(_ENV_REF_DIR, "env_video_frame_sleep_paralysis.png"),
    }
    path = presets.get(path_or_preset.lower(), path_or_preset)
    abs_path = os.path.abspath(path)
    img = Image.open(abs_path).convert("RGB")
    if img.size != (W, H):
        img = img.resize((W, H), Image.Resampling.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    surf, _buf = rgba_f32_to_cairo_surface(arr, cache_key=f"plate::{abs_path}")
    return surf


def draw_camera_plate(
    ctx: cairo.Context,
    plate_surf: cairo.ImageSurface,
    zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
    focus_x: float = W * 0.5,
    focus_y: float = H * 0.5,
    alpha: float = 1.0,
):
    """Blit a cached 1920x1080 environment plate smoothly with virtual camera zoom & pan."""
    z = max(1.0, float(zoom))
    ctx.save()
    ctx.translate(focus_x + pan_x, focus_y + pan_y)
    ctx.scale(z, z)
    ctx.translate(-focus_x, -focus_y)
    ctx.set_source_surface(plate_surf, 0, 0)
    if alpha < 0.999:
        ctx.paint_with_alpha(alpha)
    else:
        ctx.paint()
    ctx.restore()


def draw_tracking_background(
    ctx: cairo.Context,
    plate_surf: cairo.ImageSurface,
    scroll_x: float,
    zoom: float = 1.0,
    pan_y: float = 0.0,
    alpha: float = 1.0,
):
    """
    Seamless mirror-tiled horizontal background/ground scrolling for Focus/Tracking-Camera
    locomotion shots (where the character stays anchored in frame while the ground & scenery
    scroll continuously in the OPPOSITE direction of movement).
    Alternates normal and horizontally mirrored 1920x1080 tiles so scrolling infinitely
    left or right NEVER reveals hard seams or blank black edges.
    """
    pw = max(1, plate_surf.get_width())
    z = max(1.0, float(zoom))
    focus_x, focus_y = W * 0.5, H * 0.5

    ctx.save()
    ctx.translate(focus_x, focus_y + pan_y)
    ctx.scale(z, z)
    ctx.translate(-focus_x, -focus_y)

    # Compute first visible tile index so the viewport [0, W] is always 100% covered
    base_tile = int(-scroll_x // pw) - 1
    for tile_idx in range(base_tile, base_tile + 4):
        tile_x = tile_idx * pw + scroll_x
        if tile_x > W + 4 or tile_x + pw < -4:
            continue
        ctx.save()
        if tile_idx % 2 == 0:
            ctx.translate(tile_x, 0.0)
        else:
            # Mirror horizontally so adjacent tile edges join seamlessly with zero pop
            ctx.translate(tile_x + pw, 0.0)
            ctx.scale(-1.0, 1.0)
        ctx.set_source_surface(plate_surf, 0, 0)
        if alpha < 0.999:
            ctx.paint_with_alpha(alpha)
        else:
            ctx.paint()
        ctx.restore()

    ctx.restore()
