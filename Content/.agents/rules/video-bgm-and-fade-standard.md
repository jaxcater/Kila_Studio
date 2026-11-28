# Mandatory Default Background Music (Pure Waves) & Synchronized Video/Audio Fade-In / Fade-Out Standard

Áp dụng **BẮT BUỘC & MẶC ĐỊNH** cho **MỌI VIDEO** được dựng trong workspace này (trừ khi người dùng chỉ định rõ ràng muốn đổi nhạc nền hoặc tắt fade).

---

## 1. Nhạc Nền Mặc Định (Default Looping Background Music)

- **File nhạc nền chuẩn đã nạp sẵn trong `.agents`**:
  - `.agents/skills/edit-2d-animation/references/audio/pure_waves_bgm_10min.mp3`
  - Hằng số trong code: `DEFAULT_BGM_PATH` tại `.agents/skills/edit-2d-animation/scripts/sfx_engine.py`
  - Đặc tính: Bản nhạc thiền thư giãn 10 phút (`48 kHz`, Stereo, `320 kbps`, tự tổng hợp 100% bằng DSP — không dính bản quyền bản ghi âm).
- **Quy tắc lặp vô hạn không mối nối (Seamless Looping)**:
  - Dù video dài 1 phút, 10 phút, 15 phút hay 30 phút, luôn dùng `load_looped_bgm_bed(...)` hoặc `build_documentary_mix(..., bgm_mode="pure_waves")`.
  - Engine tự động cắt bỏ đoạn fade đầu/cuối của bản 10 phút gốc (`trim_in_sec=12.0`, `trim_out_sec=18.0`) và nối lặp liên tục bằng **crossfade năng lượng đều `6.0 giây`** (`sin/cos` equal-power) để không bao giờ bị hụt tiếng hay lộ điểm nối.
- **Quy tắc âm lượng vừa đủ — TUYỆT ĐỐI KHÔNG ÁT TIẾNG VOICE**:
  - Mức nền chuẩn khi không có lời đọc: **`bgm_rms_db = -27.5 dBFS`** (ấm áp, thư giãn rõ ràng ở đoạn mở đầu, khoảng nghỉ và kết thúc).
  - Tự động **sidechain ducking (`duck_db = -6.5 dB`)** theo đường bao RMS giọng đọc (`attack=40ms`, `release=360ms`) → khi người dẫn chuyện đang nói, nhạc nền tự hạ mượt xuống khoảng **`-34 dBFS`** (nhỏ hơn giọng đọc ~18–20 dB), đảm bảo giọng đọc luôn sắc nét 100%, không bao giờ bị nhạc nền lấn át.

---

## 2. Hiệu Ứng Fade-In & Fade-Out Đồng Bộ Hình Ảnh + Âm Thanh (Voice Bắt Đầu Khi Hình Rõ 100%)

Mọi video phải tuân thủ chính xác trục thời gian 3 giai đoạn từ `compute_video_fade_timeline(voice_dur_sec, fade_in_sec=2.5, fade_out_sec=3.0)`:

| Giai đoạn | Khoảng thời gian | Hình ảnh (`apply_video_fade_in_out`) | Âm thanh (`build_documentary_mix`) | Giọng đọc (Voiceover) |
|---|---|---|---|---|
| **1. FADE-IN** | `0.0s → 2.5s` | Rõ dần mượt từ nền đen tuyền (`0% → 100%`, đường cong `sin²`). Cảnh mở đầu & nhân vật vẫn chuyển động sống động. | Nhạc nền Pure Waves tăng âm lượng dần mượt (`0% → 100%`, đường cong `sin²`). | **IM LẶNG 100%** (chưa phát). |
| **2. NỘI DUNG CHÍNH** | `2.5s → 2.5s + voice_dur` | Rõ 100% sắc nét (`black_alpha = 0.0`). Mọi mốc cắt cảnh & phụ đề dùng `t_voice = t - 2.5`. | Nhạc nền lặp liên tục, tự động duck xuống `-34 dBFS` dưới voice + SFX riêng của video. | **BẮT ĐẦU CHÍNH XÁC TẠI `t = 2.5s`** (ngay khoảnh khắc hình ảnh rõ 100%) cho tới hết bài đọc. |
| **3. FADE-OUT** | `voice_end → total_dur` (`3.0s`) | Tối dần mượt về nền đen tuyền (`100% → 0%`, đường cong `cos²`). Cảnh kết vẫn chuyển động nhẹ. | Nhạc nền giảm âm lượng dần mượt về im lặng (`100% → 0%`, đường cong `cos²`). | Đã kết thúc hoàn toàn. |

> **Lưu ý cấu hình thời lượng Fade**: Mặc định `fade_in_sec = 2.5` (cho phép tinh chỉnh trong khoảng `2.0–3.5s` theo nhịp phim) và `fade_out_sec = 3.0` (cho phép `2.5–4.0s`). **Bắt buộc** giá trị `fade_in_sec` và `fade_out_sec` truyền vào `build_documentary_mix(...)` và `apply_video_fade_in_out(...)` phải **trùng khớp 100%**.

---

## 3. Code Mẫu Chuẩn Khi Dựng Video (Copy-Paste Trực Tiếp)

```python
import os, sys, subprocess
import numpy as np

_ENG_DIR = os.path.abspath(os.path.join(".agents", "skills", "edit-2d-animation", "scripts"))
if _ENG_DIR not in sys.path:
    sys.path.insert(0, _ENG_DIR)

from sfx_engine import (
    SR_DEFAULT, DEFAULT_BGM_PATH,
    load_audio_stereo, save_wav_stereo,
    compute_video_fade_timeline, build_documentary_mix,
)
from environment_engine import make_surface, apply_video_fade_in_out

# 1. Đọc file voiceover gốc & tính trục thời gian tổng có Fade-In / Fade-Out
FADE_IN_SEC = 2.5
FADE_OUT_SEC = 3.0

voice_stereo = load_audio_stereo("voiceover.wav", target_sr=SR_DEFAULT)
voice_dur_sec = len(voice_stereo) / float(SR_DEFAULT)
tl = compute_video_fade_timeline(voice_dur_sec, fade_in_sec=FADE_IN_SEC, fade_out_sec=FADE_OUT_SEC)
TOTAL_DUR = tl["total_dur_sec"]  # = FADE_IN_SEC + voice_dur_sec + FADE_OUT_SEC

# 2. Mix âm thanh: Nhạc nền Pure Waves tự lặp + Fade-In/Out + Voice bắt đầu đúng tại t = FADE_IN_SEC
# Lưu ý: các mốc `t` trong `sfx_events` là mốc theo file voice gốc (tự động cộng +FADE_IN_SEC!)
master_audio = build_documentary_mix(
    voice_stereo,
    sfx_events=sfx_events,
    sr=SR_DEFAULT,
    bgm_mode="pure_waves",
    bgm_path=DEFAULT_BGM_PATH,
    bgm_rms_db=-27.5,
    duck_db=-6.5,
    fade_in_sec=FADE_IN_SEC,
    fade_out_sec=FADE_OUT_SEC,
    voice_start_at_fade_in_end=True,
    sfx_timestamps_relative_to_voice=True,
    max_repeats_per_sfx=3,
    min_gap_sec=45.0,
    strict_diversity=True,
)
save_wav_stereo("master_mix.wav", master_audio, sr=SR_DEFAULT)

# 3. Trong vòng lặp render từng frame (0 .. int(TOTAL_DUR * FPS)):
#    - t       = frame_idx / FPS               (thời gian video tổng)
#    - t_voice = t - FADE_IN_SEC               (thời gian giọng đọc: âm trong lúc Fade-In, 0.0 khi hình rõ 100%!)
#    - Vẽ bối cảnh + nhân vật sống động ngay từ t = 0.0 (để hình hiện dần mượt mà)
#    - Phụ đề & cắt cảnh theo voice chỉ chạy khi t_voice >= 0.0 (và giữ cảnh cuối khi t_voice > voice_dur_sec)
#    - Vẽ watermark KÌ LẠ ở góc trên-phải
#    - CUỐI CÙNG của mỗi frame, BẮT BUỘC gọi:
#      apply_video_fade_in_out(ctx, t=t, total_dur=TOTAL_DUR, fade_in_sec=FADE_IN_SEC, fade_out_sec=FADE_OUT_SEC)
```

---

## 4. Checklist Tự Kiểm Định Bắt Buộc Trước Khi Xuất Bản Video

1. **Kiểm tra nhạc nền**: Xác nhận `.agents/skills/edit-2d-animation/references/audio/pure_waves_bgm_10min.mp3` được nạp và lặp xuyên suốt 100% thời lượng video, không bị đứt quãng, không át tiếng người đọc (`RMS nhạc dưới voice ≈ -34 dBFS`).
2. **Kiểm tra Fade-In & mốc vào Voice**:
   - Frame tại `t = 0.0s`: đen hoàn toàn (`alpha = 1.0`).
   - Frame tại `t = fade_in_sec * 0.5`: hình ảnh hiện rõ 50%, nhạc nền đang lên dần, **chưa có tiếng voice và chưa hiện phụ đề câu 1**.
   - Frame tại `t = fade_in_sec`: hình ảnh rõ **100%** (`alpha = 0.0`), **đúng khoảnh khắc tiếng voice & phụ đề bắt đầu**.
3. **Kiểm tra Fade-Out**:
   - Sau `t = fade_in_sec + voice_dur_sec`, tiếng voice đã dứt hoàn toàn; trong `fade_out_sec` cuối cùng, hình ảnh tối dần mượt về đen hoàn toàn đồng bộ với nhạc nền nhỏ dần về im lặng.
