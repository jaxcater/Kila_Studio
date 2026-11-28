"""Gemini 3.8 Flash / 2.5 TTS Engine with smart long-form chunking, retries, and FFmpeg stitching."""

import io
import os
import re
import subprocess
import time
import wave
from typing import Callable, Dict, List, Optional, Tuple

from .config_store import get_effective_tts_model, resolve_ffmpeg_exe
from .constants import DEFAULT_VOICE_TEST_TEXT, PREVIEW_DIR


LogFn = Callable[[str, str], None]


def _default_log(level: str, msg: str) -> None:
    print(f"[{level.upper()}] {msg}")


def extract_spoken_script(raw_text: str) -> str:
    """
    Extract strictly the spoken narration from a KÌ LẠ Google AI Studio script file.
    Handles files formatted like:
      # STYLE INSTRUCTIONS ...
      ---
      # SCRIPT VOICEOVER ...
      <actual narration with <short pause> tags>
    """
    text = (raw_text or "").replace("\r\n", "\n").strip()
    if not text:
        return ""

    # Locate the SCRIPT VOICEOVER header if present
    marker = re.search(r"^#+\s*.*SCRIPT\s+VOICEOVER.*$", text, flags=re.IGNORECASE | re.MULTILINE)
    if marker:
        text = text[marker.end():].strip()
    else:
        # Remove leading STYLE INSTRUCTIONS block if separated by ---
        if re.match(r"^#+\s*STYLE\s+INSTRUCTIONS", text, flags=re.IGNORECASE):
            parts = re.split(r"\n-{3,}\n", text, maxsplit=1)
            if len(parts) == 2:
                text = parts[1].strip()

    # Strip any trailing markdown metadata dividers or pure heading lines (preserve <...> tags!)
    cleaned_lines: List[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if re.match(r"^#{1,6}\s+", stripped):
            continue
        if re.match(r"^-{3,}$", stripped) or re.match(r"^\*{3,}$", stripped):
            continue
        cleaned_lines.append(line)

    result = "\n".join(cleaned_lines)
    result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result


def count_spoken_words(text: str) -> int:
    no_tags = re.sub(r"<[^>]+>", " ", text or "")
    return len(re.findall(r"\S+", no_tags))


def split_script_into_chunks(script_text: str, max_words: int = 720, max_chars: int = 5200) -> List[str]:
    """
    Split a long (~15 min / ~2,000 word) Vietnamese narration script into semantic paragraph chunks.
    Each chunk stays safely around 4.5-6 minutes (~720 words), well under Gemini 3.8 Flash TTS's
    16,384 audio output token (~10.9 min) hard ceiling per request.
    """
    body = extract_spoken_script(script_text)
    if not body:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    chunks: List[str] = []
    current_paras: List[str] = []
    current_words = 0
    current_chars = 0

    def _flush() -> None:
        nonlocal current_paras, current_words, current_chars
        if current_paras:
            chunks.append("\n\n".join(current_paras))
            current_paras = []
            current_words = 0
            current_chars = 0

    for para in paragraphs:
        p_words = count_spoken_words(para)
        p_chars = len(para)

        # If a single giant paragraph exceeds limit, split by sentences
        if p_words > max_words or p_chars > max_chars:
            _flush()
            sentences = re.split(r"(?<=[.!?…])\s+", para)
            sub: List[str] = []
            sw, sc = 0, 0
            for sent in sentences:
                w = count_spoken_words(sent)
                c = len(sent)
                if sub and (sw + w > max_words or sc + c > max_chars):
                    chunks.append(" ".join(sub).strip())
                    sub, sw, sc = [sent], w, c
                else:
                    sub.append(sent)
                    sw += w
                    sc += c
            if sub:
                chunks.append(" ".join(sub).strip())
            continue

        if current_paras and (current_words + p_words > max_words or current_chars + p_chars > max_chars):
            _flush()

        current_paras.append(para)
        current_words += p_words
        current_chars += p_chars

    _flush()
    return chunks


def _parse_pcm_rate(mime_type: str, default_rate: int = 24000) -> int:
    m = re.search(r"rate=(\d+)", mime_type or "", flags=re.IGNORECASE)
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            pass
    return default_rate


def _save_audio_bytes_as_wav(audio_bytes: bytes, mime_type: str, out_wav: str) -> None:
    """Write returned audio payload (WAV, raw PCM L16, or MP3/OGG) cleanly to a WAV file."""
    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    mime = (mime_type or "").lower()

    # Already RIFF WAV
    if audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        with open(out_wav, "wb") as f:
            f.write(audio_bytes)
        return

    # Encoded MP3 / OGG / FLAC -> convert to WAV via FFmpeg
    if (
        "mp3" in mime
        or "mpeg" in mime
        or "ogg" in mime
        or "opus" in mime
        or "flac" in mime
        or audio_bytes[:3] == b"ID3"
        or audio_bytes[:4] == b"OggS"
    ):
        ffmpeg = resolve_ffmpeg_exe()
        if not ffmpeg:
            raise RuntimeError("Không tìm thấy FFmpeg để giải mã audio trả về từ Gemini TTS.")
        ext = ".mp3" if ("mp3" in mime or "mpeg" in mime or audio_bytes[:3] == b"ID3") else ".ogg"
        tmp_in = out_wav + ext
        with open(tmp_in, "wb") as f:
            f.write(audio_bytes)
        try:
            proc = subprocess.run(
                [ffmpeg, "-y", "-i", tmp_in, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", out_wav],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg decode failed: {proc.stderr[-300:]}")
        finally:
            if os.path.exists(tmp_in):
                os.remove(tmp_in)
        return

    # Raw 16-bit signed little-endian PCM (default Gemini TTS output: audio/L16;codec=pcm;rate=24000)
    rate = _parse_pcm_rate(mime, default_rate=24000)
    # Ensure even byte length for 16-bit samples
    if len(audio_bytes) % 2 == 1:
        audio_bytes = audio_bytes[:-1]
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(audio_bytes)


def get_wav_duration(wav_path: str) -> float:
    try:
        with wave.open(wav_path, "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            return frames / float(rate) if rate > 0 else 0.0
    except Exception:
        return 0.0


def _build_voice_config(types_mod, voice_mode: str, voice_name: str, custom_voice_id: str):
    if voice_mode == "custom" and custom_voice_id.strip():
        return types_mod.VoiceConfig(voice=custom_voice_id.strip())
    return types_mod.VoiceConfig(
        prebuilt_voice_config=types_mod.PrebuiltVoiceConfig(
            voice_name=(voice_name or "Charon").strip()
        )
    )


def _is_v3_tts_model(model_id: str) -> bool:
    m = (model_id or "").lower()
    return "3.8" in m or "3.5" in m or "3.0" in m or "gemini-3" in m


def synthesize_single_chunk(
    api_key: str,
    model_id: str,
    text_chunk: str,
    style_instruction: str,
    voice_mode: str,
    voice_name: str,
    custom_voice_id: str,
    out_wav: str,
    log: LogFn = _default_log,
    max_retries: int = 4,
    stop_event=None,
) -> float:
    """Call Gemini TTS API for one chunk with automatic retries and 3.8/2.5 style handling."""
    from google import genai
    from google.genai import types

    if not api_key or not api_key.strip():
        raise ValueError("Chưa nhập Gemini API Key trong phần Cấu hình.")

    client = genai.Client(api_key=api_key.strip(), http_options={"api_version": "v1beta"})
    voice_cfg = _build_voice_config(types, voice_mode, voice_name, custom_voice_id)
    speech_cfg = types.SpeechConfig(voice_config=voice_cfg)
    use_speech_metadata = _is_v3_tts_model(model_id) and bool((style_instruction or "").strip())

    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        if stop_event is not None and stop_event.is_set():
            raise InterruptedError("Đã dừng quá trình tạo voice theo yêu cầu.")
        try:
            if use_speech_metadata:
                contents = [
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(
                                text=text_chunk,
                                speech_metadata=types.SpeechMetadata(style=style_instruction.strip()),
                            )
                        ],
                    )
                ]
            else:
                if (style_instruction or "").strip():
                    prompt_text = f"Đọc đoạn văn sau theo phong cách: {style_instruction.strip()}\n\n{text_chunk}"
                else:
                    prompt_text = text_chunk
                contents = prompt_text

            config = types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=speech_cfg,
            )

            response = client.models.generate_content(
                model=model_id.strip(),
                contents=contents,
                config=config,
            )

            audio_chunks: List[bytes] = []
            detected_mime = "audio/L16;codec=pcm;rate=24000"
            if response and getattr(response, "candidates", None):
                for cand in response.candidates:
                    content = getattr(cand, "content", None)
                    parts = getattr(content, "parts", None) or []
                    for part in parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            audio_chunks.append(inline.data)
                            if getattr(inline, "mime_type", None):
                                detected_mime = inline.mime_type

            if not audio_chunks:
                raise RuntimeError("Gemini TTS không trả về dữ liệu audio (candidates/inline_data trống).")

            raw_audio = b"".join(audio_chunks)
            _save_audio_bytes_as_wav(raw_audio, detected_mime, out_wav)
            dur = get_wav_duration(out_wav)
            if dur < 0.3:
                raise RuntimeError(f"Audio trả về quá ngắn ({dur:.2f}s).")
            return dur

        except Exception as exc:
            last_err = exc
            err_str = str(exc)
            # If a model rejects speech_metadata specifically, automatically fall back to prompt style
            if use_speech_metadata and any(k in err_str.lower() for k in ("speech_metadata", "speechmetadata", "unknown name")):
                log("warn", "Model không hỗ trợ speech_metadata trực tiếp, tự chuyển sang truyền Style Instruction trong prompt...")
                use_speech_metadata = False
                continue

            if attempt < max_retries:
                wait_sec = min(60, 4 * (2 ** (attempt - 1)))
                if "429" in err_str or "quota" in err_str.lower() or "resource_exhausted" in err_str.lower():
                    wait_sec = max(wait_sec, 25)
                log("warn", f"Lỗi gọi Gemini TTS (lần {attempt}/{max_retries}): {err_str[:220]} — thử lại sau {wait_sec}s...")
                for _ in range(wait_sec):
                    if stop_event is not None and stop_event.is_set():
                        raise InterruptedError("Đã dừng quá trình tạo voice theo yêu cầu.")
                    time.sleep(1)
            else:
                break

    raise RuntimeError(f"Tạo voice Gemini TTS thất bại sau {max_retries} lần thử: {last_err}")


def stitch_wav_chunks_ffmpeg(
    chunk_paths: List[str],
    output_wav: str,
    pause_sec: float = 0.45,
    log: LogFn = _default_log,
) -> float:
    """Concatenate chunk WAVs smoothly into a single 48 kHz stereo PCM WAV with gentle paragraph pauses."""
    if not chunk_paths:
        raise ValueError("Không có đoạn audio nào để nối.")

    ffmpeg = resolve_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("Không tìm thấy FFmpeg để nối các đoạn audio.")

    os.makedirs(os.path.dirname(output_wav), exist_ok=True)
    pause_sec = max(0.0, min(2.0, float(pause_sec)))

    if len(chunk_paths) == 1:
        cmd = [
            ffmpeg, "-y", "-i", chunk_paths[0],
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            output_wav,
        ]
    else:
        # Build filter_complex inserting clean 48kHz silence between chunks
        inputs: List[str] = []
        filter_parts: List[str] = []
        concat_streams: List[str] = []
        for idx, cp in enumerate(chunk_paths):
            inputs.extend(["-i", cp])
            filter_parts.append(f"[{idx}:a]aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo[c{idx}]")
            concat_streams.append(f"[c{idx}]")
            if idx < len(chunk_paths) - 1 and pause_sec > 0.01:
                filter_parts.append(
                    f"aevalsrc=0:channel_layout=stereo:sample_rate=48000:duration={pause_sec:.3f}[sil{idx}]"
                )
                concat_streams.append(f"[sil{idx}]")

        total_segments = len(concat_streams)
        filter_parts.append(f"{''.join(concat_streams)}concat=n={total_segments}:v=0:a=1[outa]")
        filter_complex = ";".join(filter_parts)

        cmd = [
            ffmpeg, "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[outa]",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            output_wav,
        ]

    log("info", f"Đang ghép {len(chunk_paths)} đoạn audio bằng FFmpeg (48kHz Stereo WAV)...")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg nối audio thất bại: {proc.stderr[-400:]}")

    total_dur = get_wav_duration(output_wav)
    log("ok", f"Hoàn tất file voice tổng: {os.path.basename(output_wav)} ({total_dur / 60:.2f} phút / {total_dur:.1f}s)")
    return total_dur


def synthesize_full_script(
    script_text: str,
    output_wav: str,
    chunks_dir: str,
    cfg: Dict[str, object],
    log: LogFn = _default_log,
    progress_cb: Optional[Callable[[int, int], None]] = None,
    stop_event=None,
) -> Tuple[float, List[str]]:
    """
    End-to-end TTS synthesis for a flexible 10–25 minute documentary script:
    1. Cleanly extracts spoken body + inline tags
    2. Splits into safe chunks (~5 min each, under the ~10.9 min ceiling)
    3. Synthesizes each chunk (reuses cached valid chunks on checkpoint resume!)
    4. Stitches seamlessly via FFmpeg into 48 kHz Stereo WAV
    """
    model_id = get_effective_tts_model(cfg)  # type: ignore[arg-type]
    api_key = str(cfg.get("api_key") or "").strip()
    voice_mode = str(cfg.get("voice_mode") or "prebuilt")
    voice_name = str(cfg.get("voice_name") or "Charon")
    custom_voice_id = str(cfg.get("custom_voice_id") or "")
    style_instruction = str(cfg.get("style_instruction") or "")
    max_words = int(cfg.get("chunk_max_words") or 720)
    pause_sec = float(cfg.get("chunk_pause_sec") or 0.45)

    chunks = split_script_into_chunks(script_text, max_words=max_words)
    if not chunks:
        raise ValueError("Kịch bản trống — không tìm thấy nội dung lời thoại để đọc.")

    os.makedirs(chunks_dir, exist_ok=True)
    total_words = sum(count_spoken_words(c) for c in chunks)
    log(
        "info",
        f"Bắt đầu Gemini TTS ({model_id} | giọng: {custom_voice_id if voice_mode == 'custom' else voice_name}) "
        f"— {total_words} từ, tự động chia thành {len(chunks)} đoạn an toàn dưới ngưỡng 10.9 phút.",
    )

    chunk_files: List[str] = []
    for idx, chunk_text in enumerate(chunks, start=1):
        if stop_event is not None and stop_event.is_set():
            raise InterruptedError("Đã dừng tạo voice theo yêu cầu.")

        chunk_wav = os.path.join(chunks_dir, f"chunk_{idx:02d}.wav")
        chunk_txt = os.path.join(chunks_dir, f"chunk_{idx:02d}.txt")
        with open(chunk_txt, "w", encoding="utf-8") as f:
            f.write(chunk_text)

        # Resume support: reuse existing valid chunk
        if os.path.exists(chunk_wav) and get_wav_duration(chunk_wav) > 2.0:
            dur = get_wav_duration(chunk_wav)
            log("info", f"Đoạn {idx}/{len(chunks)} đã có sẵn ({dur:.1f}s) — bỏ qua gọi lại API.")
            chunk_files.append(chunk_wav)
            if progress_cb:
                progress_cb(idx, len(chunks))
            continue

        c_words = count_spoken_words(chunk_text)
        log("info", f"Đang gen đoạn {idx}/{len(chunks)} ({c_words} từ)...")
        dur = synthesize_single_chunk(
            api_key=api_key,
            model_id=model_id,
            text_chunk=chunk_text,
            style_instruction=style_instruction,
            voice_mode=voice_mode,
            voice_name=voice_name,
            custom_voice_id=custom_voice_id,
            out_wav=chunk_wav,
            log=log,
            stop_event=stop_event,
        )
        log("ok", f"Xong đoạn {idx}/{len(chunks)} ({dur:.1f}s)")
        chunk_files.append(chunk_wav)
        if progress_cb:
            progress_cb(idx, len(chunks))

        # Polite spacing between chunks for Free Tier RPM friendliness
        if idx < len(chunks):
            time.sleep(2.0)

    total_dur = stitch_wav_chunks_ffmpeg(chunk_files, output_wav, pause_sec=pause_sec, log=log)
    return total_dur, chunk_files


def test_gemini_api_key(api_key: str) -> Dict[str, object]:
    """Verify Gemini API key and check which TTS models are accessible."""
    from google import genai

    key = (api_key or "").strip()
    if not key:
        return {"ok": False, "message": "Vui lòng nhập API Key trước khi kiểm tra."}
    try:
        client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
        tts_models: List[str] = []
        total = 0
        for m in client.models.list():
            total += 1
            name = getattr(m, "name", "") or ""
            short = name.replace("models/", "")
            if "tts" in short.lower():
                tts_models.append(short)
        return {
            "ok": True,
            "message": f"Kết nối thành công! Tìm thấy {total} model ({len(tts_models)} model TTS).",
            "tts_models": sorted(tts_models),
        }
    except Exception as exc:
        return {"ok": False, "message": f"Lỗi kết nối API: {exc}"}


def synthesize_voice_preview(cfg: Dict[str, object], sample_text: Optional[str] = None) -> Dict[str, object]:
    """Generate a quick preview WAV so the user can audition exact model + voice + style in the app."""
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    model_id = get_effective_tts_model(cfg)  # type: ignore[arg-type]
    filename = f"preview_{int(time.time())}.wav"
    out_wav = os.path.join(PREVIEW_DIR, filename)

    # Keep preview folder tidy (keep latest 5)
    try:
        old = sorted(
            [os.path.join(PREVIEW_DIR, f) for f in os.listdir(PREVIEW_DIR) if f.endswith(".wav")],
            key=os.path.getmtime,
        )
        for p in old[:-5]:
            os.remove(p)
    except Exception:
        pass

    text = (sample_text or "").strip() or DEFAULT_VOICE_TEST_TEXT
    dur = synthesize_single_chunk(
        api_key=str(cfg.get("api_key") or ""),
        model_id=model_id,
        text_chunk=text,
        style_instruction=str(cfg.get("style_instruction") or ""),
        voice_mode=str(cfg.get("voice_mode") or "prebuilt"),
        voice_name=str(cfg.get("voice_name") or "Charon"),
        custom_voice_id=str(cfg.get("custom_voice_id") or ""),
        out_wav=out_wav,
        max_retries=2,
    )
    return {
        "ok": True,
        "filename": filename,
        "url": f"/api/preview-audio/{filename}",
        "duration_sec": round(dur, 2),
        "model": model_id,
        "voice": cfg.get("custom_voice_id") if cfg.get("voice_mode") == "custom" else cfg.get("voice_name"),
    }
