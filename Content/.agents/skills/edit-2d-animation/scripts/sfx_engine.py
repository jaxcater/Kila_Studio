"""
Custom Per-Video SFX Mixing, Anti-Repetition Enforcement, Default Looping Pure Waves
Relaxing Background Music, and Synchronized Video/Audio Fade-In / Fade-Out Engine
for all KÌ LẠ / Edit-2d-animation documentary videos.

Design Policy:
  - DEFAULT LOOPING BACKGROUND MUSIC (`references/audio/pure_waves_bgm_10min.mp3`):
    Every video defaults to playing and seamlessly crossfade-looping the bundled
    10-minute Pure Waves relaxing ambient track (`bgm_mode="pure_waves"`) at a
    balanced, non-intrusive level (`bgm_rms_db=-27.5` + `-6.5 dB` smooth sidechain
    ducking under narration) so it NEVER overpowers the voiceover.
  - MANDATORY SYNCHRONIZED FADE-IN & FADE-OUT + VOICE START AT 100% CLARITY:
    - Fade-In (`[0, fade_in_sec]`, default 2.5s): Visual fades smoothly from black
      to 100% clear (`environment_engine.apply_video_fade_in_out`) WHILE audio fades
      smoothly up from 0% -> 100%. Voiceover narration starts STRICTLY at
      `t = fade_in_sec` (when the image reaches 100% clarity!).
    - Fade-Out (`[total_dur - fade_out_sec, total_dur]`, default 3.0s): After voiceover
      ends, visual fades smoothly back to black WHILE audio fades smoothly out to silence.
  - ZERO static pre-baked SFX library inside the skill folder!
  - Every video MUST create its own bespoke, scene-tailored SFX (saved in that
    video's own `assets/sfx/` directory or synthesized freshly per beat with
    distinct acoustic textures, envelopes, and seeds) and audition them via
    `read_file` before final video rendering.
  - STRICT ANTI-REPETITION GUARD: Never reuse the same SFX too many times!
    `build_documentary_mix()` and `audit_sfx_events()` automatically enforce:
      1. Hard usage cap per `sfx_id` (default max 3 uses across an entire video;
         use `max_uses=1` or `2` for distinctive/signature/impact/foley SFX).
      2. Minimum cooldown spacing (`min_gap_sec`, default 45.0s) between any
         two occurrences of the same `sfx_id`.
      3. Zero back-to-back identical `sfx_id` placements.

Usage:
    import os, sys
    sys.path.insert(0, os.path.abspath(os.path.join(".agents", "skills", "edit-2d-animation", "scripts")))
    from sfx_engine import (
        SR_DEFAULT, DEFAULT_BGM_PATH, SFXRepetitionError,
        load_wav_stereo, load_audio_stereo, save_wav_stereo, build_audition_reel,
        place_custom_sfx, audit_sfx_events, format_diversity_report,
        load_looped_bgm_bed, compute_video_fade_timeline,
        generate_space_ambient_bed, sidechain_duck, build_documentary_mix,
    )
"""

import os
import math
import wave
import subprocess
from collections import defaultdict
import numpy as np

SR_DEFAULT = 48000
DEFAULT_BGM_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "references", "audio", "pure_waves_bgm_10min.mp3")
)


class SFXRepetitionError(ValueError):
    """Raised when a video's SFX timeline violates anti-repetition / diversity caps."""


# ---------------------------------------------------------------------------
# WAV I/O & Basic Audio Utilities
# ---------------------------------------------------------------------------

def db_to_lin(db: float) -> float:
    return 10.0 ** (float(db) / 20.0)


def ensure_stereo_f32(audio: np.ndarray) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float32)
    if arr.ndim == 1:
        return np.stack([arr, arr], axis=1)
    if arr.ndim == 2 and arr.shape[1] == 1:
        return np.repeat(arr, 2, axis=1)
    if arr.ndim == 2 and arr.shape[1] >= 2:
        return arr[:, :2].copy()
    raise ValueError(f"Expected 1D or 2D audio array, got shape {arr.shape}")


def load_wav_stereo(path: str, target_sr: int = SR_DEFAULT) -> np.ndarray:
    """Load a 16-bit or 32-bit PCM WAV as float32 stereo in [-1, 1], resampling cleanly if needed."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Custom SFX WAV not found: '{path}'")
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sw == 2:
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sw} bytes in {path}")
    arr = arr.reshape(-1, ch)
    if ch == 1:
        arr = np.repeat(arr, 2, axis=1)
    elif ch > 2:
        arr = arr[:, :2]
    if sr != target_sr and len(arr) > 1:
        new_n = max(1, int(round(len(arr) * (target_sr / float(sr)))))
        old_idx = np.linspace(0.0, len(arr) - 1, new_n)
        out = np.empty((new_n, 2), dtype=np.float32)
        x_old = np.arange(len(arr), dtype=np.float64)
        out[:, 0] = np.interp(old_idx, x_old, arr[:, 0])
        out[:, 1] = np.interp(old_idx, x_old, arr[:, 1])
        arr = out
    return arr


def load_audio_stereo(path: str, target_sr: int = SR_DEFAULT) -> np.ndarray:
    """Load WAV, MP3, M4A, OGG, or FLAC as float32 stereo in [-1, 1] at `target_sr`."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Audio file not found: '{path}'")
    if os.path.splitext(path)[1].lower() == ".wav":
        return load_wav_stereo(path, target_sr=target_sr)
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg = "ffmpeg"
    cmd = [
        ffmpeg, "-v", "error", "-i", path,
        "-ac", "2", "-ar", str(int(target_sr)),
        "-f", "s16le", "-acodec", "pcm_s16le", "pipe:1",
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    arr = np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if len(arr) % 2 == 1:
        arr = arr[:-1]
    return arr.reshape(-1, 2).copy()


def compute_video_fade_timeline(
    voice_dur_sec: float,
    fade_in_sec: float = 2.5,
    fade_out_sec: float = 3.0,
) -> dict:
    """
    Compute exact unified video/audio timeline coordinates when enforcing:
      - Visual & Audio Fade-In over [0, fade_in_sec]
      - Voiceover starting right when visual hits 100% clarity (t == fade_in_sec)
      - Visual & Audio Fade-Out over [fade_in_sec + voice_dur_sec, total_dur_sec]
    """
    fi = max(0.0, float(fade_in_sec))
    fo = max(0.0, float(fade_out_sec))
    vd = max(0.0, float(voice_dur_sec))
    return {
        "fade_in_sec": fi,
        "voice_start_sec": fi,
        "voice_dur_sec": vd,
        "voice_end_sec": fi + vd,
        "fade_out_start_sec": fi + vd,
        "fade_out_sec": fo,
        "total_dur_sec": fi + vd + fo,
    }


def load_looped_bgm_bed(
    duration_sec: float,
    bgm_path: str = DEFAULT_BGM_PATH,
    sr: int = SR_DEFAULT,
    target_rms_db: float = -27.5,
    loop_crossfade_sec: float = 6.0,
    trim_in_sec: float = 12.0,
    trim_out_sec: float = 18.0,
) -> np.ndarray:
    """
    Load the bundled Pure Waves relaxing ambient track (or custom BGM path),
    trim outer standalone fade-in/fade-out edges for gapless continuity, seamlessly
    crossfade-loop to `duration_sec`, and calibrate baseline RMS cleanly below voiceover.
    """
    src = load_audio_stereo(bgm_path, target_sr=sr)
    n_target = max(1, int(round(duration_sec * sr)))

    # Trim outer standalone fades so looped body never dips into silence
    ti = int(round(trim_in_sec * sr))
    to = int(round(trim_out_sec * sr))
    if len(src) > (ti + to + int(30.0 * sr)):
        body = src[ti:len(src) - to]
    else:
        body = src

    n_body = len(body)
    xf = min(int(round(loop_crossfade_sec * sr)), n_body // 4)

    if n_target <= n_body:
        out = body[:n_target].copy()
    else:
        out = np.zeros((n_target, 2), dtype=np.float32)
        step = max(1, n_body - xf)
        pos = 0
        first = True
        if xf > 0:
            theta = np.linspace(0.0, 0.5 * math.pi, xf, dtype=np.float32)
            win_in = np.sin(theta)[:, None]
            win_out = np.cos(theta)[:, None]
        while pos < n_target:
            take = min(n_body, n_target - pos)
            seg = body[:take].copy()
            if not first and xf > 0:
                k = min(xf, take)
                out[pos:pos + k] *= win_out[:k]
                seg[:k] *= win_in[:k]
            out[pos:pos + take] += seg
            first = False
            pos += step

    # Calibrate RMS to gentle non-intrusive background level (never overpowering voice)
    cur_rms = math.sqrt(float(np.mean(out ** 2)) + 1e-12)
    target_rms = db_to_lin(target_rms_db)
    out *= float(target_rms / cur_rms)
    return out.astype(np.float32)


def save_wav_stereo(path: str, stereo_f32: np.ndarray, sr: int = SR_DEFAULT):
    """Save float32 stereo audio cleanly as 48 kHz 16-bit PCM WAV."""
    st = ensure_stereo_f32(stereo_f32)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pcm = np.round(np.clip(st, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def apply_edge_fades(stereo: np.ndarray, fade_in_s: float = 0.003, fade_out_s: float = 0.015, sr: int = SR_DEFAULT) -> np.ndarray:
    """Prevent clicks/pops at clip edges with smooth cosine fades."""
    st = ensure_stereo_f32(stereo)
    n = len(st)
    if n < 4:
        return st
    ni = min(n // 2, max(0, int(round(fade_in_s * sr))))
    no = min(n // 2, max(0, int(round(fade_out_s * sr))))
    if ni > 1:
        w = (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, ni, dtype=np.float32)))[:, None]
        st[:ni] *= w
    if no > 1:
        w = (0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, no, dtype=np.float32)))[:, None]
        st[-no:] *= w
    return st


def build_audition_reel(
    sfx_items: list,
    out_path: str,
    gap_sec: float = 0.55,
    sr: int = SR_DEFAULT,
) -> dict:
    """
    Stitch a video's freshly created custom SFX clips into one audition WAV
    so the creator/agent can listen directly with `read_file` before final mix!

    sfx_items: list of (sfx_id, audio_array_or_wav_path) tuples.
    Returns metadata dict with timestamps, peak dBFS, and RMS dBFS per SFX.
    """
    chunks = []
    gap = np.zeros((int(round(gap_sec * sr)), 2), dtype=np.float32)
    cursor_s = 0.0
    report = {}
    for sfx_id, src in sfx_items:
        st = load_wav_stereo(src, target_sr=sr) if isinstance(src, str) else ensure_stereo_f32(src)
        dur = len(st) / float(sr)
        peak = float(np.max(np.abs(st))) + 1e-12
        rms = math.sqrt(float(np.mean(st ** 2)) + 1e-12)
        report[sfx_id] = {
            "start_s": round(cursor_s, 2),
            "dur_s": round(dur, 2),
            "peak_db": round(20.0 * math.log10(peak), 1),
            "rms_db": round(20.0 * math.log10(rms), 1),
        }
        chunks.append(st)
        chunks.append(gap)
        cursor_s += dur + gap_sec
    if chunks:
        reel = np.concatenate(chunks, axis=0)
        save_wav_stereo(out_path, reel, sr=sr)
    return report


# ---------------------------------------------------------------------------
# Anti-Repetition & SFX Diversity Gate
# ---------------------------------------------------------------------------

def _resolve_event_id(ev: dict, index: int) -> str:
    if ev.get("id"):
        return str(ev["id"]).strip()
    if ev.get("path"):
        return os.path.splitext(os.path.basename(str(ev["path"])))[0]
    return f"custom_sfx_{index:03d}"


def audit_sfx_events(
    sfx_events: list,
    max_repeats_per_sfx: int = 3,
    min_gap_sec: float = 45.0,
    max_consecutive_same_family: int = 2,
    strict: bool = True,
) -> dict:
    """
    Enforce strict anti-repetition discipline across an entire video's SFX timeline:
      1. No single `sfx_id` may exceed `ev.get("max_uses", max_repeats_per_sfx)` total uses
         (default hard cap: 3; signature/impact/foley SFX should set `max_uses=1` or `2`).
      2. No single `sfx_id` may repeat within `min_gap_sec` seconds (default 45s).
      3. No two consecutive SFX events may use the exact same `sfx_id`.
      4. Optional `family` tag prevents spamming > `max_consecutive_same_family` hits
         of the same broad sound category in a row.

    Raises `SFXRepetitionError` when `strict=True` and any violation is detected.
    """
    indexed = []
    for idx, ev in enumerate(sfx_events):
        t = float(ev["t"])
        sfx_id = _resolve_event_id(ev, idx)
        family = str(ev.get("family", "")).strip() or None
        cap = int(ev.get("max_uses", max_repeats_per_sfx))
        indexed.append((t, idx, sfx_id, family, cap))
    indexed.sort(key=lambda item: (item[0], item[1]))

    counts = defaultdict(int)
    times_by_id = defaultdict(list)
    caps_by_id = {}
    violations = []

    prev_id = None
    prev_family = None
    family_streak = 0

    for t, _idx, sfx_id, family, cap in indexed:
        counts[sfx_id] += 1
        caps_by_id[sfx_id] = min(caps_by_id.get(sfx_id, cap), cap)

        if times_by_id[sfx_id]:
            gap = t - times_by_id[sfx_id][-1]
            if gap < min_gap_sec:
                violations.append(
                    f"COOLDOWN VIOLATION: '{sfx_id}' repeated after only {gap:.1f}s "
                    f"(at t={times_by_id[sfx_id][-1]:.1f}s -> {t:.1f}s; min_gap_sec={min_gap_sec:.1f}s)."
                )
        times_by_id[sfx_id].append(t)

        if prev_id is not None and sfx_id == prev_id:
            violations.append(
                f"CONSECUTIVE REPEAT: '{sfx_id}' used back-to-back at t={t:.1f}s."
            )
        prev_id = sfx_id

        if family is not None:
            if family == prev_family:
                family_streak += 1
                if family_streak > max_consecutive_same_family:
                    violations.append(
                        f"FAMILY SPAM: family '{family}' triggered {family_streak} times in a row "
                        f"by t={t:.1f}s (max {max_consecutive_same_family})."
                    )
            else:
                prev_family = family
                family_streak = 1
        else:
            prev_family = None
            family_streak = 0

    for sfx_id, cnt in sorted(counts.items()):
        cap = caps_by_id[sfx_id]
        if cnt > cap:
            violations.append(
                f"OVERUSE VIOLATION: '{sfx_id}' used {cnt} times (hard cap: {cap}). "
                f"Create distinct custom SFX variants instead of recycling one sound!"
            )

    summary = {
        "total_events": len(indexed),
        "unique_sfx": len(counts),
        "counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "violations": violations,
        "passed": len(violations) == 0,
    }

    if strict and violations:
        msg = "SFX Anti-Repetition Gate FAILED:\n  - " + "\n  - ".join(violations)
        raise SFXRepetitionError(msg)
    return summary


def format_diversity_report(summary: dict) -> str:
    """Format a compact human-readable SFX diversity audit summary."""
    lines = [
        f"SFX Diversity Audit: {'PASS' if summary['passed'] else 'FAIL'} "
        f"({summary['total_events']} placements across {summary['unique_sfx']} unique custom SFX)"
    ]
    for sfx_id, cnt in summary["counts"].items():
        lines.append(f"  - {sfx_id}: {cnt}x")
    if summary["violations"]:
        lines.append("Violations:")
        for v in summary["violations"]:
            lines.append(f"  ! {v}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Custom SFX Placement
# ---------------------------------------------------------------------------

def _transform_sfx(
    st: np.ndarray,
    gain_db: float = 0.0,
    pitch_semitones: float = 0.0,
    pan: float = 0.0,
    reverse: bool = False,
) -> np.ndarray:
    out = ensure_stereo_f32(st)

    if abs(pitch_semitones) > 1e-4 and len(out) > 8:
        rate = 2.0 ** (float(pitch_semitones) / 12.0)
        new_n = max(8, int(round(len(out) / rate)))
        idx = np.linspace(0.0, len(out) - 1, new_n)
        x_old = np.arange(len(out), dtype=np.float64)
        res = np.empty((new_n, 2), dtype=np.float32)
        res[:, 0] = np.interp(idx, x_old, out[:, 0])
        res[:, 1] = np.interp(idx, x_old, out[:, 1])
        out = res

    if reverse:
        out = out[::-1].copy()

    if abs(pan) > 1e-4:
        p = max(-1.0, min(1.0, float(pan)))
        gL = math.cos((p + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        gR = math.sin((p + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        out[:, 0] *= gL
        out[:, 1] *= gR

    if abs(gain_db) > 1e-4:
        out *= float(db_to_lin(gain_db))

    return out


def place_custom_sfx(
    mix_buf: np.ndarray,
    time_sec: float,
    audio_or_path,
    gain_db: float = -6.0,
    pitch_semitones: float = 0.0,
    pan: float = 0.0,
    reverse: bool = False,
    sr: int = SR_DEFAULT,
    wav_cache: dict = None,
):
    """
    Place a custom-generated SFX (stereo/mono numpy array OR per-video WAV file path)
    sample-accurately into a float32 stereo timeline buffer.
    """
    if isinstance(audio_or_path, str):
        key = (os.path.abspath(audio_or_path), sr)
        if wav_cache is not None and key in wav_cache:
            raw = wav_cache[key]
        else:
            raw = load_wav_stereo(audio_or_path, target_sr=sr)
            if wav_cache is not None:
                wav_cache[key] = raw
    else:
        raw = ensure_stereo_f32(audio_or_path)

    st = _transform_sfx(raw, gain_db=gain_db, pitch_semitones=pitch_semitones, pan=pan, reverse=reverse)
    i0 = int(round(time_sec * sr))
    if i0 >= len(mix_buf) or i0 + len(st) <= 0:
        return
    src_start = max(0, -i0)
    dst_start = max(0, i0)
    count = min(len(st) - src_start, len(mix_buf) - dst_start)
    if count > 0:
        mix_buf[dst_start:dst_start + count] += st[src_start:src_start + count]


# ---------------------------------------------------------------------------
# Continuous Deep Space Ambient Bed & Broadcast Sidechain Ducker
# ---------------------------------------------------------------------------

def generate_space_ambient_bed(
    duration_sec: float,
    sr: int = SR_DEFAULT,
    root_hz: float = 55.0,  # A1 deep cosmic root
    gain_db: float = -16.5,
    seed: int = 42,
) -> np.ndarray:
    """
    Generate a continuous, evolving, non-fatiguing Deep Space Ambient documentary bed:
    deep cosmic sub-drones + slow-breathing celestial fifth pads + subtle astral air shimmer.
    Uses fast chunked synthesis so even 15-20 minute documentary beds render in ~2 seconds.
    """
    n = int(round(duration_sec * sr))
    rng = np.random.default_rng(seed)

    # Pre-build a 32s filtered astral air shimmer tile
    tile_s = min(duration_sec, 32.0)
    tile_n = max(1024, int(round(tile_s * sr)))
    raw = rng.standard_normal(tile_n)
    nfft = 1 << int(math.ceil(math.log2(tile_n)))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    spec = np.fft.rfft(raw, n=nfft)
    band = (1.0 / np.sqrt(1.0 + (220.0 / np.maximum(freqs, 1.0)) ** 4)) * (1.0 / np.sqrt(1.0 + (freqs / 1150.0) ** 4))
    band[0] = 0.0
    air_tile = np.fft.irfft(spec * band, n=nfft)[:tile_n].astype(np.float32)
    air_tile /= (float(np.std(air_tile)) + 1e-12)
    xf = min(tile_n // 8, int(2.0 * sr))
    if tile_n > xf * 2:
        w = np.linspace(0.0, 1.0, xf, dtype=np.float32)
        air_tile[:xf] = air_tile[:xf] * w + air_tile[-xf:] * (1.0 - w)
        air_tile = air_tile[:-xf]
    tile_len = len(air_tile)

    st = np.empty((n, 2), dtype=np.float32)
    pad_freqs = [
        (root_hz * 2.0, 0.38, 17.0, 0.0),
        (root_hz * 3.0, 0.30, 29.0, 1.2),
        (root_hz * 4.5, 0.18, 37.0, 2.5),
        (root_hz * 6.0, 0.11, 43.0, 4.1),
    ]
    chunk_n = sr * 30
    shift_r = int(0.017 * sr)
    peak = 1e-6

    for s0 in range(0, n, chunk_n):
        s1 = min(n, s0 + chunk_n)
        t = np.arange(s0, s1, dtype=np.float64) / sr
        breath1 = (0.72 + 0.28 * np.sin(2.0 * np.pi * (t / 23.0) + 0.4)).astype(np.float32)
        breath2 = (0.68 + 0.32 * np.sin(2.0 * np.pi * (t / 31.0) + 1.9)).astype(np.float32)

        subL = (np.sin(2.0 * np.pi * root_hz * t) * breath1).astype(np.float32)
        subR = (np.sin(2.0 * np.pi * (root_hz * 1.0012) * t + 0.3) * breath1).astype(np.float32)

        padL = np.zeros(s1 - s0, dtype=np.float32)
        padR = np.zeros(s1 - s0, dtype=np.float32)
        for f, amp, period, ph0 in pad_freqs:
            w = ((0.52 + 0.48 * np.sin(2.0 * np.pi * (t / period) + ph0)) * amp).astype(np.float32)
            pm = 0.0014 * f * (period * 0.7) / (2.0 * np.pi) * np.cos(2.0 * np.pi * (t / (period * 0.7)) + ph0)
            padL += (np.sin(2.0 * np.pi * f * t - pm) * w).astype(np.float32)
            padR += (np.sin(2.0 * np.pi * (f * 1.0021) * t - pm) * w).astype(np.float32)

        idx_a = np.arange(s0, s1) % tile_len
        idx_r = (idx_a - shift_r) % tile_len
        air_l = air_tile[idx_a] * breath2 * 0.08
        air_r = air_tile[idx_r] * breath2 * 0.08

        chL = 0.48 * subL + 0.52 * padL + air_l
        chR = 0.48 * subR + 0.52 * padR + air_r
        st[s0:s1, 0] = chL
        st[s0:s1, 1] = chR
        peak = max(peak, float(np.max(np.abs(chL))), float(np.max(np.abs(chR))))

    fi = min(n // 4, int(2.5 * sr))
    fo = min(n // 4, int(3.0 * sr))
    st[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    st[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    st *= float(db_to_lin(gain_db) / peak)
    return st


def sidechain_duck(
    bed: np.ndarray,
    voice: np.ndarray,
    sr: int = SR_DEFAULT,
    duck_db: float = -10.5,
    threshold_db: float = -34.0,
    attack_ms: float = 40.0,
    release_ms: float = 360.0,
) -> np.ndarray:
    """Smooth broadcast RMS sidechain ducker so voiceover stays 100% crisp above Space Ambient."""
    n = min(len(bed), len(voice))
    v_mono = np.mean(np.abs(voice[:n]), axis=1) if voice.ndim == 2 else np.abs(voice[:n])
    hop = max(1, int(0.010 * sr))  # 10 ms blocks
    nb = n // hop
    blocks = np.sqrt(np.mean(v_mono[:nb * hop].reshape(nb, hop) ** 2, axis=1) + 1e-12)

    thresh = db_to_lin(threshold_db)
    min_gain = db_to_lin(duck_db)
    a_atk = math.exp(-hop / max(1.0, attack_ms * 0.001 * sr))
    a_rel = math.exp(-hop / max(1.0, release_ms * 0.001 * sr))

    gains = np.ones(nb, dtype=np.float32)
    cur = 1.0
    for b in range(nb):
        target = min_gain if blocks[b] > thresh else 1.0
        coeff = a_atk if target < cur else a_rel
        cur = coeff * cur + (1.0 - coeff) * target
        gains[b] = cur

    sample_gains = np.repeat(gains, hop)
    out = bed.copy()
    m = len(sample_gains)
    out[:m] *= sample_gains[:, None]
    if m < n:
        out[m:n] *= float(gains[-1])
    return out


# ---------------------------------------------------------------------------
# Master Documentary Mixer (with Built-In Anti-Repetition Gate)
# ---------------------------------------------------------------------------

def build_documentary_mix(
    voice_stereo: np.ndarray,
    sfx_events: list,
    sr: int = SR_DEFAULT,
    bgm_mode: str = "pure_waves",
    bgm_path: str = DEFAULT_BGM_PATH,
    bgm_rms_db: float = -27.5,
    ambient_gain_db: float = -16.0,
    duck_db: float = -6.5,
    ambient_root_hz: float = 55.0,
    ambient_seed: int = 42,
    fade_in_sec: float = 2.5,
    fade_out_sec: float = 3.0,
    voice_start_at_fade_in_end: bool = True,
    sfx_timestamps_relative_to_voice: bool = True,
    max_repeats_per_sfx: int = 3,
    min_gap_sec: float = 45.0,
    max_consecutive_same_family: int = 2,
    strict_diversity: bool = True,
) -> np.ndarray:
    """
    One-call documentary mix builder with DEFAULT looping Pure Waves background music
    and synchronized Fade-In / Fade-Out + Voice-Start-at-100%-Clarity:
      1. Prepends `fade_in_sec` (default 2.5s) before voiceover so audio fades in
         alongside the visual fade-in and voiceover starts STRICTLY when visual hits 100% clarity.
      2. Appends `fade_out_sec` (default 3.0s) after voiceover for smooth visual + audio fade-out.
      3. Loops `references/audio/pure_waves_bgm_10min.mp3` seamlessly across the entire video
         at a gentle, balanced level (`bgm_rms_db=-27.5` + `-6.5 dB` sidechain duck under speech)
         so it NEVER overpowers the narrator's voice.
      4. Mixes bespoke per-video custom SFX while enforcing the anti-repetition build gate.

    Each item in `sfx_events` is a dict:
      {
        "t": 12.4,                     # Exact timestamp in seconds (relative to voice start by default)
        "id": "glacier_ice_crack_01",  # Unique SFX identifier (tracked for anti-repetition!)
        "audio": stereo_f32_array,     # Custom synthesized numpy audio (OR use "path": "assets/sfx/...")
        "path": "...",                 # Optional path to custom per-video WAV file
        "family": "foley_ice",         # Optional broad family tag to prevent back-to-back spam
        "max_uses": 2,                 # Optional stricter cap for signature/impact/foley SFX
        "gain_db": -7.5,               # Optional gain in dB
        "pan": 0.1,                    # Optional stereo pan [-1, +1]
        "pitch": 0.0,                  # Optional pitch shift in semitones
        "reverse": False,              # Optional reverse playback
      }
    """
    voice_raw = ensure_stereo_f32(voice_stereo)
    audit_sfx_events(
        sfx_events,
        max_repeats_per_sfx=max_repeats_per_sfx,
        min_gap_sec=min_gap_sec,
        max_consecutive_same_family=max_consecutive_same_family,
        strict=strict_diversity,
    )

    fi = max(0.0, float(fade_in_sec))
    fo = max(0.0, float(fade_out_sec))
    fi_n = int(round(fi * sr))
    fo_n = int(round(fo * sr))

    if voice_start_at_fade_in_end:
        n_total = fi_n + len(voice_raw) + fo_n
        voice_st = np.zeros((n_total, 2), dtype=np.float32)
        voice_st[fi_n:fi_n + len(voice_raw)] = voice_raw
        sfx_shift = fi if sfx_timestamps_relative_to_voice else 0.0
    else:
        voice_st = voice_raw
        n_total = len(voice_st)
        sfx_shift = 0.0

    dur = n_total / float(sr)

    if bgm_mode == "pure_waves" and bgm_path and os.path.exists(bgm_path):
        bed = load_looped_bgm_bed(
            dur, bgm_path=bgm_path, sr=sr, target_rms_db=bgm_rms_db,
        )
    else:
        bed = generate_space_ambient_bed(
            dur, sr=sr, root_hz=ambient_root_hz, gain_db=ambient_gain_db, seed=ambient_seed
        )
    bed_ducked = sidechain_duck(bed, voice_st, sr=sr, duck_db=duck_db)

    sfx_bus = np.zeros((n_total, 2), dtype=np.float32)
    wav_cache = {}

    for idx, ev in enumerate(sfx_events):
        src = ev.get("audio")
        if src is None:
            src = ev.get("path")
        if src is None:
            raise ValueError(
                f"SFX event #{idx} (id='{_resolve_event_id(ev, idx)}') is missing both 'audio' and 'path'. "
                "Pre-made skill SFX libraries are disabled — generate custom SFX per video!"
            )
        place_custom_sfx(
            sfx_bus,
            time_sec=float(ev["t"]) + sfx_shift,
            audio_or_path=src,
            gain_db=float(ev.get("gain_db", -7.5)),
            pitch_semitones=float(ev.get("pitch", 0.0)),
            pan=float(ev.get("pan", 0.0)),
            reverse=bool(ev.get("reverse", False)),
            sr=sr,
            wav_cache=wav_cache,
        )

    mix = voice_st + bed_ducked + sfx_bus

    # Silky cosine-squared Master Audio Fade-In & Fade-Out synchronized with video Fade-In / Fade-Out
    if fi_n > 1 and fi_n < n_total:
        w_in = (np.sin(np.linspace(0.0, 0.5 * math.pi, fi_n, dtype=np.float32)) ** 2)[:, None]
        mix[:fi_n] *= w_in
    if fo_n > 1 and fo_n < n_total:
        w_out = (np.sin(np.linspace(0.5 * math.pi, 0.0, fo_n, dtype=np.float32)) ** 2)[:, None]
        mix[-fo_n:] *= w_out

    # Transparent soft-clip safety ceiling at -0.8 dBFS
    peak = float(np.max(np.abs(mix))) + 1e-12
    if peak > 0.91:
        mix = np.tanh(mix / peak * 1.15) / math.tanh(1.15) * 0.91
    return mix.astype(np.float32)
