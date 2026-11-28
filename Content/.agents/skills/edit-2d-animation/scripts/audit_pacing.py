"""
Automated Pacing, "Eyes Never Rest" Visual-Change & Script Cadence Audit Gate
for `Edit-2d-animation` (`KÌ LẠ`).

Checks:
  1. Timeline & Shot Cadence:
     - Average non-outro shot duration <= 5.0s (target 2.5-4.5s)
     - Opening 30s hook density >= 8 visual beats/shots
     - Hard cap: NO non-outro shot > 10.0s; shots > 7.5s require >= 2 internal visual transitions
  2. Static Source Checks:
     - Velocity-matched transition usage (`render_with_transitions` / `render_shot_transition`)
     - No 3+ consecutive identical `get_plate(...)` calls without camera motion variation
     - No static `draw_journal_panel` / `draw_panel_box` inside > 5.0s shots without progressive reveal
  3. Runtime "Eyes Never Rest" Frame-Diff Audit:
     - Samples non-outro shots at 2.0s intervals (`lt = 0.4s, 2.4s, 4.4s, ...`), masks bottom
       subtitle strip (y >= 950) and top-right watermark (x >= 1650, y <= 110), and fails any
       2.0s window with `mean_abs_diff < 0.75` AND `pct_changed_px < 1.2%`.
  4. Script Cadence Audit (`01_voiceover_google_ai_studio.txt` or `--script`):
     - Scales `<long pause>` ceiling proportionally (`max(8, round(est_min * 0.95))`, ~8-12 at 15 min, ~14-20 at 25 min)
     - Enforces <= 25-minute hard script ceiling (~4,200 words max)
     - Requires >= 25% short punchy sentences (<= 10 words) and avg sentence <= 22 words.

Usage:
  py .agents/skills/edit-2d-animation/scripts/audit_pacing.py <path/to/render_video.py> [--script <voiceover.txt>] [--no-runtime]
"""

import argparse
import importlib.util
import os
import re
import sys
import numpy as np
import cairo

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)


def _fmt_mmss(sec: float) -> str:
    sec = max(0.0, float(sec))
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}:{s:04.1f}"


def _parse_shots(raw_shots: list) -> list:
    parsed = []
    for item in raw_shots:
        if isinstance(item, dict):
            t0 = float(item["start"])
            t1 = float(item["end"])
            name = str(item["name"])
        else:
            t0 = float(item[0])
            t1 = float(item[1])
            name = str(item[2])
        parsed.append((t0, t1, name))
    return parsed


def _load_render_module(src_path: str):
    abs_path = os.path.abspath(src_path)
    build_dir = os.path.dirname(abs_path)
    if build_dir not in sys.path:
        sys.path.insert(0, build_dir)
    spec = importlib.util.spec_from_file_location("_audit_pacing_rv", abs_path)
    rv = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(rv)
    return rv


def static_source_audit(src_path: str, shot_durs: dict) -> list:
    """Scan render_video.py for flat cuts, repetitive static plates, and Frame-0 slide dumps."""
    with open(src_path, encoding="utf-8") as f:
        src_text = f.read()

    issues = []

    has_trans = (
        "render_with_transitions" in src_text
        or "render_shot_transition" in src_text
        or "pacing_engine" in src_text
    )
    if not has_trans:
        issues.append(
            "[STATIC] No transition engine detected (`render_with_transitions` / `render_shot_transition` / "
            "`pacing_engine`). Use velocity-matched transitions instead of 100% abrupt cuts."
        )

    # Split into `if/elif name == "..."` shot blocks
    lines = src_text.splitlines(keepends=True)
    blocks = []
    cur_name = "<module>"
    cur_line = 1
    cur_buf = []
    for idx, line in enumerate(lines, 1):
        m = re.match(r'\s*(?:el)?if\s+name\s*==\s*["\']([^"\']+)["\']\s*:', line)
        if m:
            if cur_buf:
                blocks.append((cur_name, cur_line, "".join(cur_buf)))
            cur_name = m.group(1)
            cur_line = idx
            cur_buf = [line]
        else:
            cur_buf.append(line)
    if cur_buf:
        blocks.append((cur_name, cur_line, "".join(cur_buf)))

    # Check static Frame-0 panel dumps in shots > 5.0s and consecutive identical plates without cam variance
    plate_seq = []
    for bname, bline, code in blocks:
        if bname == "<module>" or "outro" in bname.lower():
            continue
        dur = shot_durs.get(bname, 0.0)
        if dur > 5.0 and ("draw_journal_panel(" in code or "draw_panel_box(" in code):
            has_prog = any(
                tok in code
                for tok in (
                    "stagger_reveal", "draw_staggered_panel", "beat_progress",
                    "animated_", "sub_beat_index", "active_item_alpha",
                )
            ) or bool(re.search(r'\b(?:lt|p)\s*(?:>|<|>=|<=)', code))
            if not has_prog:
                issues.append(
                    f"[STATIC] {bname} (L{bline}, dur={dur:.1f}s): Static `draw_journal_panel` / `draw_panel_box` "
                    f"without progressive timing (`draw_staggered_panel` / `stagger_reveal` / `lt`)."
                )

        m_plate = re.search(r'get_plate\(\s*["\']([^"\']+)["\']\s*\)', code)
        plate_name = m_plate.group(1) if m_plate else None
        has_cam_motion = any(tok in code for tok in ("cam_punch_", "cam_reframe_", "cam_hold_", "cam_push_pull", "pan_x", "pan_y"))
        plate_seq.append((bname, bline, plate_name, has_cam_motion))

    streak = 0
    prev_plate = None
    for bname, bline, plate_name, has_cam in plate_seq:
        if plate_name and plate_name == prev_plate and not has_cam:
            streak += 1
            if streak >= 3:
                issues.append(
                    f"[STATIC] {bname} (L{bline}): {streak} consecutive shots reuse `{plate_name}` "
                    f"with no camera reframing (`cam_punch_in` / `cam_reframe_jump` / `pan`)."
                )
        else:
            streak = 1 if (plate_name and not has_cam) else 0
        prev_plate = plate_name

    return issues


def runtime_pacing_audit(rv, shots: list) -> tuple:
    """
    Sample every non-outro shot at 2.0s intervals (`lt = 0.4, 2.4, 4.4, ...`) and measure
    active frame-to-frame visual change outside the subtitle and watermark zones.
    """
    w = int(getattr(rv, "W", 1920))
    h = int(getattr(rv, "H", 1080))
    fade_in = float(getattr(rv, "FADE_IN_SEC", 2.5))

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    has_render_shot = hasattr(rv, "render_shot")
    has_render_frame = hasattr(rv, "render_frame_into")
    if not has_render_shot and not has_render_frame:
        return ["[RUNTIME] Module exposes neither `render_shot` nor `render_frame_into`."], {}

    # Content mask: exclude bottom subtitle strip (y >= 950) & top-right watermark (x >= 1650, y <= 110)
    mask = np.ones((h, w), dtype=bool)
    mask[min(h, 950):, :] = False
    mask[:min(h, 110), min(w, 1650):] = False
    mask_px = float(np.count_nonzero(mask))

    def _grab_rgb(t0: float, lt: float, dur: float, name: str) -> np.ndarray:
        ctx.save()
        ctx.set_source_rgb(0.0, 0.0, 0.0)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()
        if has_render_shot:
            rv.render_shot(ctx, name, t=fade_in + t0 + lt, lt=lt, dur=dur)
        else:
            rv.render_frame_into(surf, ctx, fade_in + t0 + lt)
        ctx.restore()
        surf.flush()
        buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((h, w, 4))
        return buf[:, :, :3].astype(np.int16)

    issues = []
    shot_active_beats = {}
    stagnant_windows = 0
    total_windows = 0

    for t0, t1, name in shots:
        if "outro" in name.lower():
            continue
        dur = max(0.05, t1 - t0)
        sample_lts = []
        cur_lt = 0.40
        while cur_lt <= dur - 0.15:
            sample_lts.append(round(cur_lt, 3))
            cur_lt += 2.0

        if len(sample_lts) < 2:
            shot_active_beats[name] = 1
            continue

        frames = [_grab_rgb(t0, lt, dur, name) for lt in sample_lts]
        active_transitions = 0
        for i in range(len(frames) - 1):
            total_windows += 1
            diff = np.abs(frames[i + 1] - frames[i])
            px_max_diff = diff.max(axis=2)[mask]
            mean_abs = float(diff[mask].mean())
            pct_changed = float(np.count_nonzero(px_max_diff > 6)) * 100.0 / max(1.0, mask_px)

            if mean_abs < 0.75 and pct_changed < 1.2:
                stagnant_windows += 1
                vid_a = _fmt_mmss(fade_in + t0 + sample_lts[i])
                vid_b = _fmt_mmss(fade_in + t0 + sample_lts[i + 1])
                issues.append(
                    f"[STAGNANT WINDOW] {name} ({vid_a}..{vid_b}, lt={sample_lts[i]:.1f}..{sample_lts[i+1]:.1f}s): "
                    f"mean_abs_diff={mean_abs:.2f} (<0.75) & changed={pct_changed:.2f}% (<1.2%)"
                )
            else:
                if pct_changed >= 1.8 or mean_abs >= 1.1:
                    active_transitions += 1

        shot_active_beats[name] = active_transitions
        if dur > 7.5 and active_transitions < 2:
            issues.append(
                f"[LONG SHOT LOW MOTION] {name} (dur={dur:.1f}s > 7.5s): only {active_transitions} active "
                f"visual transition window(s) detected (requires >= 2)."
            )

    stats = {"windows": total_windows, "stagnant_windows": stagnant_windows, "shot_active_beats": shot_active_beats}
    return issues, stats


def script_cadence_audit(script_path: str) -> tuple:
    """Audit voiceover script for `<long pause>` spam and sentence rhythm contrast."""
    with open(script_path, encoding="utf-8", errors="replace") as f:
        raw = f.read()

    marker = "# SCRIPT VOICEOVER"
    if marker in raw:
        body = raw.split(marker, 1)[1]
        lines = body.splitlines()
        if lines and lines[0].strip().startswith("("):
            body = "\n".join(lines[1:])
    else:
        body = raw

    long_pauses = len(re.findall(r"<\s*long\s+pause\s*>", body, flags=re.IGNORECASE))
    clean = re.sub(r"<[^>]+>", " ", body)
    clean = re.sub(r"\s+", " ", clean).strip()

    words = [w for w in clean.split(" ") if w.strip()]
    sents = [s.strip() for s in re.split(r"[.!?…]+", clean) if len(s.strip().split()) >= 2]

    sent_lengths = [len(s.split()) for s in sents]
    avg_sent = (sum(sent_lengths) / len(sent_lengths)) if sent_lengths else 0.0
    short_cnt = sum(1 for n in sent_lengths if n <= 10)
    short_pct = (short_cnt * 100.0 / len(sent_lengths)) if sent_lengths else 0.0

    est_min = max(1.0, len(words) / 158.0)
    max_long_pauses = max(8, int(round(est_min * 0.95)))

    issues = []
    if len(words) > 4300:
        issues.append(
            f"[SCRIPT DURATION CAP] Spoken word count is {len(words)} (~{est_min:.1f} min), exceeding 25-minute hard cap (~4,200 words max)."
        )
    if long_pauses > max_long_pauses:
        issues.append(
            f"[SCRIPT] `<long pause>` overuse: {long_pauses} occurrences (max <= {max_long_pauses} for ~{est_min:.1f} min)."
        )
    if sent_lengths and short_pct < 25.0:
        issues.append(
            f"[SCRIPT] Low punchy-sentence ratio: only {short_pct:.1f}% sentences <= 10 words (require >= 25%, target 35-45%)."
        )
    if avg_sent > 22.0:
        issues.append(
            f"[SCRIPT] Sentences too long/monotone: avg={avg_sent:.1f} words/sentence (require <= 22.0)."
        )

    metrics = {
        "words": len(words),
        "est_min": est_min,
        "sentences": len(sent_lengths),
        "avg_sent_words": avg_sent,
        "short_pct": short_pct,
        "long_pauses": long_pauses,
        "max_long_pauses": max_long_pauses,
    }
    return issues, metrics


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit render_video.py & voiceover script for high-retention pacing.")
    ap.add_argument("render_script", help="Path to build/render_video.py")
    ap.add_argument("--script", dest="voice_script", default="", help="Optional path to 01_voiceover_google_ai_studio.txt")
    ap.add_argument("--no-runtime", action="store_true", help="Skip pixel-diff rendering check (timeline + static only)")
    args = ap.parse_args()

    src_path = os.path.abspath(args.render_script)
    if not os.path.isfile(src_path):
        print(f"ERROR: File not found: {src_path}", file=sys.stderr)
        return 2

    print(f"=== PACING & EYES-NEVER-REST AUDIT GATE: {src_path} ===")
    rv = _load_render_module(src_path)
    raw_shots = list(getattr(rv, "SHOTS", []))
    if not raw_shots:
        print("FAILED: `SHOTS` list is empty or missing.")
        return 1

    shots = _parse_shots(raw_shots)
    non_outro = [(t0, t1, name) for (t0, t1, name) in shots if "outro" not in name.lower()]
    durs = sorted(max(0.05, t1 - t0) for (_, _, _), (t0, t1, _) in zip(non_outro, non_outro))
    avg_dur = sum(durs) / max(1, len(durs))
    med_dur = durs[len(durs) // 2] if durs else 0.0
    p90_dur = durs[min(len(durs) - 1, int(len(durs) * 0.90))] if durs else 0.0
    max_dur = durs[-1] if durs else 0.0
    min_dur = durs[0] if durs else 0.0

    hook_shots = [s for s in non_outro if s[0] < 30.0 and s[1] > 0.0]

    print(
        f"Timeline: {len(non_outro)} non-outro shots | avg={avg_dur:.2f}s | median={med_dur:.2f}s | "
        f"p90={p90_dur:.2f}s | min={min_dur:.2f}s | max={max_dur:.2f}s | 0-30s hook beats={len(hook_shots)}"
    )

    timeline_end = max((t1 for _, t1, _ in shots), default=0.0)
    issues = []
    if timeline_end > 25.0 * 60.0 + 15.0:
        issues.append(
            f"[DURATION CAP] Timeline duration {_fmt_mmss(timeline_end)} exceeds hard ceiling of 25:00."
        )
    if avg_dur > 5.0:
        issues.append(f"[CADENCE] Average shot duration is {avg_dur:.2f}s (hard cap <= 5.00s; target 2.5-4.5s).")
    if len(hook_shots) < 8:
        issues.append(f"[HOOK 0-30s] Only {len(hook_shots)} visual beats in first 30s (require >= 8).")

    shot_durs_map = {}
    for t0, t1, name in non_outro:
        d = max(0.05, t1 - t0)
        shot_durs_map[name] = d
        if d > 10.0:
            issues.append(f"[HARD CAP] {name} ({_fmt_mmss(t0)}..{_fmt_mmss(t1)}) duration={d:.2f}s > 10.0s hard cap.")
        elif args.no_runtime and d > 7.5:
            issues.append(f"[LONG SHOT] {name} duration={d:.2f}s > 7.5s (cannot verify internal motion with --no-runtime).")

    issues.extend(static_source_audit(src_path, shot_durs_map))

    if not args.no_runtime:
        rt_issues, rt_stats = runtime_pacing_audit(rv, non_outro)
        print(
            f"Runtime Frame-Diff: {rt_stats.get('windows', 0)} 2s-windows checked | "
            f"stagnant={rt_stats.get('stagnant_windows', 0)}"
        )
        issues.extend(rt_issues)

    # Script audit (auto-discover sibling or parent if omitted)
    script_path = args.voice_script
    if not script_path:
        build_dir = os.path.dirname(src_path)
        for cand in (
            os.path.join(build_dir, "01_voiceover_google_ai_studio.txt"),
            os.path.join(os.path.dirname(build_dir), "01_voiceover_google_ai_studio.txt"),
        ):
            if os.path.isfile(cand):
                script_path = cand
                break
    if script_path and os.path.isfile(script_path):
        sc_issues, sc_m = script_cadence_audit(script_path)
        print(
            f"Script Cadence: {sc_m['words']} words (~{sc_m['est_min']:.1f}m) | {sc_m['sentences']} sentences | "
            f"avg={sc_m['avg_sent_words']:.1f}w/sent | short(<=10w)={sc_m['short_pct']:.1f}% | "
            f"<long pause>={sc_m['long_pauses']}/{sc_m['max_long_pauses']}"
        )
        issues.extend(sc_issues)
    else:
        print("Script Cadence: (skipped — 01_voiceover_google_ai_studio.txt not found)")

    if issues:
        print(f"\nFAILED: {len(issues)} pacing/retention issue(s) detected:")
        for iss in issues[:40]:
            print(" ", iss)
        if len(issues) > 40:
            print(f"  ... and {len(issues) - 40} more.")
        return 1

    print("\nPASSED: High-retention pacing, camera motion, visual-change density, and script cadence verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
