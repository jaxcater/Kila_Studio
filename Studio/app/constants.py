"""Shared constants, defaults, voice catalog, and stage definitions for KÌ LẠ Studio."""

import os

APP_NAME = "KÌ LẠ Studio"
APP_SUBTITLE = "Phòng dựng phim tài liệu 2D tự động"
DEFAULT_PORT = 8765

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
RUNS_DIR = os.path.join(DATA_DIR, "runs")
PREVIEW_DIR = os.path.join(DATA_DIR, "previews")
WEB_DIR = os.path.join(os.path.dirname(__file__), "web")

DEFAULT_CONTENT_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "Content"))
DEFAULT_VIDEOS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Kila_Video")
DEFAULT_AGY_EXE = r"C:\Users\Jax\.gemini\bin\agy.exe"
DEFAULT_OAUTH_ACCOUNT_ID = "acc_default_oauth"

DEFAULT_MIN_DURATION_MIN = 10
DEFAULT_MAX_DURATION_MIN = 25
HARD_MAX_DURATION_MIN = 25

DEFAULT_STYLE_INSTRUCTION = (
    "Giọng nam trẻ trung, khoảng 19-25 tuổi, chất giọng trung trầm, ấm, sáng nét, "
    "giàu năng lượng kể chuyện và lôi cuốn. Mang phong cách người dẫn chuyện YouTube "
    "khám phá bí ẩn, tâm lý và khoa học với nhịp dẫn dắt sắc bén, không để người nghe "
    "buồn ngủ. Tốc độ đọc nhanh vừa phải và linh hoạt khoảng 1.02–1.08x: đi nhanh gọn, "
    "dứt khoát qua các chuỗi sự kiện hoặc câu ngắn dồn dập, và chủ động hãm nhịp nhấn "
    "từng chữ ở những câu chốt bất ngờ hoặc câu hỏi lật ngược. Phát âm tiếng Việt rõ "
    "ràng, ngắt nghỉ ngắn gọn dứt khoát (tránh kéo dài hơi nghỉ lê thê), ngữ điệu có "
    "lên xuống rõ rệt giữa tò mò, nghi vấn và bùng nổ nhận thức — tuyệt đối không đọc "
    "đều đều ngang ngang như phát thanh viên cũ hay robot."
)

DEFAULT_VOICE_TEST_TEXT = (
    "Có lẽ bạn từng trải qua khoảnh khắc này ít nhất một lần. <short pause> "
    "Bạn ở một mình trong căn phòng yên tĩnh, đèn dịu xuống, mọi thứ bất động. "
    "Bất chợt, một cảm giác rõ ràng trỗi dậy ngay sau gáy: trong phòng không chỉ có mình bạn."
)

TTS_MODELS = [
    {
        "id": "gemini-3.8-flash-tts",
        "label": "Gemini 3.8 Flash TTS (Khuyên dùng)",
        "note": "Hỗ trợ speech_metadata + thẻ biểu cảm <short pause>, <whispers>, <sigh>...",
        "supports_speech_metadata": True,
    },
    {
        "id": "gemini-3.8-flash-lite-tts",
        "label": "Gemini 3.8 Flash Lite TTS",
        "note": "Bản nhẹ tốc độ cao, tối ưu chi phí cho sản xuất hàng loạt",
        "supports_speech_metadata": True,
    },
    {
        "id": "gemini-2.5-flash-preview-tts",
        "label": "Gemini 2.5 Flash Preview TTS",
        "note": "Dòng 2.5 Flash TTS truyền thống (gửi style trong prompt)",
        "supports_speech_metadata": False,
    },
    {
        "id": "gemini-2.5-pro-preview-tts",
        "label": "Gemini 2.5 Pro Preview TTS",
        "note": "Dòng 2.5 Pro TTS biểu cảm sâu hơn",
        "supports_speech_metadata": False,
    },
]

GEMINI_VOICES = [
    {"id": "Enzo", "gender": "Nam", "tone": "Sắc nét, cuốn hút · Tông trầm (Storyteller 3.8)", "recommended": True},
    {"id": "Riko", "gender": "Nam", "tone": "Tự tin, rõ ràng · Tông sâu (Storyteller 3.8)", "recommended": True},
    {"id": "Sami", "gender": "Nam", "tone": "Điềm tĩnh, tự tin · Tông trầm (Storyteller 3.8)", "recommended": True},
    {"id": "Zali", "gender": "Nữ", "tone": "Ấm áp, đồng cảm · Tông trung (Storyteller 3.8)", "recommended": False},
    {"id": "Fola", "gender": "Nam", "tone": "Kể chuyện tự nhiên (Storyteller 3.8)", "recommended": False},
    {"id": "Charon", "gender": "Nam", "tone": "Điềm tĩnh, sâu lắng, hợp phim tài liệu", "recommended": True},
    {"id": "Orus", "gender": "Nam", "tone": "Trung trầm, rõ ràng, tự tin", "recommended": True},
    {"id": "Fenrir", "gender": "Nam", "tone": "Trung trầm ấm, có lực, cuốn hút", "recommended": True},
    {"id": "Puck", "gender": "Nam", "tone": "Trẻ trung, linh hoạt, gần gũi", "recommended": True},
    {"id": "Alnilam", "gender": "Nam", "tone": "Vững vàng, mạch lạc", "recommended": False},
    {"id": "Enceladus", "gender": "Nam", "tone": "Nhẹ nhàng, hơi thở tự nhiên", "recommended": False},
    {"id": "Iapetus", "gender": "Nam", "tone": "Rõ chữ, sắc nét", "recommended": False},
    {"id": "Umbriel", "gender": "Nam", "tone": "Trầm ấm, thư thái", "recommended": False},
    {"id": "Algieba", "gender": "Nam", "tone": "Mượt mà, kể chuyện tốt", "recommended": False},
    {"id": "Algenib", "gender": "Nam", "tone": "Hơi khàn nhẹ, có chiều sâu", "recommended": False},
    {"id": "Achird", "gender": "Nam", "tone": "Thân thiện, dễ nghe", "recommended": False},
    {"id": "Schedar", "gender": "Nam", "tone": "Đều nhịp, điềm đạm", "recommended": False},
    {"id": "Rasalgethi", "gender": "Nam", "tone": "Giàu thông tin, thuyết minh", "recommended": False},
    {"id": "Sadaltager", "gender": "Nam", "tone": "Am hiểu, trí thức", "recommended": False},
    {"id": "Sadachbia", "gender": "Nam", "tone": "Sống động, tự nhiên", "recommended": False},
    {"id": "Zubenelgenubi", "gender": "Nam", "tone": "Tự nhiên, đời thường", "recommended": False},
    {"id": "Kore", "gender": "Nữ", "tone": "Rõ ràng, tự tin, dứt khoát", "recommended": False},
    {"id": "Zephyr", "gender": "Nữ", "tone": "Sáng, trong trẻo", "recommended": False},
    {"id": "Aoede", "gender": "Nữ", "tone": "Nhẹ nhàng, truyền cảm", "recommended": False},
    {"id": "Leda", "gender": "Nữ", "tone": "Trẻ trung, mềm mại", "recommended": False},
    {"id": "Autonoe", "gender": "Nữ", "tone": "Sáng ấm, tự nhiên", "recommended": False},
    {"id": "Callirrhoe", "gender": "Nữ", "tone": "Dễ chịu, thư giãn", "recommended": False},
    {"id": "Despina", "gender": "Nữ", "tone": "Mượt mà, đều giọng", "recommended": False},
    {"id": "Erinome", "gender": "Nữ", "tone": "Rõ nét, chuẩn phát âm", "recommended": False},
    {"id": "Gacrux", "gender": "Nữ", "tone": "Trưởng thành, trầm tĩnh", "recommended": False},
    {"id": "Laomedeia", "gender": "Nữ", "tone": "Tươi tắn, có nhịp", "recommended": False},
    {"id": "Pulcherrima", "gender": "Nữ", "tone": "Rõ ràng, hướng về phía trước", "recommended": False},
    {"id": "Sulafat", "gender": "Nữ", "tone": "Ấm áp, gần gũi", "recommended": False},
    {"id": "Vindemiatrix", "gender": "Nữ", "tone": "Êm dịu, điềm tĩnh", "recommended": False},
    {"id": "Achernar", "gender": "Nữ", "tone": "Mềm nhẹ, sâu lắng", "recommended": False},
]

DEFAULT_AGENT_MODELS = [
    {"id": "gemini-4-neon-xhigh", "label": "Gemini 4 Neon (XHigh) — Chất lượng tối đa"},
    {"id": "gemini-4-neon-high", "label": "Gemini 4 Neon (High) — Cân bằng"},
    {"id": "gemini-4-neon-medium", "label": "Gemini 4 Neon (Medium) — Nhanh hơn"},
    {"id": "gemini-4-carbon-high", "label": "Gemini 4 Carbon (High)"},
    {"id": "gemini-4-argon-high", "label": "Gemini 4 Argon (High)"},
    {"id": "gemini-3.8-flash-high", "label": "Gemini 3.8 Flash (High) — Tiết kiệm"},
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High)"},
]

PIPELINE_STAGES = [
    {"id": "idea", "index": 1, "name": "Tìm chủ đề & Lập dàn ý", "short": "Chủ đề"},
    {"id": "script", "index": 2, "name": "Viết kịch bản AI Studio & Storyboard", "short": "Kịch bản"},
    {"id": "tts", "index": 3, "name": "Tạo Voice Gemini TTS & Nối Audio", "short": "Voice TTS"},
    {"id": "video", "index": 4, "name": "Dựng & Render Video 2D 1080p", "short": "Video 2D"},
    {"id": "thumbnail", "index": 5, "name": "Tạo Thumbnail Gemini & Caption", "short": "Thumbnail"},
    {"id": "package", "index": 6, "name": "Đóng gói thư mục & Ghi sổ cái", "short": "Đóng gói"},
    {"id": "drive_upload", "index": 7, "name": "Upload thành phẩm lên Google Drive", "short": "Up Drive"},
]

DEFAULT_CONFIG = {
    "content_dir": DEFAULT_CONTENT_DIR,
    "output_dir": DEFAULT_VIDEOS_DIR,
    "api_key": "",
    "tts_model": "gemini-3.8-flash-tts",
    "custom_tts_model": "",
    "voice_mode": "prebuilt",  # "prebuilt" or "custom"
    "voice_name": "Enzo",
    "custom_voice_id": "",
    "style_instruction": DEFAULT_STYLE_INSTRUCTION,
    "agent_model": "gemini-4-neon-xhigh",
    "agy_exe": DEFAULT_AGY_EXE,
    "mode": "queue",  # "queue" (Chế độ 1) or "auto_niche" (Chế độ 2)
    "mode2_limit_enabled": True,
    "mode2_max_videos": 3,
    "mode2_niche_hint": "",
    "duration_mode": "auto",  # "auto" (10-25 phút linh hoạt theo nội dung) or "fixed"
    "min_duration_min": DEFAULT_MIN_DURATION_MIN,
    "max_duration_min": DEFAULT_MAX_DURATION_MIN,
    "target_duration_min": 15,
    "chunk_max_words": 720,
    "chunk_pause_sec": 0.45,
    "cooldown_seconds": 90,
    "min_free_gb": 10.0,
    "keep_awake": True,
    "clean_temp_segments": False,
    "mirror_voice_to_content_root": False,
    "auto_upload_drive": True,
    "drive_folder_name": "Kila_Videos",
    "drive_folder_id": "1ifHUzVQ70XmSHmYYSfVrrjnr44kPeY_a",
    "drive_public_role": "writer",  # "writer" (public quản lý/sửa), "reader" (public chỉ xem), "private"
}
