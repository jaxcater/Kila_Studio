"""
High-Retention Pacing, Intentional Camera Choreography, Velocity-Matched Transitions,
and Progressive Visual-Beat Staging Engine for `Edit-2d-animation` (`KÌ LẠ`).

Core criterion: "MỘT VIDEO HAY LÀ MỘT VIDEO KHÔNG ĐỂ MẮT NGƯỜI XEM NGHỈ"
  - Preserves 100% of KÌ LẠ's canonical character rig, multi-pass environments,
    brain engine, Nunito typography, Pure Waves BGM, and Fade-In/Out standards.
  - Upgrades ONLY rhythm, camera intent, transition velocity, and sub-beat reveals.
"""

import math
import cairo
import numpy as np
from PIL import Image, ImageFilter

from environment_engine import W, H, hex_rgb, clamp, lerp, rounded_rect
from typography_engine import draw_ft_text, measure_ft_text, draw_badge_label


# ---------------------------------------------------------------------------
# 1. Intentional Motion Curves, Analytic Springs & 3-Property Entrances/Exits
# ---------------------------------------------------------------------------

SPRING_PRESETS = {
    "smooth": (150.0, 22.0, 1.0),
    "snappy": (240.0, 22.0, 1.0),
    "bouncy": (260.0, 15.0, 1.0),
}


def spring_value(
    dt: float,
    stiffness: float = 240.0,
    damping: float = 22.0,
    mass: float = 1.0,
) -> float:
    """Deterministic closed-form damped harmonic oscillator response (0.0 -> 1.0)."""
    if dt <= 0.0:
        return 0.0
    if dt >= 2.5:
        return 1.0
    m = max(0.05, float(mass))
    k = max(1.0, float(stiffness))
    c = max(0.1, float(damping))
    omega0 = math.sqrt(k / m)
    zeta = c / (2.0 * math.sqrt(k * m))
    t = float(dt)

    if zeta < 0.999:
        omega_d = omega0 * math.sqrt(1.0 - zeta * zeta)
        env = math.exp(-zeta * omega0 * t)
        val = 1.0 - env * (math.cos(omega_d * t) + (zeta * omega0 / omega_d) * math.sin(omega_d * t))
    elif zeta > 1.001:
        sq = math.sqrt(zeta * zeta - 1.0)
        r1 = -omega0 * (zeta - sq)
        r2 = -omega0 * (zeta + sq)
        c2 = r1 / (r1 - r2)
        c1 = 1.0 - c2
        val = 1.0 - (c1 * math.exp(r1 * t) + c2 * math.exp(r2 * t))
    else:
        env = math.exp(-omega0 * t)
        val = 1.0 - env * (1.0 + omega0 * t)
    return float(val)


def entrance_3prop(
    lt: float,
    start_t: float = 0.0,
    rise_px: float = 34.0,
    scale_from: float = 0.92,
    preset: str = "snappy",
) -> dict:
    """3-property spring entrance (opacity + translateY + scale) — bans lone opacity fades."""
    dt = float(lt) - float(start_t)
    if dt <= 0.0:
        return {"alpha": 0.0, "dy": float(rise_px), "scale": float(scale_from)}
    k, c, m = SPRING_PRESETS.get(preset, SPRING_PRESETS["snappy"])
    sp = spring_value(dt, stiffness=k, damping=c, mass=m)
    return {
        "alpha": clamp(sp),
        "dy": (1.0 - sp) * float(rise_px),
        "scale": lerp(float(scale_from), 1.0, sp),
    }


def exit_fast(
    lt: float,
    dur: float,
    exit_dur: float = 0.24,
    move_px: float = -18.0,
    scale_to: float = 0.96,
) -> dict:
    """Snappy exit curve faster than entrance (~0.24s power4.in acceleration out)."""
    dur = max(0.05, float(dur))
    ed = max(0.05, min(dur * 0.45, float(exit_dur)))
    t_start = dur - ed
    if lt <= t_start:
        return {"alpha": 1.0, "dy": 0.0, "scale": 1.0}
    u = clamp((lt - t_start) / ed) ** 4
    return {
        "alpha": clamp(1.0 - u),
        "dy": float(move_px) * u,
        "scale": lerp(1.0, float(scale_to), u),
    }


def apply_3prop_transform(ctx: cairo.Context, cx: float, cy: float, props: dict):
    """Apply `dy` + `scale` around `(cx, cy)` onto `ctx` (call inside `ctx.save()` / `ctx.restore()`)."""
    dy = float(props.get("dy", 0.0))
    sc = max(0.05, float(props.get("scale", 1.0)))
    ctx.translate(cx, cy + dy)
    ctx.scale(sc, sc)
    ctx.translate(-cx, -cy)


def sfx_lead_time(visual_hit_sec: float, lead_frames: float = 2.5, fps: float = 30.0) -> float:
    """Place entrance/transition SFX 2-3 frames (~83ms @ 30fps) BEFORE visual landing for tight audio sync."""
    return max(0.0, float(visual_hit_sec) - float(lead_frames) / max(1.0, float(fps)))

def ease_out_cubic(p: float) -> float:
    p = clamp(p)
    return 1.0 - (1.0 - p) ** 3


def ease_in_power4(p: float) -> float:
    p = clamp(p)
    return p ** 4


def ease_out_power4(p: float) -> float:
    p = clamp(p)
    return 1.0 - (1.0 - p) ** 4


def ease_out_expo(p: float) -> float:
    p = clamp(p)
    if p >= 1.0:
        return 1.0
    if p <= 0.0:
        return 0.0
    return 1.0 - (2.0 ** (-10.0 * p))


def ease_out_back(p: float, overshoot: float = 1.55) -> float:
    p = clamp(p)
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    c3 = overshoot + 1.0
    t = p - 1.0
    return 1.0 + c3 * (t ** 3) + overshoot * (t ** 2)


def nudge_curve(p: float) -> float:
    """
    Slow-Fast-Slow 3-phase group reposition curve (10% / 65% / 25% distance over 20% / 18% / 62% time).
    Eliminates robotic linear moves and hard power4.inOut smacks.
    """
    p = clamp(p)
    if p <= 0.20:
        u = p / 0.20
        return 0.10 * (u ** 3)
    if p <= 0.38:
        u = (p - 0.20) / 0.18
        return 0.10 + 0.65 * u
    u = (p - 0.38) / 0.62
    return 0.75 + 0.25 * (1.0 - (1.0 - u) ** 4)


# ---------------------------------------------------------------------------
# 2. Intentional Camera Choreography (Returns kwargs for `draw_camera_plate`)
# ---------------------------------------------------------------------------

def cam_punch_in(
    lt: float,
    dur: float,
    z0: float = 1.0,
    z1: float = 1.18,
    punch_sec: float = 0.55,
    drift: float = 0.04,
    focus_x: float = W * 0.5,
    focus_y: float = H * 0.5,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> dict:
    """Snappy power4.out push-in followed by subtle live micro-drift so the frame never freezes."""
    dur = max(0.05, float(dur))
    punch_sec = max(0.08, min(dur, float(punch_sec)))
    u = ease_out_power4(lt / punch_sec)
    tail_p = clamp((lt - punch_sec) / max(0.05, dur - punch_sec)) if dur > punch_sec else 0.0
    z = max(1.0, lerp(z0, z1, u) + drift * tail_p)
    return {
        "zoom": z,
        "pan_x": pan_x * u,
        "pan_y": pan_y * u,
        "focus_x": focus_x,
        "focus_y": focus_y,
    }


def cam_punch_out(
    lt: float,
    dur: float,
    z0: float = 1.24,
    z1: float = 1.02,
    punch_sec: float = 0.60,
    drift: float = -0.02,
    focus_x: float = W * 0.5,
    focus_y: float = H * 0.5,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> dict:
    """Start tight on subject/prop and pull back cleanly to reveal wider room/context."""
    dur = max(0.05, float(dur))
    punch_sec = max(0.08, min(dur, float(punch_sec)))
    u = ease_out_power4(lt / punch_sec)
    tail_p = clamp((lt - punch_sec) / max(0.05, dur - punch_sec)) if dur > punch_sec else 0.0
    z = max(1.0, lerp(z0, z1, u) + drift * tail_p)
    return {
        "zoom": z,
        "pan_x": pan_x * (1.0 - u),
        "pan_y": pan_y * (1.0 - u),
        "focus_x": focus_x,
        "focus_y": focus_y,
    }


def cam_reframe_jump(lt: float, keyframes: list) -> dict:
    """
    Switch smoothly between multiple framing beats inside a single shot (e.g. Wide -> Medium -> Tight).
    Each entry in `keyframes` can be:
      - dict with keys: start_t, zoom, pan_x, pan_y, focus_x, focus_y, transition_sec
      - tuple: (start_t, zoom, pan_x, pan_y, focus_x, focus_y[, transition_sec])
    """
    if not keyframes:
        return {"zoom": 1.0, "pan_x": 0.0, "pan_y": 0.0, "focus_x": W * 0.5, "focus_y": H * 0.5}

    norm = []
    for kf in keyframes:
        if isinstance(kf, dict):
            norm.append({
                "t": float(kf.get("start_t", 0.0)),
                "z": max(1.0, float(kf.get("zoom", 1.0))),
                "px": float(kf.get("pan_x", 0.0)),
                "py": float(kf.get("pan_y", 0.0)),
                "fx": float(kf.get("focus_x", W * 0.5)),
                "fy": float(kf.get("focus_y", H * 0.5)),
                "tr": max(0.05, float(kf.get("transition_sec", 0.34))),
            })
        else:
            t_v = float(kf[0])
            z_v = max(1.0, float(kf[1]))
            px_v = float(kf[2]) if len(kf) > 2 else 0.0
            py_v = float(kf[3]) if len(kf) > 3 else 0.0
            fx_v = float(kf[4]) if len(kf) > 4 else W * 0.5
            fy_v = float(kf[5]) if len(kf) > 5 else H * 0.5
            tr_v = max(0.05, float(kf[6])) if len(kf) > 6 else 0.34
            norm.append({"t": t_v, "z": z_v, "px": px_v, "py": py_v, "fx": fx_v, "fy": fy_v, "tr": tr_v})

    norm.sort(key=lambda item: item["t"])
    active_idx = 0
    for idx, item in enumerate(norm):
        if lt >= item["t"]:
            active_idx = idx
        else:
            break

    cur = norm[active_idx]
    if active_idx == 0:
        return {
            "zoom": cur["z"],
            "pan_x": cur["px"],
            "pan_y": cur["py"],
            "focus_x": cur["fx"],
            "focus_y": cur["fy"],
        }

    prev = norm[active_idx - 1]
    u = ease_out_power4((lt - cur["t"]) / cur["tr"])
    return {
        "zoom": max(1.0, lerp(prev["z"], cur["z"], u)),
        "pan_x": lerp(prev["px"], cur["px"], u),
        "pan_y": lerp(prev["py"], cur["py"], u),
        "focus_x": lerp(prev["fx"], cur["fx"], u),
        "focus_y": lerp(prev["fy"], cur["fy"], u),
    }


def cam_hold_and_surge(
    lt: float,
    dur: float,
    hold_t: float,
    z0: float = 1.02,
    z_surge: float = 1.24,
    surge_sec: float = 0.42,
    focus_x: float = W * 0.5,
    focus_y: float = H * 0.5,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> dict:
    """Stillness-before-climax: calm tension build up to `hold_t`, then rapid expo surge on the reveal."""
    dur = max(0.05, float(dur))
    hold_t = clamp(hold_t, 0.05, max(0.06, dur - 0.05))
    if lt < hold_t:
        u = clamp(lt / hold_t)
        return {
            "zoom": max(1.0, z0 + 0.015 * u),
            "pan_x": pan_x * 0.15 * u,
            "pan_y": pan_y * 0.15 * u,
            "focus_x": focus_x,
            "focus_y": focus_y,
        }
    su = ease_out_expo((lt - hold_t) / max(0.08, surge_sec))
    return {
        "zoom": max(1.0, lerp(z0 + 0.015, z_surge, su)),
        "pan_x": lerp(pan_x * 0.15, pan_x, su),
        "pan_y": lerp(pan_y * 0.15, pan_y, su),
        "focus_x": focus_x,
        "focus_y": focus_y,
    }


def cam_push_pull_wave(
    lt: float,
    dur: float,
    z_base: float = 1.06,
    z_amp: float = 0.055,
    pan_amp: float = 22.0,
    focus_x: float = W * 0.5,
    focus_y: float = H * 0.5,
) -> dict:
    """Smooth continuous breathing camera arc with visible lateral motion."""
    p = clamp(lt / max(0.05, dur))
    z = max(1.0, z_base + z_amp * math.sin(p * math.pi))
    px = pan_amp * math.sin(p * math.pi * 1.5 - 0.35)
    py = (pan_amp * 0.35) * math.cos(p * math.pi)
    return {
        "zoom": z,
        "pan_x": px,
        "pan_y": py,
        "focus_x": focus_x,
        "focus_y": focus_y,
    }


def cam_impact_micro_shake(
    lt: float,
    hit_t: float,
    shake_dur: float = 0.22,
    amp_px: float = 7.0,
) -> tuple:
    """Damped camera impact jitter triggered at `hit_t` (returns `(dx, dy)` pixel offset)."""
    dt = lt - hit_t
    if dt < 0.0 or dt > shake_dur:
        return (0.0, 0.0)
    decay = (1.0 - dt / max(0.02, shake_dur)) ** 2
    dx = amp_px * decay * math.sin(dt * 95.0)
    dy = (amp_px * 0.72) * decay * math.cos(dt * 124.0)
    return (dx, dy)


# ---------------------------------------------------------------------------
# 3. Velocity-Matched Shot Transitions (Cut-the-Curve / Z-Sign Discipline)
# ---------------------------------------------------------------------------

_BLUR_HALF_SURFACES = {}


def _get_half_blur_surface(slot: str, hw: int, hh: int):
    key = (slot, hw, hh)
    entry = _BLUR_HALF_SURFACES.get(key)
    if entry is None:
        buf = np.empty((hh, hw, 4), dtype=np.uint8)
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, hw, hh, hw * 4)
        entry = (surf, buf)
        _BLUR_HALF_SURFACES[key] = entry
    return entry


def _directional_blur_surface(
    surf: cairo.ImageSurface,
    radius_px: float,
    axis: str = "x",
    slot: str = "dir",
) -> cairo.ImageSurface:
    """Fast 2x-downsampled 2-pass cumulative-sum directional motion blur in premultiplied BGRA."""
    if radius_px < 1.2:
        return surf
    surf.flush()
    sw, sh = surf.get_width(), surf.get_height()
    arr = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((sh, sw, 4))
    half = np.ascontiguousarray(arr[::2, ::2, :])
    hh, hw, _ = half.shape
    k = max(1, min(28, int(round(radius_px * 0.45))))

    def _box_1d(img: np.ndarray, ax: int) -> np.ndarray:
        if ax == 1:
            pad = np.pad(img.astype(np.int32), ((0, 0), (k, k + 1), (0, 0)), mode="edge")
            cs = np.cumsum(pad, axis=1)
            out = (cs[:, 2 * k + 1 :, :] - cs[:, :hw, :]) // (2 * k + 1)
        else:
            pad = np.pad(img.astype(np.int32), ((k, k + 1), (0, 0), (0, 0)), mode="edge")
            cs = np.cumsum(pad, axis=0)
            out = (cs[2 * k + 1 :, :, :] - cs[:hh, :, :]) // (2 * k + 1)
        return np.clip(out, 0, 255).astype(np.uint8)

    ax_idx = 0 if axis == "y" else 1
    blurred = _box_1d(_box_1d(half, ax_idx), ax_idx)
    out_surf, out_buf = _get_half_blur_surface(slot, hw, hh)
    np.copyto(out_buf, blurred)
    out_surf.mark_dirty()
    return out_surf


def _radial_peak_blur_surface(
    surf: cairo.ImageSurface,
    radius_px: float,
    slot: str = "peak",
) -> cairo.ImageSurface:
    """Fast 2x-downsampled Gaussian peak blur for zoom_through / inverse_zoom_land seams."""
    if radius_px < 1.0:
        return surf
    surf.flush()
    sw, sh = surf.get_width(), surf.get_height()
    arr = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((sh, sw, 4))
    half = np.ascontiguousarray(arr[::2, ::2, :])
    hh, hw, _ = half.shape
    pil_im = Image.frombuffer("RGBA", (hw, hh), half, "raw", "RGBA", 0, 1)
    pil_blur = pil_im.filter(ImageFilter.GaussianBlur(radius=float(radius_px) * 0.5))
    out_surf, out_buf = _get_half_blur_surface(slot, hw, hh)
    np.copyto(out_buf, np.asarray(pil_blur, dtype=np.uint8))
    out_surf.mark_dirty()
    return out_surf


def _paint_transformed_surface(
    ctx: cairo.Context,
    surf: cairo.ImageSurface,
    tx: float = 0.0,
    ty: float = 0.0,
    scale: float = 1.0,
    alpha: float = 1.0,
):
    if alpha <= 0.002:
        return
    sw_s = max(1, surf.get_width())
    sh_s = max(1, surf.get_height())
    ctx.save()
    ctx.translate(W * 0.5 + tx, H * 0.5 + ty)
    ctx.scale(scale * (W / float(sw_s)), scale * (H / float(sh_s)))
    ctx.translate(-sw_s * 0.5, -sh_s * 0.5)
    ctx.set_source_surface(surf, 0.0, 0.0)
    if alpha >= 0.998:
        ctx.paint()
    else:
        ctx.paint_with_alpha(clamp(alpha))
    ctx.restore()


def render_shot_transition(
    ctx: cairo.Context,
    surf_prev: cairo.ImageSurface,
    surf_curr: cairo.ImageSurface,
    progress: float,
    kind: str = "whip_slide",
    direction: str = "left",
    stage_ground_hex: str = "#0B1118",
    motion_blur: bool = True,
):
    """
    Composite a velocity-matched seam between `surf_prev` and `surf_curr`.
    `progress` runs 0.0 -> 1.0 across the seam window; the swap lands at 0.5 mid-motion.
    When `motion_blur=True`, applies real directional blur (`whip_slide`) or peak optical blur
    (`zoom_through` / `inverse_zoom_land`) proportional to instantaneous velocity.
    """
    p = clamp(progress)
    k = (kind or "whip_slide").lower()
    d = (direction or "left").lower()

    # Opaque stage ground prevents white flash during mid-motion fade windows
    ctx.save()
    ctx.set_source_rgb(*hex_rgb(stage_ground_hex))
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    ctx.restore()

    if k == "whip_slide":
        # Partial travel (~12% frame = 230px), mirrored power4.in exit / power4.out entry
        travel = 230.0
        axis_x, axis_y = 0.0, 0.0
        blur_axis = "y" if d in ("up", "down") else "x"
        if d == "left":
            axis_x = -travel
        elif d == "right":
            axis_x = travel
        elif d == "up":
            axis_y = -150.0
        elif d == "down":
            axis_y = 150.0

        if p < 0.5:
            u = p / 0.5  # 0 -> 1
            pos = ease_in_power4(u)
            fade_u = clamp(u / 0.85)
            alpha = 1.0 - (fade_u ** 2) * 0.85
            src = _directional_blur_surface(surf_prev, 16.0 * (u ** 3), axis=blur_axis, slot="dir_prev") if motion_blur else surf_prev
            _paint_transformed_surface(ctx, src, tx=axis_x * pos, ty=axis_y * pos, alpha=alpha)
        else:
            u = (p - 0.5) / 0.5  # 0 -> 1
            pos = 1.0 - ease_out_power4(u)  # 1 -> 0
            alpha = lerp(0.35, 1.0, ease_out_cubic(u))
            src = _directional_blur_surface(surf_curr, 16.0 * ((1.0 - u) ** 3), axis=blur_axis, slot="dir_curr") if motion_blur else surf_curr
            _paint_transformed_surface(ctx, src, tx=-axis_x * pos, ty=-axis_y * pos, alpha=alpha)

    elif k == "zoom_through":
        # Push forward (d(scale)/dt > 0 on BOTH sides of cut) + matched peak blur
        if p < 0.5:
            u = p / 0.5
            sc = lerp(1.0, 1.22, u ** 3)
            alpha = lerp(1.0, 0.18, u)
            src = _radial_peak_blur_surface(surf_prev, 10.0 * u, slot="peak_prev") if motion_blur else surf_prev
            _paint_transformed_surface(ctx, src, scale=sc, alpha=alpha)
        else:
            u = (p - 0.5) / 0.5
            sc = lerp(0.78, 1.0, ease_out_expo(u))
            alpha = lerp(0.18, 1.0, ease_out_expo(u))
            src = _radial_peak_blur_surface(surf_curr, 10.0 * (1.0 - ease_out_cubic(u)), slot="peak_curr") if motion_blur else surf_curr
            _paint_transformed_surface(ctx, src, scale=sc, alpha=alpha)

    elif k == "inverse_zoom_land":
        # Pull back / Arrival (d(scale)/dt < 0 on BOTH sides of cut) + matched peak blur
        if p < 0.5:
            u = p / 0.5
            sc = lerp(1.0, 0.80, u ** 3)
            alpha = lerp(1.0, 0.18, u)
            src = _radial_peak_blur_surface(surf_prev, 10.0 * u, slot="peak_prev") if motion_blur else surf_prev
            _paint_transformed_surface(ctx, src, scale=sc, alpha=alpha)
        else:
            u = (p - 0.5) / 0.5
            sc = lerp(1.24, 1.0, ease_out_expo(u))
            alpha = lerp(0.18, 1.0, ease_out_expo(u))
            src = _radial_peak_blur_surface(surf_curr, 10.0 * (1.0 - ease_out_cubic(u)), slot="peak_curr") if motion_blur else surf_curr
            _paint_transformed_surface(ctx, src, scale=sc, alpha=alpha)

    elif k == "hard_punch":
        if p < 0.5:
            _paint_transformed_surface(ctx, surf_prev, scale=1.0, alpha=1.0)
        else:
            u = (p - 0.5) / 0.5
            sc = lerp(1.08, 1.0, ease_out_power4(u))
            _paint_transformed_surface(ctx, surf_curr, scale=sc, alpha=1.0)

    elif k == "split_wipe":
        u = ease_out_power4(p)
        _paint_transformed_surface(ctx, surf_prev, tx=-40.0 * u, alpha=1.0)
        split_x = W * (1.0 - u) if d == "left" else W * u
        ctx.save()
        if d == "left":
            ctx.rectangle(split_x, 0, W - split_x, H)
        else:
            ctx.rectangle(0, 0, split_x, H)
        ctx.clip()
        _paint_transformed_surface(ctx, surf_curr, tx=0.0, alpha=1.0)
        ctx.restore()
        # Crisp leading accent edge
        ctx.save()
        ctx.set_source_rgba(0.96, 0.72, 0.25, 0.75 * (1.0 - abs(2.0 * p - 1.0)))
        ctx.set_line_width(4.0)
        ctx.move_to(split_x, 0)
        ctx.line_to(split_x, H)
        ctx.stroke()
        ctx.restore()

    else:
        _paint_transformed_surface(ctx, surf_prev if p < 0.5 else surf_curr, alpha=1.0)


_SCRATCH_SURFACES = None


def _get_scratch_surfaces():
    global _SCRATCH_SURFACES
    if _SCRATCH_SURFACES is None:
        s1 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        s2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        _SCRATCH_SURFACES = (s1, cairo.Context(s1), s2, cairo.Context(s2))
    return _SCRATCH_SURFACES


def _parse_shot_entry(entry):
    if isinstance(entry, dict):
        t0 = float(entry["start"])
        t1 = float(entry["end"])
        name = entry["name"]
        cap = entry.get("caption", [])
    else:
        t0 = float(entry[0])
        t1 = float(entry[1])
        name = entry[2]
        cap = entry[3] if len(entry) > 3 else []
    return t0, t1, name, cap


def render_with_transitions(
    ctx: cairo.Context,
    shots: list,
    render_shot_fn,
    t: float,
    t_voice: float,
    trans_dur: float = 0.28,
    default_kind: str = "whip_slide",
    default_dir: str = "left",
    transition_map: dict = None,
    scratch_surfaces=None,
    motion_blur: bool = True,
) -> tuple:
    """
    Drop-in shot + velocity-matched transition orchestrator for `render_frame_into`.
    Returns `(idx, t0, t1, name, cap_tokens, lt, dur)` for downstream subtitle rendering.
    """
    n = len(shots)
    if n == 0:
        return 0, 0.0, 1.0, "", [], 0.0, 1.0

    # Before voice starts (during Fade-In), render shot 0 cleanly
    if t_voice < 0.0:
        t0, t1, name, cap = _parse_shot_entry(shots[0])
        dur = max(0.05, t1 - t0)
        ctx.save()
        render_shot_fn(ctx, name, t=t, lt=0.0, dur=dur)
        ctx.restore()
        return 0, t0, t1, name, [], 0.0, dur

    # Locate active shot index
    idx = n - 1
    for i, raw in enumerate(shots):
        t0_i, t1_i, _, _ = _parse_shot_entry(raw)
        if t_voice < t1_i:
            idx = i
            break

    t0, t1, name, cap = _parse_shot_entry(shots[idx])
    dur = max(0.05, t1 - t0)
    lt = clamp(t_voice - t0, 0.0, dur)

    half_tr = max(0.0, float(trans_dur) * 0.5)
    if half_tr <= 0.01 or "outro" in name.lower():
        ctx.save()
        render_shot_fn(ctx, name, t=t, lt=lt, dur=dur)
        ctx.restore()
        return idx, t0, t1, name, cap, lt, dur

    # Check if we are in the exit half of current shot transitioning into `idx + 1`,
    # OR the entry half of current shot coming from `idx - 1`.
    seam_pair = None
    if idx < n - 1 and (t1 - t_voice) <= half_tr and dur > trans_dur:
        _, t1_next, next_name, _ = _parse_shot_entry(shots[idx + 1])
        if "outro" not in next_name.lower():
            progress = 0.5 * (1.0 - (t1 - t_voice) / half_tr)  # 0.0 -> 0.5
            seam_pair = (idx, idx + 1, progress, next_name)
    elif idx > 0 and (t_voice - t0) <= half_tr and dur > trans_dur:
        progress = 0.5 + 0.5 * ((t_voice - t0) / half_tr)  # 0.5 -> 1.0
        seam_pair = (idx - 1, idx, progress, name)

    if seam_pair is None:
        ctx.save()
        render_shot_fn(ctx, name, t=t, lt=lt, dur=dur)
        ctx.restore()
        return idx, t0, t1, name, cap, lt, dur

    prev_idx, curr_idx, progress, key_name = seam_pair
    p_t0, p_t1, p_name, _ = _parse_shot_entry(shots[prev_idx])
    c_t0, c_t1, c_name, _ = _parse_shot_entry(shots[curr_idx])
    p_dur = max(0.05, p_t1 - p_t0)
    c_dur = max(0.05, c_t1 - c_t0)
    p_lt = clamp(t_voice - p_t0, 0.0, p_dur)
    c_lt = clamp(t_voice - c_t0, 0.0, c_dur)

    spec = (transition_map or {}).get(key_name) or (transition_map or {}).get(curr_idx)
    if isinstance(spec, (tuple, list)):
        kind = spec[0]
        direction = spec[1] if len(spec) > 1 else default_dir
    elif isinstance(spec, str):
        kind, direction = spec, default_dir
    else:
        kind, direction = default_kind, default_dir

    s_prev, ctx_prev, s_curr, ctx_curr = scratch_surfaces or _get_scratch_surfaces()
    need_prev = progress < 0.5 or kind == "split_wipe"
    need_curr = progress >= 0.5 or kind == "split_wipe"

    if need_prev:
        ctx_prev.save()
        ctx_prev.set_source_rgb(0.04, 0.06, 0.09)
        ctx_prev.rectangle(0, 0, W, H)
        ctx_prev.fill()
        render_shot_fn(ctx_prev, p_name, t=t, lt=p_lt, dur=p_dur)
        ctx_prev.restore()
        s_prev.flush()

    if need_curr:
        ctx_curr.save()
        ctx_curr.set_source_rgb(0.04, 0.06, 0.09)
        ctx_curr.rectangle(0, 0, W, H)
        ctx_curr.fill()
        render_shot_fn(ctx_curr, c_name, t=t, lt=c_lt, dur=c_dur)
        ctx_curr.restore()
        s_curr.flush()

    render_shot_transition(
        ctx, s_prev, s_curr, progress=progress, kind=kind, direction=direction, motion_blur=motion_blur,
    )
    return idx, t0, t1, name, cap, lt, dur


# ---------------------------------------------------------------------------
# 4. Progressive Visual-Beat Staging (Zero Static Frame-0 Slide Dumps)
# ---------------------------------------------------------------------------

def beat_progress(lt: float, start_t: float, anim_dur: float = 0.30, ease: str = "back") -> float:
    if lt < start_t:
        return 0.0
    raw = clamp((lt - start_t) / max(0.02, float(anim_dur)))
    if ease == "back":
        return ease_out_back(raw)
    if ease == "expo":
        return ease_out_expo(raw)
    if ease == "power4":
        return ease_out_power4(raw)
    return ease_out_cubic(raw)


def sub_beat_index(lt: float, beat_times: list) -> int:
    """Return index of the currently active sub-beat for `lt`, or -1 before first beat."""
    active = -1
    for i, bt in enumerate(beat_times):
        if lt >= float(bt):
            active = i
        else:
            break
    return active


def stagger_reveal(
    lt: float,
    idx: int,
    start_t: float = 0.08,
    step: float = 0.65,
    anim_dur: float = 0.28,
) -> tuple:
    """Return `(alpha, dy_px, scale)` for progressive item entry so elements never dump at lt=0."""
    t0 = float(start_t) + idx * float(step)
    if lt < t0:
        return (0.0, 22.0, 0.92)
    raw = clamp((lt - t0) / max(0.02, float(anim_dur)))
    e = ease_out_power4(raw)
    sc = lerp(0.92, 1.0, ease_out_back(raw, overshoot=1.35))
    return (e, (1.0 - e) * 22.0, sc)


def animated_counter(
    lt: float,
    target_val: float,
    start_t: float = 0.10,
    anim_dur: float = 0.95,
    start_val: float = 0.0,
) -> float:
    if lt <= start_t:
        return float(start_val)
    e = ease_out_expo(clamp((lt - start_t) / max(0.05, float(anim_dur))))
    return lerp(float(start_val), float(target_val), e)


def animated_bar_fill(
    lt: float,
    target_frac: float,
    start_t: float = 0.10,
    anim_dur: float = 0.55,
) -> float:
    if lt <= start_t:
        return 0.0
    return clamp(target_frac) * ease_out_power4(clamp((lt - start_t) / max(0.05, float(anim_dur))))


def active_item_alpha(lt: float, idx: int, beat_times: list, dim_alpha: float = 0.38) -> float:
    """Highlight the currently spoken item at 1.0 while smoothly dimming past items."""
    if not beat_times:
        return 1.0
    cur = sub_beat_index(lt, beat_times)
    if cur < 0:
        return 0.0
    if idx > cur:
        return 0.0
    if idx == cur:
        return 1.0
    return float(dim_alpha)


def draw_staggered_panel(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    items: list,
    lt: float,
    item_times: list = None,
    step_sec: float = 0.85,
    accent: str = "#F5B841",
    badge: str = "",
    footer: str = "",
    bg_rgba: tuple = (0.08, 0.13, 0.20, 0.92),
    light_mode: bool = False,
    dim_past: bool = True,
    dur: float = None,
):
    """
    Progressive multi-beat documentary panel in bundled `Nunito`:
      - Card lands with 3-property spring physics (opacity + rise + scale) and crisp fast exit if `dur` is set.
      - Each item appears ONLY at its spoken timestamp (`item_times[i]` or `0.25 + i * step_sec`).
      - Active item lights up with accent pill border while completed items subtly dim so eyes track the beat.
    """
    ent = entrance_3prop(lt, start_t=0.0, rise_px=26.0, scale_from=0.94, preset="snappy")
    ex = exit_fast(lt, dur, exit_dur=0.22, move_px=-14.0, scale_to=0.96) if dur else {"alpha": 1.0, "dy": 0.0, "scale": 1.0}
    enter = clamp(ent["alpha"] * ex["alpha"])
    if enter <= 0.01:
        return

    ctx.save()
    apply_3prop_transform(ctx, x + w * 0.5, y + h * 0.5, {
        "dy": ent["dy"] + ex["dy"],
        "scale": ent["scale"] * ex["scale"],
    })

    rounded_rect(ctx, x + 6.0, y + 10.0, w, h, 18.0)
    ctx.set_source_rgba(0.02, 0.04, 0.08, 0.36 * enter)
    ctx.fill()

    bg = (0.96, 0.94, 0.89, 0.97) if light_mode else bg_rgba
    title_col = "#18222E" if light_mode else "#F5F8FC"
    text_col = "#223142" if light_mode else "#E8F0F8"
    foot_col = "#68788A" if light_mode else "#8DA0B5"

    rounded_rect(ctx, x, y, w, h, 18.0)
    ctx.set_source_rgba(bg[0], bg[1], bg[2], bg[3] * enter)
    ctx.fill()

    rounded_rect(ctx, x, y, w, h, 18.0)
    ctx.set_source_rgba(*hex_rgb(accent), 0.85 * enter)
    ctx.set_line_width(2.6)
    ctx.stroke()

    rounded_rect(ctx, x + 12.0, y + 18.0, 6.0, h - 36.0, 3.0)
    ctx.set_source_rgba(*hex_rgb(accent), enter)
    ctx.fill()

    cur_y = y + 36.0
    if badge:
        draw_badge_label(
            ctx, x + 34.0, cur_y + 4.0, badge,
            dot_hex=accent, bg_hex="#1B2836", text_hex="#F7FAFC",
            size=17.0, align="left", alpha=enter,
        )
        cur_y += 46.0

    if title:
        draw_ft_text(
            ctx, title, x=x + 34.0, baseline_y=cur_y + 20.0,
            size=26.0, weight=800, color_hex=title_col, alpha=enter, shadow_alpha=0.0 if light_mode else 0.30,
        )
        cur_y += 48.0

    if items:
        if item_times is None:
            item_times = [0.22 + i * float(step_sec) for i in range(len(items))]
        active_idx = sub_beat_index(lt, item_times)
        avail_h = max(60.0, (y + h - (44.0 if footer else 22.0)) - cur_y)
        row_h = min(68.0, avail_h / max(1, len(items)))
        pill_h = max(40.0, row_h - 12.0)

        for i, item_txt in enumerate(items):
            t_show = float(item_times[i]) if i < len(item_times) else (0.22 + i * step_sec)
            if lt < t_show:
                continue
            u = ease_out_power4(clamp((lt - t_show) / 0.24))
            is_cur = (i == active_idx)
            item_alpha = (1.0 if (is_cur or not dim_past) else 0.45) * u * enter
            dx_in = (1.0 - u) * 26.0
            ry = cur_y + i * row_h

            rounded_rect(ctx, x + 34.0 + dx_in, ry, w - 64.0, pill_h, 12.0)
            if is_cur:
                r_a, g_a, b_a = hex_rgb(accent)
                ctx.set_source_rgba(r_a, g_a, b_a, (0.16 if light_mode else 0.18) * item_alpha)
                ctx.fill()
                rounded_rect(ctx, x + 34.0 + dx_in, ry, w - 64.0, pill_h, 12.0)
                ctx.set_source_rgba(r_a, g_a, b_a, 0.85 * item_alpha)
                ctx.set_line_width(2.0)
                ctx.stroke()
            else:
                ctx.set_source_rgba(0.11, 0.17, 0.24, (0.06 if light_mode else 0.28) * item_alpha)
                ctx.fill()

            dot_col = accent if is_cur else text_col
            ctx.set_source_rgba(*hex_rgb(dot_col), item_alpha)
            ctx.arc(x + 54.0 + dx_in, ry + pill_h * 0.5, 4.5 if is_cur else 3.5, 0, 2 * math.pi)
            ctx.fill()

            draw_ft_text(
                ctx, item_txt, x=x + 70.0 + dx_in, baseline_y=ry + pill_h * 0.5 + 8.0,
                size=21.0, weight=800 if is_cur else 600,
                color_hex=title_col if (is_cur and not light_mode) else text_col,
                alpha=item_alpha, shadow_alpha=0.0,
            )

    if footer:
        draw_ft_text(
            ctx, footer, x=x + 34.0, baseline_y=y + h - 18.0,
            size=16.5, weight=600, color_hex=foot_col, alpha=0.85 * enter, shadow_alpha=0.0,
        )

    ctx.restore()


def draw_escalation_banner(
    ctx: cairo.Context,
    step_label: str,
    title: str,
    lt: float,
    dur: float = 3.5,
    accent_hex: str = "#F5B841",
    current_step: int = None,
    total_steps: int = None,
    y: float = 46.0,
):
    """
    Visible progress/chapter badge in bundled `Nunito` with 3-property spring entrance and crisp fast exit.
    """
    ent = entrance_3prop(lt, start_t=0.0, rise_px=18.0, scale_from=0.92, preset="bouncy")
    ex = exit_fast(lt, dur, exit_dur=0.22, move_px=-12.0, scale_to=0.95) if dur > 0.7 else {"alpha": 1.0, "dy": 0.0, "scale": 1.0}
    alpha = clamp(ent["alpha"] * ex["alpha"])
    if alpha <= 0.01:
        return

    sw, _, _ = measure_ft_text(step_label, 18.0, weight=900)
    tw, _, _ = measure_ft_text(title, 22.0, weight=800)
    dots_w = (total_steps * 16.0 + 10.0) if (total_steps and total_steps > 0) else 0.0
    pill_w = 24.0 + sw + 18.0 + tw + dots_w + 26.0
    pill_h = 52.0
    px = 46.0

    ctx.save()
    apply_3prop_transform(ctx, px + pill_w * 0.5, y + pill_h * 0.5, {
        "dy": ent["dy"] + ex["dy"],
        "scale": ent["scale"] * ex["scale"],
    })
    rounded_rect(ctx, px + 3.0, y + 5.0, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.36 * alpha)
    ctx.fill()

    rounded_rect(ctx, px, y, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(0.07, 0.11, 0.17, 0.90 * alpha)
    ctx.fill()

    rounded_rect(ctx, px, y, pill_w, pill_h, 14.0)
    ctx.set_source_rgba(*hex_rgb(accent_hex), 0.85 * alpha)
    ctx.set_line_width(2.0)
    ctx.stroke()

    # Left step pill
    step_w = sw + 22.0
    rounded_rect(ctx, px + 8.0, y + 8.0, step_w, pill_h - 16.0, 10.0)
    ctx.set_source_rgba(*hex_rgb(accent_hex), alpha)
    ctx.fill()
    draw_ft_text(
        ctx, step_label, x=px + 8.0 + step_w * 0.5, baseline_y=y + 33.0,
        size=18.0, weight=900, color_hex="#101822", align="center", alpha=alpha, shadow_alpha=0.0,
    )

    tx = px + 8.0 + step_w + 14.0
    draw_ft_text(
        ctx, title, x=tx, baseline_y=y + 34.0,
        size=22.0, weight=800, color_hex="#F5F8FC", align="left", alpha=alpha, shadow_alpha=0.0,
    )

    if total_steps and total_steps > 0:
        dx0 = tx + tw + 18.0
        for idx_s in range(1, int(total_steps) + 1):
            cx_d = dx0 + (idx_s - 1) * 16.0
            cy_d = y + pill_h * 0.5
            is_done = current_step is not None and idx_s <= current_step
            if is_done:
                ctx.set_source_rgba(*hex_rgb(accent_hex), alpha)
                ctx.arc(cx_d, cy_d, 4.8 if idx_s == current_step else 3.8, 0, 2 * math.pi)
                ctx.fill()
            else:
                ctx.set_source_rgba(0.65, 0.72, 0.80, 0.35 * alpha)
                ctx.arc(cx_d, cy_d, 3.2, 0, 2 * math.pi)
                ctx.fill()

    ctx.restore()
