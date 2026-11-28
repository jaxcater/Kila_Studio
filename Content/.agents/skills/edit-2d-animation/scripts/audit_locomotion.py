"""
Automated Anti-Treadmill & Locomotion Physics Audit Gate for `Edit-2d-animation`.

Verifies EVERY walking/running/striding shot across 0% -> 98% of its duration (at 0.5s intervals)
plus static anti-pattern checks before rendering a full 1080p MP4:
  1. Static ban on `clamp(...char_dx...)` paired with hardcoded `anim="walk"|"run"|"stride"`,
     `ease_in_out` paired with unscaled `walk`, and `draw_tracking_background` on boxed indoor rooms.
  2. Full-timeline runtime instrumentation of `draw_canonical_character` + `draw_tracking_background`:
     detects treadmill freezing (including late-shot freezing after hitting a manual clamp!),
     wrong-direction moonwalking, and severe foot skating/slipping.

Usage:
  py .agents/skills/edit-2d-animation/scripts/audit_locomotion.py <path/to/render_video.py>
"""

import argparse
import importlib.util
import math
import os
import re
import sys

import cairo


_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

MOVING_ANIMS = {"walk", "run", "stride"}
ENCLOSED_ROOM_PLATE_HINTS = (
    "research_desk", "interior", "bedroom", "study", "observatory",
    "living_room", "salon", "clinic", "sleep_lab", "editing_suite",
)


def _fmt_mmss(sec: float) -> str:
    sec = max(0.0, float(sec))
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}:{s:04.1f}"


def static_source_audit(src_path: str) -> list[str]:
    """Scan render_video.py for banned anti-treadmill & boxed-room-tracking patterns."""
    with open(src_path, encoding="utf-8") as f:
        lines = f.readlines()

    issues: list[str] = []
    # Split source into shot blocks starting at elif/if name == "..."
    blocks: list[tuple[str, int, str]] = []
    cur_name = "<module>"
    cur_start = 1
    cur_buf: list[str] = []
    for idx, line in enumerate(lines, 1):
        m = re.match(r'\s*(?:el)?if\s+name\s*==\s*["\']([^"\']+)["\']\s*:', line)
        if m:
            if cur_buf:
                blocks.append((cur_name, cur_start, "".join(cur_buf)))
            cur_name = m.group(1)
            cur_start = idx
            cur_buf = [line]
        else:
            cur_buf.append(line)
    if cur_buf:
        blocks.append((cur_name, cur_start, "".join(cur_buf)))

    for bname, bline, code in blocks:
        if bname == "<module>":
            continue
        has_clamp_dx = bool(re.search(r'(?:clamp|min|max)\([^)]*char_dx', code))
        has_hardcoded_walk = bool(re.search(r'anim\s*=\s*["\'](?:walk|run|stride)["\']', code))
        if has_clamp_dx and has_hardcoded_walk:
            issues.append(
                f"[STATIC] {bname} (L{bline}): Banned `clamp(...char_dx...)` paired with hardcoded "
                f"`anim=\"walk\"/\"run\"` — freezes character in place after hitting clamp! "
                f"Use `compute_locomotion_motion(..., start_x=..., end_x=..., arrive_anim=...)` and `anim=m[\"anim\"]`."
            )

        has_ease_x = bool(re.search(r'lerp\([^)]*(?:ease_in_out|smoothstep)', code))
        if has_ease_x and has_hardcoded_walk and "compute_locomotion_motion" not in code:
            issues.append(
                f"[STATIC] {bname} (L{bline}): `lerp(..., ease_in_out)` paired with hardcoded "
                f"`anim=\"walk\"/\"run\"` causes foot-slip at start/end. Use `compute_locomotion_motion(..., fit_duration=dur)`."
            )

        if "draw_tracking_background(" in code:
            for hint in ENCLOSED_ROOM_PLATE_HINTS:
                if hint in code.lower():
                    issues.append(
                        f"[STATIC] {bname} (L{bline}): `draw_tracking_background` used with enclosed 1-point room plate "
                        f"(`{hint}`) creates mirrored wall seams! Use `camera_mode=\"world\"` inside enclosed rooms."
                    )
                    break

    return issues


def _load_render_module(src_path: str):
    abs_path = os.path.abspath(src_path)
    build_dir = os.path.dirname(abs_path)
    if build_dir not in sys.path:
        sys.path.insert(0, build_dir)
    spec = importlib.util.spec_from_file_location("_audit_target_rv", abs_path)
    rv = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(rv)
    return rv


def runtime_locomotion_audit(src_path: str) -> tuple[list[str], list[str]]:
    """Instrument render_shot across every locomotion shot from 0% -> 98% duration."""
    rv = _load_render_module(src_path)
    import character_rig
    import env_presets

    with open(src_path, encoding="utf-8") as f:
        src_text = f.read()

    fade_in = float(getattr(rv, "FADE_IN_SEC", 2.5))
    shots = list(getattr(rv, "SHOTS", []))
    if not shots:
        return ["[RUNTIME] Module exposes empty or missing `SHOTS` list."], []

    orig_draw_char = character_rig.draw_canonical_character
    orig_draw_bg = env_presets.draw_tracking_background

    recorded_chars: list[dict] = []
    recorded_bgs: list[float] = []

    def spy_draw_char(ctx, cx, foot_y, **kwargs):
        anim_val = kwargs.get("anim") or kwargs.get("pose") or "idle"
        recorded_chars.append({
            "cx": float(cx),
            "foot_y": float(foot_y),
            "yaw_deg": float(kwargs.get("yaw_deg", 0.0)),
            "scale": float(kwargs.get("scale", 1.0)),
            "anim": str(anim_val).strip().lower(),
            "speed": float(kwargs.get("speed", 1.0)),
            "gender": str(kwargs.get("gender", "male")),
        })
        return orig_draw_char(ctx, cx, foot_y, **kwargs)

    def spy_draw_bg(ctx, plate_surf, scroll_x=0.0, **kwargs):
        recorded_bgs.append(float(scroll_x))
        return orig_draw_bg(ctx, plate_surf, scroll_x=scroll_x, **kwargs)

    # Patch both the origin modules and rv's bound globals
    character_rig.draw_canonical_character = spy_draw_char
    env_presets.draw_tracking_background = spy_draw_bg
    if hasattr(rv, "draw_canonical_character"):
        rv.draw_canonical_character = spy_draw_char
    if hasattr(rv, "draw_tracking_background"):
        rv.draw_tracking_background = spy_draw_bg

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, getattr(rv, "W", 1920), getattr(rv, "H", 1080))
    ctx = cairo.Context(surf)

    # Identify every shot that either references moving anims in source OR draws one at midpoint
    loco_shots = []
    for t0, t1, name, _ in shots:
        dur = max(0.05, float(t1) - float(t0))
        recorded_chars.clear()
        recorded_bgs.clear()
        lt_probe = min(dur * 0.25, max(0.25, dur * 0.5))
        rv.render_shot(ctx, name, t=fade_in + t0 + lt_probe, lt=lt_probe, dur=dur)
        has_moving = any(c["anim"] in MOVING_ANIMS for c in recorded_chars)
        if not has_moving:
            # Also probe 10% just in case character arrives before 25%
            recorded_chars.clear()
            lt_early = dur * 0.08
            rv.render_shot(ctx, name, t=fade_in + t0 + lt_early, lt=lt_early, dur=dur)
            has_moving = any(c["anim"] in MOVING_ANIMS for c in recorded_chars)
        if has_moving:
            loco_shots.append((float(t0), float(t1), name))

    violations: list[str] = []
    summaries: list[str] = []

    for t0, t1, name in loco_shots:
        dur = max(0.05, t1 - t0)
        pts = set()
        cur = 0.20
        while cur <= dur - 0.15:
            pts.add(round(cur, 3))
            cur += 0.50
        for frac in (0.05, 0.15, 0.50, 0.85, 0.96):
            pts.add(round(max(0.05, min(dur - 0.05, dur * frac)), 3))
        sample_lts = sorted(pts)

        snapshots = []
        for lt in sample_lts:
            recorded_chars.clear()
            recorded_bgs.clear()
            rv.render_shot(ctx, name, t=fade_in + t0 + lt, lt=lt, dur=dur)
            snapshots.append((lt, list(recorded_chars), list(recorded_bgs)))

        shot_viols: list[str] = []
        max_moving_chars = max((sum(1 for c in ch if c["anim"] in MOVING_ANIMS) for _, ch, _ in snapshots), default=0)

        for i in range(len(snapshots) - 1):
            lt_a, ch_a, bg_a = snapshots[i]
            lt_b, ch_b, bg_b = snapshots[i + 1]
            dt = lt_b - lt_a
            if dt < 0.20:
                continue

            # Dominant ground scroll delta if tracking background is used
            dx_bg = 0.0
            if bg_a and bg_b and len(bg_a) == len(bg_b):
                bg_deltas = [bg_b[j] - bg_a[j] for j in range(len(bg_a))]
                dx_bg = max(bg_deltas, key=lambda v: abs(v))

            n_match = min(len(ch_a), len(ch_b))
            for k in range(n_match):
                ca, cb = ch_a[k], ch_b[k]
                if ca["anim"] in MOVING_ANIMS and cb["anim"] in MOVING_ANIMS:
                    anim = ca["anim"]
                    s = math.sin(math.radians(ca["yaw_deg"]))
                    if abs(s) <= 0.12:
                        continue
                    stride_amp, omega = (42.0, 6.8) if anim == "walk" else ((62.0, 10.5) if anim == "run" else (44.0, 6.0))
                    expected_dx = (2.0 * stride_amp * (omega / math.pi)) * ca["speed"] * ca["scale"] * s * dt
                    dx_char = cb["cx"] - ca["cx"]
                    eff_dx = dx_char - dx_bg
                    vid_t_str = f"{_fmt_mmss(fade_in + t0 + lt_a)}..{_fmt_mmss(fade_in + t0 + lt_b)}"

                    if abs(eff_dx) < max(4.5, 0.35 * abs(expected_dx)):
                        shot_viols.append(
                            f"  [TREADMILL FAIL] {name} char#{k} ({ca['gender']}): vid {vid_t_str} (lt={lt_a:.2f}..{lt_b:.2f}s) "
                            f"anim={anim!r} but eff_dx={eff_dx:.1f}px (dx_char={dx_char:.1f}, dx_bg={dx_bg:.1f}, expected={expected_dx:.1f}px)"
                        )
                    elif abs(s) > 0.15 and eff_dx * s < -2.0:
                        shot_viols.append(
                            f"  [WRONG DIR / MOONWALK] {name} char#{k}: vid {vid_t_str} sin(yaw)={s:+.2f} vs eff_dx={eff_dx:+.1f}px"
                        )
                    elif abs(eff_dx) > 2.2 * abs(expected_dx) + 12.0:
                        shot_viols.append(
                            f"  [SKATING FAIL] {name} char#{k}: vid {vid_t_str} eff_dx={eff_dx:.1f}px >> expected={expected_dx:.1f}px"
                        )

        violations.extend(shot_viols)
        status = "PASS" if not shot_viols else f"FAIL ({len(shot_viols)} windows)"
        summaries.append(
            f"  {status:<18s} | {name:<28s} | vid {_fmt_mmss(fade_in+t0)}..{_fmt_mmss(fade_in+t1)} | "
            f"{len(sample_lts)} samples | moving_chars={max_moving_chars}"
        )

    return violations, summaries


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit render_video.py for any treadmill / anti-locomotion defects.")
    ap.add_argument("render_script", help="Path to build/render_video.py")
    args = ap.parse_args()

    src_path = os.path.abspath(args.render_script)
    if not os.path.isfile(src_path):
        print(f"ERROR: File not found: {src_path}", file=sys.stderr)
        return 2

    print(f"=== LOCOMOTION AUDIT GATE: {src_path} ===")
    static_issues = static_source_audit(src_path)
    runtime_issues, summaries = runtime_locomotion_audit(src_path)

    print("--- Runtime Shot Summary ---")
    for line in summaries:
        print(line)

    all_issues = static_issues + runtime_issues
    if all_issues:
        print(f"\nFAILED: {len(all_issues)} locomotion defect(s) detected:")
        for issue in all_issues:
            print(issue)
        return 1

    print(f"\nPASSED: All {len(summaries)} locomotion shots verified 0% -> 98% with ZERO treadmill or direction bugs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
