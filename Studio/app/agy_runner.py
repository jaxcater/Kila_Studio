"""Headless Antigravity CLI (`agy.exe`) runner and autonomous KÌ LẠ stage prompt builders."""

import json
import os
import re
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config_store import resolve_agy_exe
from .constants import RUNS_DIR

LogFn = Callable[[str, str], None]

_QUOTA_ERROR_PATTERNS = (
    r"resource_exhausted",
    r"\b429\b",
    r"rate[\s_-]?limit",
    r"too many requests",
    r"quota",
    r"usage limit",
    r"out of credits",
    r"insufficient credits",
    r"limit reached",
    r"daily limit",
    r"weekly limit",
    r"5-hour",
    r"capacity exhausted",
    r"model quota",
)
_QUOTA_ERROR_RE = re.compile("|".join(_QUOTA_ERROR_PATTERNS), re.IGNORECASE)


class QuotaExhaustedError(RuntimeError):
    """Raised when Antigravity CLI or Gemini API reports quota / rate-limit exhaustion."""


def is_quota_error_text(text: str) -> bool:
    """Return True if an error message indicates quota, credits, or rate-limit exhaustion."""
    return bool(text and _QUOTA_ERROR_RE.search(text))


def _build_agy_session_env_and_args(
    account: Optional[Dict[str, Any]] = None,
) -> Tuple[List[str], Dict[str, str], Optional[str]]:
    """Build documented CLI --settings args and environment variables for the selected account."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    extra_args: List[str] = []
    temp_settings_path: Optional[str] = None

    auth_type = (account or {}).get("auth_type", "oauth")
    if auth_type == "gemini_api":
        api_key = str((account or {}).get("gemini_api_key") or "").strip()
        if not api_key:
            raise ValueError("Tài khoản Gemini API Key chưa có mã API Key hợp lệ.")
        env.pop("AGY_ADC_AUTH", None)
        os.makedirs(RUNS_DIR, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".json",
            prefix="agy_settings_",
            dir=RUNS_DIR,
            delete=False,
            encoding="utf-8",
        ) as tf:
            json.dump({"modelProvider": "gemini"}, tf)
            temp_settings_path = tf.name
        extra_args.extend(["--settings", temp_settings_path])
        env["GEMINI_API_KEY"] = api_key
    elif auth_type == "adc":
        env.pop("GEMINI_API_KEY", None)
        env["AGY_ADC_AUTH"] = "true"
        cred_path = str((account or {}).get("adc_credentials_path") or "").strip()
        quota_proj = str((account or {}).get("adc_quota_project") or "").strip()
        adc_loc = str((account or {}).get("adc_location") or "global").strip() or "global"
        if cred_path:
            env["GOOGLE_APPLICATION_CREDENTIALS"] = cred_path
        if quota_proj:
            env["GOOGLE_CLOUD_QUOTA_PROJECT"] = quota_proj
        if adc_loc:
            env["GOOGLE_CLOUD_LOCATION"] = adc_loc
    else:
        env.pop("GEMINI_API_KEY", None)
        env.pop("AGY_ADC_AUTH", None)
        if account and account.get("use_g1_credits"):
            os.makedirs(RUNS_DIR, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=".json",
                prefix="agy_settings_",
                dir=RUNS_DIR,
                delete=False,
                encoding="utf-8",
            ) as tf:
                json.dump({"useG1Credits": True}, tf)
                temp_settings_path = tf.name
            extra_args.extend(["--settings", temp_settings_path])

    return extra_args, env, temp_settings_path


def _cleanup_temp_file(path: Optional[str]) -> None:
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except Exception:
            pass


def _parse_models_output(stdout: str) -> List[Dict[str, str]]:
    models: List[Dict[str, str]] = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if "\t" in line:
            mid, label = line.split("\t", 1)
            mid, label = mid.strip(), label.strip()
            if mid and not mid.startswith("Fetching"):
                models.append({"id": mid, "label": label})
    return models


def list_available_agy_models(
    cfg: Optional[Dict[str, object]] = None,
    account: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """Fetch live model list from `agy.exe models` (falls back gracefully if offline)."""
    agy = resolve_agy_exe(cfg)  # type: ignore[arg-type]
    if not agy:
        return []
    temp_settings_path: Optional[str] = None
    try:
        extra_args, env, temp_settings_path = _build_agy_session_env_and_args(account)
        proc = subprocess.run(
            [agy, *extra_args, "models"],
            capture_output=True,
            text=True,
            timeout=15,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        return _parse_models_output(proc.stdout or "")
    except Exception:
        return []
    finally:
        _cleanup_temp_file(temp_settings_path)


def verify_agy_account(
    cfg: Optional[Dict[str, Any]],
    account: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Verify the selected account against `agy.exe models` and return status + models."""
    agy = resolve_agy_exe(cfg)
    if not agy or not os.path.exists(agy):
        return {
            "ok": False,
            "models": [],
            "message": "Không tìm thấy Antigravity CLI (agy.exe). Kiểm tra lại Cấu hình.",
        }
    temp_settings_path: Optional[str] = None
    try:
        extra_args, env, temp_settings_path = _build_agy_session_env_and_args(account)
        creationflags = 0x08000000 if os.name == "nt" else 0
        proc = subprocess.run(
            [agy, *extra_args, "models"],
            capture_output=True,
            text=True,
            timeout=25,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creationflags,
        )
        models = _parse_models_output(proc.stdout or "")
        if proc.returncode == 0 and models:
            return {
                "ok": True,
                "models": models,
                "message": f"Kết nối thành công! Tìm thấy {len(models)} model khả dụng.",
            }
        err_msg = (proc.stderr or proc.stdout or f"agy.exe trả về mã lỗi {proc.returncode}").strip()
        return {
            "ok": False,
            "models": [],
            "message": err_msg[:350],
        }
    except Exception as exc:
        return {
            "ok": False,
            "models": [],
            "message": f"Không thể kiểm tra tài khoản: {exc}",
        }
    finally:
        _cleanup_temp_file(temp_settings_path)


def launch_interactive_agy_login(
    cfg: Optional[Dict[str, Any]],
    account: Dict[str, Any],
) -> Dict[str, Any]:
    """Open a visible interactive `agy.exe` console so the user can /logout and sign in fresh."""
    agy = resolve_agy_exe(cfg)
    if not agy or not os.path.exists(agy):
        raise FileNotFoundError(
            f"Không tìm thấy Antigravity CLI (`agy.exe`) tại: {agy or '(chưa cấu hình)'}."
        )

    os.makedirs(RUNS_DIR, exist_ok=True)
    cwd = (cfg or {}).get("content_dir") or RUNS_DIR
    if not os.path.isdir(cwd):
        cwd = RUNS_DIR

    acc_name = str(account.get("name") or "Tài khoản OAuth").replace('"', "'")
    email_hint = str(account.get("email_hint") or "").replace('"', "'")
    hint_line = f"Email gợi nhớ: {email_hint}" if email_hint else "Email gợi nhớ: (chưa ghi chú)"

    bat_path = os.path.join(RUNS_DIR, "agy_login_helper.bat")
    bat_lines = [
        "@echo off",
        "chcp 65001 >nul",
        "title KI LA Studio - Dang nhap lai Antigravity CLI (agy.exe)",
        "set GEMINI_API_KEY=",
        "echo ======================================================================",
        f"echo   DANG NHAP TAI KHOAN ANTIGRAVITY: {acc_name}",
        f"echo   {hint_line}",
        "echo ======================================================================",
        "echo.",
        "echo   Huong dan chuyen doi tai khoan Google OAuth sach:",
        "echo   1. Neu agy dang dang nhap tai khoan cu, hay go: /logout  roi bam Enter.",
        "echo   2. Sau do dong hoac go lai agy de trinh duyet mo trang dang nhap Google moi.",
        "echo   3. Khi thay dau nhac agy da san sang, go /exit (hoac dong cua so nay)",
        "echo      roi quay lai KI LA Studio bam nut 'Xac nhan da dang nhap'.",
        "echo.",
        f'"{agy}"',
        "echo.",
        "echo ----------------------------------------------------------------------",
        "echo   Phien agy da dong. Hay quay lai KI LA Studio bam 'Xac nhan ket noi'.",
        "echo ----------------------------------------------------------------------",
    ]
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write("\r\n".join(bat_lines) + "\r\n")

    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
        subprocess.Popen(
            ["cmd.exe", "/k", bat_path],
            cwd=cwd,
            creationflags=creationflags,
        )
    else:
        subprocess.Popen(["sh", "-c", f'"{agy}"'], cwd=cwd)

    return {
        "ok": True,
        "bat_path": bat_path,
        "message": (
            f"Đã mở cửa sổ Antigravity CLI để đăng nhập cho '{account.get('name')}'. "
            "Hãy chạy /logout (nếu cần), đăng nhập Google mới, thoát CLI rồi bấm Xác nhận kết nối."
        ),
    }


class AgyRunner:
    """Manages a single cancellable non-interactive `agy.exe` session with live stream-json logs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None

    def terminate(self) -> None:
        with self._lock:
            proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=10,
                    )
                else:
                    proc.terminate()
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def run_prompt(
        self,
        prompt: str,
        content_dir: str,
        agent_model: str,
        agy_exe: str,
        log: LogFn,
        stage_label: str = "Agent",
        stop_event: Optional[threading.Event] = None,
        timeout_sec: int = 7200,
        idle_timeout_sec: int = 1200,
        account: Optional[Dict[str, Any]] = None,
        extra_dirs: Optional[List[str]] = None,
    ) -> Tuple[int, str]:
        """Run one isolated Antigravity CLI turn in `content_dir` and stream readable progress logs."""
        if not agy_exe or not os.path.exists(agy_exe):
            raise FileNotFoundError(
                f"Không tìm thấy Antigravity CLI (`agy.exe`) tại: {agy_exe}. "
                "Vui lòng kiểm tra mục Đường dẫn agy.exe trong Cấu hình."
            )

        if len(prompt) > 12000:
            os.makedirs(RUNS_DIR, exist_ok=True)
            prompt_file = os.path.join(RUNS_DIR, f"prompt_{int(time.time() * 1000)}.md")
            with open(prompt_file, "w", encoding="utf-8") as f:
                f.write(prompt)
            cli_prompt = f"Hãy đọc và thực thi đầy đủ toàn bộ yêu cầu trong file sau: {prompt_file}"
        else:
            cli_prompt = prompt

        extra_args, env, temp_settings_path = _build_agy_session_env_and_args(account)

        cmd = [
            agy_exe,
            *extra_args,
            "--output-format", "stream-json",
            "--dangerously-skip-permissions",
            "--add-dir", content_dir,
        ]
        seen_dirs = {os.path.normcase(os.path.abspath(content_dir))} if content_dir else set()
        for d in extra_dirs or []:
            norm_d = os.path.abspath(str(d or "").strip())
            if not norm_d:
                continue
            dkey = os.path.normcase(norm_d)
            if dkey not in seen_dirs:
                seen_dirs.add(dkey)
                os.makedirs(norm_d, exist_ok=True)
                cmd.extend(["--add-dir", norm_d])
        if agent_model and agent_model.strip():
            cmd.extend(["--model", agent_model.strip()])
        cmd.append(f"--print={cli_prompt}")

        acc_label = (account or {}).get("name") or "Mặc định"
        acc_mode = "API Key" if (account or {}).get("auth_type") == "gemini_api" else "Google OAuth"
        log(
            "info",
            f"[{stage_label}] Khởi chạy phiên Antigravity sạch ngữ cảnh "
            f"(tài khoản: {acc_label} [{acc_mode}], model: {agent_model or 'mặc định'})...",
        )

        creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
        proc = subprocess.Popen(
            cmd,
            cwd=content_dir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creationflags,
        )
        with self._lock:
            self._proc = proc

        stderr_lines: List[str] = []
        stream_error_lines: List[str] = []
        last_activity = [time.time()]
        watchdog_reason = [""]
        done_event = threading.Event()
        started_at = time.time()

        def _drain_stderr() -> None:
            assert proc.stderr is not None
            for line in proc.stderr:
                last_activity[0] = time.time()
                s = line.strip()
                if s:
                    stderr_lines.append(s)

        def _watchdog() -> None:
            while not done_event.wait(5.0):
                now_ts = time.time()
                if stop_event is not None and stop_event.is_set():
                    watchdog_reason[0] = "stopped"
                    log("warn", f"[{stage_label}] Đang hủy tiến trình Antigravity theo yêu cầu...")
                    self.terminate()
                    break
                if timeout_sec > 0 and (now_ts - started_at) > timeout_sec:
                    watchdog_reason[0] = f"total_timeout:{timeout_sec}"
                    log("warn", f"[{stage_label}] Quá thời gian tối đa ({timeout_sec}s) — tự ngắt tiến trình...")
                    self.terminate()
                    break
                if idle_timeout_sec > 0 and (now_ts - last_activity[0]) > idle_timeout_sec:
                    watchdog_reason[0] = f"idle_timeout:{idle_timeout_sec}"
                    log(
                        "warn",
                        f"[{stage_label}] Phiên Antigravity không phản hồi quá {idle_timeout_sec}s — tự ngắt để thử lại...",
                    )
                    self.terminate()
                    break

        t_err = threading.Thread(target=_drain_stderr, daemon=True)
        t_err.start()
        t_wd = threading.Thread(target=_watchdog, daemon=True)
        t_wd.start()

        final_text_parts: List[str] = []
        step_text_buffers: Dict[int, List[str]] = {}
        logged_active_steps: set = set()

        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                last_activity[0] = time.time()
                if stop_event is not None and stop_event.is_set():
                    watchdog_reason[0] = "stopped"
                    log("warn", f"[{stage_label}] Đang hủy tiến trình Antigravity theo yêu cầu...")
                    self.terminate()
                    raise InterruptedError("Đã dừng tiến trình Agent.")

                if time.time() - started_at > timeout_sec:
                    watchdog_reason[0] = f"total_timeout:{timeout_sec}"
                    self.terminate()
                    raise TimeoutError(f"[{stage_label}] Quá thời gian tối đa ({timeout_sec}s).")

                line = raw_line.strip()
                if not line:
                    continue

                # Parse NDJSON events gracefully
                parsed = None
                if line.startswith("{"):
                    try:
                        parsed = json.loads(line)
                    except Exception:
                        parsed = None

                if isinstance(parsed, dict):
                    evt_type = str(parsed.get("event") or parsed.get("type") or "").lower()
                    if evt_type == "init":
                        init_info = parsed.get("init") or {}
                        m_name = init_info.get("model") or agent_model or "mặc định"
                        p_mode = init_info.get("permission_mode") or ""
                        log("info", f"[{stage_label}] Đã khởi tạo phiên (model: {m_name}, quyền: {p_mode}).")
                    elif evt_type == "step_update":
                        su = parsed.get("step_update") or {}
                        step_idx = int(su.get("step_index") or 0)
                        step_type = str(su.get("step_type") or "")
                        step_state = str(su.get("state") or "").upper()
                        delta = su.get("text_delta")
                        if isinstance(delta, str) and delta:
                            step_text_buffers.setdefault(step_idx, []).append(delta)

                        if (
                            step_type
                            and step_type not in ("user_input", "agent_response")
                            and step_state == "ACTIVE"
                            and step_idx not in logged_active_steps
                        ):
                            logged_active_steps.add(step_idx)
                            log("agent", f"[{stage_label}] Đang chạy bước: {step_type}")

                        if step_state == "DONE" and step_idx in step_text_buffers:
                            full_txt = "".join(step_text_buffers.pop(step_idx)).strip()
                            if full_txt:
                                final_text_parts.append(full_txt)
                                preview = full_txt.replace("\n", " ")[:260]
                                log("agent", f"[{stage_label}] {preview}")
                    elif evt_type == "result":
                        res = parsed.get("result")
                        if isinstance(res, dict):
                            resp_txt = res.get("response")
                            if isinstance(resp_txt, str) and resp_txt.strip():
                                if not final_text_parts or final_text_parts[-1] != resp_txt.strip():
                                    final_text_parts.append(resp_txt.strip())
                            st = str(res.get("status") or "DONE")
                            dur = res.get("duration_seconds")
                            dur_str = f" ({dur:.1f}s)" if isinstance(dur, (int, float)) else ""
                            log("info", f"[{stage_label}] Kết quả phiên: {st}{dur_str}")
                            if st.upper() in ("ERROR", "FAILED") and isinstance(resp_txt, str) and resp_txt.strip():
                                stream_error_lines.append(resp_txt.strip())
                        elif isinstance(res, str) and res.strip():
                            final_text_parts.append(res.strip())
                            log("agent", f"[{stage_label}] {res.strip().replace(chr(10), ' ')[:260]}")
                    elif evt_type == "error":
                        err_msg = str(parsed.get("error") or parsed.get("message") or line)[:300]
                        stream_error_lines.append(err_msg)
                        log("error", f"[{stage_label}] {err_msg}")
                else:
                    final_text_parts.append(line)
                    log("agent", f"[{stage_label}] {line[:220]}")

            ret = proc.wait(timeout=30)
            t_err.join(timeout=5)
        finally:
            done_event.set()
            t_wd.join(timeout=2)
            with self._lock:
                self._proc = None
            _cleanup_temp_file(temp_settings_path)

        if watchdog_reason[0] == "stopped":
            raise InterruptedError("Đã dừng tiến trình Agent.")
        if watchdog_reason[0].startswith("total_timeout:"):
            raise TimeoutError(f"[{stage_label}] Quá thời gian tối đa ({timeout_sec}s).")
        if watchdog_reason[0].startswith("idle_timeout:"):
            raise TimeoutError(f"[{stage_label}] Phiên Antigravity bị treo không phản hồi quá {idle_timeout_sec}s.")

        if ret != 0:
            combined_err = " | ".join(stream_error_lines[-5:] + stderr_lines[-5:])
            if not combined_err and final_text_parts:
                combined_err = final_text_parts[-1][-400:]
            log("error", f"[{stage_label}] Antigravity kết thúc với mã lỗi {ret}: {combined_err[:400]}")
            if is_quota_error_text(combined_err):
                raise QuotaExhaustedError(
                    f"[{stage_label}] Tài khoản hết quota hoặc bị giới hạn tốc độ: {combined_err[:280]}"
                )
        else:
            log("ok", f"[{stage_label}] Phiên Antigravity hoàn thành thành công.")

        return ret, "\n".join(final_text_parts)


# ---------------------------------------------------------------------------
# Autonomous Prompt Builders (Strict KÌ LẠ Skill Fidelity + Zero Human Pause)
# ---------------------------------------------------------------------------

def build_stage1_idea_prompt(
    content_dir: str,
    mode: str,
    already_produced: List[str],
    chosen_topic: Optional[str] = None,
    chosen_note: str = "",
    niche_hint: str = "",
    target_duration_min: int = 15,
    duration_mode: str = "auto",
    min_duration_min: int = 10,
    max_duration_min: int = 25,
    ep_dir_override: Optional[str] = None,
    brief_output_path: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> str:
    videos_root = (output_dir or "").strip() or os.path.join(content_dir, "videos")
    escaped_root = videos_root.replace("\\", "\\\\")
    avoid_list = "\n".join(f"- {t}" for t in already_produced) if already_produced else "- (chưa có)"

    max_d = min(25, max(10, int(max_duration_min or 25)))
    min_d = min(max_d, max(5, int(min_duration_min or 10)))
    tgt_d = min(max_d, max(min_d, int(target_duration_min or 15)))
    is_auto_dur = str(duration_mode or "auto").strip().lower() != "fixed"

    if is_auto_dur:
        dur_goal_phrase = (
            f"thời lượng linh hoạt tự nhiên nhất trong khung {min_d}–{max_d} phút "
            f"(TUYỆT ĐỐI KHÔNG VƯỢT QUÁ {max_d} phút)"
        )
        dur_brief_line = (
            f"- **THỜI LƯỢNG LINH HOẠT THEO NỘI DUNG ({min_d}–{max_d} phút, TRẦN CỨNG ≤ {max_d} phút)**: "
            f"Tự đánh giá độ dày tư liệu và kịch tính tự nhiên của chủ đề để chốt thời lượng hay nhất "
            f"(chủ đề gọn sắc thì `10–14` phút — KHÔNG bôi loãng; chủ đề giàu tình tiết/nhiều cú lật thì `15–22` phút; "
            f"hồ sơ cực sâu tối đa `23–{max_d}` phút; **CẤM vượt quá {max_d} phút**). Ghi con số phút nguyên đã chọn vào `target_duration_min`."
        )
        json_dur_val = f"{tgt_d}"
    else:
        dur_goal_phrase = f"~{tgt_d} phút (tối đa {max_d} phút)"
        dur_brief_line = (
            f"- **THỜI LƯỢNG MỤC TIÊU CỐ ĐỊNH**: Khoảng **~{tgt_d} phút** "
            f"(tuyệt đối không vượt quá trần cứng **{max_d} phút**)."
        )
        json_dur_val = f"{tgt_d}"

    if mode == "queue" and chosen_topic:
        topic_block = f"""
CHẾ ĐỘ 1 — CHỦ ĐỀ NGƯỜI DÙNG ĐÃ CHỌN:
- Chủ đề: "{chosen_topic}"
- Ghi chú / góc khai thác thêm của người dùng: "{chosen_note or 'Không có — hãy chọn góc sâu sắc, mới mẻ và chuẩn KÌ LẠ nhất'}"
- Thư mục đầu ra ĐÃ CHỐT SẴN: `{ep_dir_override}`
{dur_brief_line}
"""
        selection_rule = (
            "Áp dụng `kila-idea-hunter` Mode C, `documentary-script-workflow` STEP 1 (Option 1) + STEP 2, "
            "và `Content/.agents/rules/video-pacing-and-retention-standard.md` "
            "để nghiên cứu sâu, kiểm chứng dữ kiện khoa học/lịch sử có thật qua `search_web`, khóa góc tiếp cận độc đáo, "
            "packaging tự nhiên KHÔNG clickbait, chọn kết cấu dẫn dắt & cách hình dung đặc sắc nhất trong Bộ 6 Khung Linh Hoạt "
            "(KHÔNG rập khuôn cứng một mô-típ), thiết kế Hook 0–30s 5 nhịp khớp chủ đề, "
            f"và viết trọn bộ Dàn Ý với {dur_goal_phrase}."
        )
    else:
        niche_line = f'- Gợi ý ngách ưu tiên từ người dùng: "{niche_hint}"' if niche_hint else "- Không bó hẹp ngách — săn đa trụ cột theo đúng DNA kênh KÌ LẠ (Bí ẩn • Tâm lý • Hiện tượng & Wildcard kỳ lạ mở rộng)."
        topic_block = f"""
CHẾ ĐỘ 2 — TỰ TÌM NGÁCH & TỰ CHỌN CHỦ ĐỀ TIỀM NĂNG NHẤT:
{niche_line}
{dur_brief_line}
- DANH SÁCH CHỦ ĐỀ ĐÃ LÀM (TUYỆT ĐỐI KHÔNG TRÙNG LẶP):
{avoid_list}
"""
        selection_rule = (
            "Áp dụng `kila-idea-hunter` Mode A/B, `documentary-script-workflow` STEP 1 (Option 2) + STEP 2, "
            "và `Content/.agents/rules/video-pacing-and-retention-standard.md`: "
            "dùng `search_web` săn 4-5 ý tưởng outlier quốc tế chưa bão hòa tại Việt Nam, chấm điểm 5 tiêu chí (/10), "
            "SAU ĐÓ TỰ ĐỘNG CHỐT 1 Ý TƯỞNG ĐIỂM CAO NHẤT + ĐỘC ĐÁO NHẤT + GIÀU TIỀM NĂNG HÌNH DUNG 2D NHẤT, "
            "tạo thư mục đầu ra tại `" + os.path.join(videos_root, "<folder-ten-chu-de-sach>") + "` "
            "(đặt tên thư mục theo tên chủ đề tiếng Việt không dấu dạng slug rõ ràng, ví dụ `hien-tuong-deja-vu` hoặc `ngon-hai-dang-flannan`), "
            "và lập trọn bộ Dàn Ý với kết cấu dẫn dắt + cách hình dung đặc sắc nhất từ Bộ 6 Khung Linh Hoạt (tránh lặp khung cũ) + Hook 0–30s 5 nhịp cho video " + dur_goal_phrase + "."
        )

    return f"""BẠN ĐANG CHẠY Ở CHẾ ĐỘ TỰ ĐỘNG HÓA HOÀN TOÀN (AUTONOMOUS STUDIO MODE — KHÔNG DỪNG CHỜ NGƯỜI DÙNG DUYỆT).
Hãy đọc và tuân thủ tuyệt đối các skill trong workspace `{content_dir}`:
- `{os.path.join(content_dir, '.agents', 'skills', 'kila-idea-hunter', 'SKILL.md')}`
- `{os.path.join(content_dir, '.agents', 'skills', 'documentary-script-workflow', 'SKILL.md')}`

QUY TẮC GHI ĐÈ CHO CHẾ ĐỘ TỰ ĐỘNG:
- Bỏ qua mọi câu lệnh "dừng chờ user chọn/duyệt" ở STEP 1 và STEP 2 — bạn TỰ QUYẾT ĐỊNH thông minh nhất và thực thi thẳng tới khi ghi đủ file đầu ra.
- GIỮ NGUYÊN 100% chất lượng nội dung KÌ LẠ: điềm tĩnh, thông minh, tôn trọng khán giả, gọi đúng bản chất hiện tượng, CẤM giật gân clickbait rẻ tiền, 100% dữ kiện thật đã xác minh bằng `search_web`.

{topic_block}

NHIỆM VỤ BƯỚC 1:
{selection_rule}

CÁC FILE BẮT BUỘC PHẢI TẠO XONG TRƯỚC KHI KẾT THÚC:
1. Tạo thư mục tập phim (`<ep_dir>`) bên trong `{videos_root}`.
2. Ghi file `<ep_dir>/00_topic_brief.json` theo ĐÚNG chuẩn JSON hợp lệ (UTF-8) gồm các trường:
   ```json
   {{
     "slug": "ten-chu-de-khong-dau",
     "folder_name": "ten-thu-muc-trong-kila-video",
     "folder_path": "{escaped_root}\\\\...",
     "file_prefix": "Ten_Chu_De",
     "title_vi": "Tiêu đề tự nhiên, rõ ràng, gợi tò mò (không clickbait)",
     "topic_short": "Tên ngắn chủ đề",
     "pillar": "Trụ cột nội dung (Tâm lý / Sinh học / Hiện tượng / Lịch sử / Wildcard)",
     "thumbnail_hook": "Rỗng '' nếu dùng Pure Visual 0 chữ, HOẶC 2-4 TỪ VIẾT HOA đặt ở Đỉnh Giữa (B1 Trắng+Đỏ hoặc B2 Toàn Trắng chồng lớp 3D)",
     "thumbnail_visual_concept": "Mô tả bố cục 16:9 siêu thực nền đen tuyền #000000 theo 1 trong 7 nguyên mẫu CTR cao & chất liệu Điêu khắc lì đa tông (Đỏ lì / Xanh lam trầm / Xám đá / Tím thẫm — cấm neon chói) hoặc Hội họa siêu thực tầm nhìn trong youtube-thumbnail-standard.md cho Gemini Image Gen",
     "target_duration_min": {json_dur_val},
     "duration_rationale": "Giải thích 1 câu vì sao thời lượng từ {min_d} đến {max_d} phút này (<= {max_d}p) giúp câu chuyện cuốn hút nhất mà không bị loãng",
     "score_total": 46,
     "sources": ["https://..."]
   }}
   ```
   *(Lưu ý: Thay `{json_dur_val}` bằng đúng số nguyên phút trong khoảng `{min_d}`..`{max_d}`, TUYỆT ĐỐI `<= {max_d}` phút!)*
3. Ghi file `<ep_dir>/00_outline.md` chứa dàn ý đầy đủ 3 tầng (Tầng 1 Mở đầu & Hiện tượng → Tầng 2 Cơ chế & Bằng chứng thật → Tầng 3 Nghịch lý & Dư âm) cùng danh sách các tư liệu/ảnh thật cần dùng và nguồn xác thực.
4. Nếu có đường dẫn báo cáo kết quả `{brief_output_path or ''}`, hãy copy bản sao `00_topic_brief.json` vào đúng đường dẫn đó để phần mềm đọc chính xác `<ep_dir>` bạn vừa tạo.

KHÔNG viết kịch bản full ở bước này và KHÔNG dựng video ở bước này — chỉ hoàn thành xuất sắc Bước 1 (chủ đề + dàn ý + JSON hồ sơ) rồi kết thúc!
"""


def build_stage2_script_prompt(
    content_dir: str,
    ep_dir: str,
    style_instruction: str,
    target_duration_min: int = 15,
    duration_mode: str = "auto",
    min_duration_min: int = 10,
    max_duration_min: int = 25,
) -> str:
    max_d = min(25, max(5, int(max_duration_min or 25)))
    min_d = min(max_d, max(5, int(min_duration_min or 10)))
    eff_min = min(max_d, max(min_d, int(target_duration_min or 15)))
    is_auto_dur = str(duration_mode or "auto").strip().lower() != "fixed"

    min_words = int(eff_min * 150)
    hard_max_words = int(max_d * 168)
    max_words = min(hard_max_words, int(eff_min * 168))
    min_beats = max(60, int(eff_min * 11))
    max_beats = max(80, int(eff_min * 15))
    lp_low = max(5, int(round(eff_min * 0.55)))
    lp_high = max(lp_low + 2, int(round(eff_min * 0.80)))
    lp_cap = max(8, int(round(eff_min * 0.95)))
    breath_cap = max(3, min(7, int(round(eff_min * 0.30))))

    dur_flex_note = (
        f"(cho phép co giãn tự nhiên trong khung {min_d}–{max_d} phút theo mạch truyện nhưng **TRẦN CỨNG ≤ {max_d} phút / ≤ {hard_max_words} từ**, KHÔNG bôi loãng)"
        if is_auto_dur
        else f"(mục tiêu cố định ~{eff_min} phút, **TRẦN CỨNG ≤ {max_d} phút / ≤ {hard_max_words} từ**)"
    )

    return f"""BẠN ĐANG CHẠY Ở CHẾ ĐỘ TỰ ĐỘNG HÓA HOÀN TOÀN (AUTONOMOUS STUDIO MODE — KHÔNG DỪNG CHỜ NGƯỜI DÙNG DUYỆT).
Hãy đọc và tuân thủ tuyệt đối 2 tài liệu:
- `{os.path.join(content_dir, '.agents', 'skills', 'documentary-script-workflow', 'SKILL.md')}`
- `{os.path.join(content_dir, '.agents', 'rules', 'video-pacing-and-retention-standard.md')}`
Và đọc hồ sơ + dàn ý tập phim tại:
- `{os.path.join(ep_dir, '00_topic_brief.json')}`
- `{os.path.join(ep_dir, '00_outline.md')}`

NHIỆM VỤ BƯỚC 2 (STEP 3 CỦA WORKFLOW — TIÊU CHÍ: "MỘT VIDEO HAY LÀ MỘT VIDEO KHÔNG ĐỂ MẮT NGƯỜI XEM NGHỈ"):
Viết trọn vẹn 1 kịch bản voiceover nhịp sắc nét, lôi cuốn (~150–168 từ/phút) cho video ~{eff_min} phút {dur_flex_note} ({min_words}–{max_words} từ tiếng Việt spoken text, không tính thẻ `<...>`, **tuyệt đối ≤ {hard_max_words} từ**) và 1 storyboard mật độ cao ({min_beats}–{max_beats}+ visual beats, trung bình 2.5–4.5 giây/shot), LƯU THẲNG VÀO 2 FILE TRONG `{ep_dir}`:

1. `{os.path.join(ep_dir, '01_voiceover_google_ai_studio.txt')}`:
   - Giữ ĐÚNG cấu trúc chuẩn 2 phần như mẫu kênh KÌ LẠ:
     ```
     # STYLE INSTRUCTIONS (Dán vào ô Style Instructions của Google AI Studio TTS)
     {style_instruction}

     ---

     # SCRIPT VOICEOVER (Dán phần dưới vào ô Text của Google AI Studio TTS)

     <Nội dung lời đọc tiếng Việt liên tục, tách đoạn rõ ràng bằng dòng trống...>
     ```
   - **QUY CHUẨN DẪN DẮT & NHỊP KỂ CHUYỆN (BẮT BUỘC)**:
     - **0–30s Hook 5 nhịp linh hoạt theo chủ đề**: Đi thẳng vào điểm nổ tò mò → Đập tan giả định sai + Open Loop → Ẩn dụ thị giác sắc → Kéo quyền lợi về `"BẠN"` → Rơi thẳng vào cảnh/thí nghiệm/nhân vật mở đầu (KHÔNG rập khuôn một câu mở bài).
     - **Chọn đúng Khung dẫn dắt & Hình dung theo chủ đề (Bộ 6 Khung Linh Hoạt trong `video-pacing-and-retention-standard.md` — CẤM áp cứng 1 khuôn mẫu "5–7 tầng" cho mọi tập!)**: Dẫn dắt bằng hình thức khớp nhất với chất liệu (*Hồ sơ phá án* / *Đối đầu 2 thế giới* / *Đếm ngược thời gian thực* / *Thí nghiệm phá tường thứ tư* / *Hành trình nhân vật* / *Thang cấp độ*), giữ **Open Loop mỗi 45–75s**, nhân vật nhất quán nếu là truyện tâm lý đời thường, luôn **Trải nghiệm TRƯỚC → 1–2 câu khoa học súc tích → Câu chốt ngắn 3–8 từ** (CẤM đọc thành tiếng chuỗi dài đồng tác giả/tạp chí/năm — đẩy lên thẻ đồ họa!), và kết bằng **cú callback/đảo chiều ấn tượng**.
     - **Nhịp câu Ngắn–Vừa–Ngắn**: Tối thiểu **35–45% số câu ngắn gọn `≤ 10 từ`**, xen chuỗi 3 nhịp song song dồn dập và câu chốt mic-drop 3–6 từ.
     - **CẤM SPAM `<long pause>`**: Giữ khoảng **{lp_low}–{lp_high} thẻ `<long pause>`** cho video ~{eff_min} phút (trần cứng ≤ {lp_cap} thẻ, chỉ đặt trước cú lật lớn). Chỉ dùng `<...>` chính thức của Google AI Studio, tối đa {breath_cap} thẻ breath/sigh, KHÔNG dùng `[...]`.
   - Viết chữ số/năm/đơn vị tự nhiên để giọng TTS tiếng Việt đọc trôi chảy không bị vấp.

2. `{os.path.join(ep_dir, '03_storyboard_full_15min.md')}`:
   - Storyboard mật độ cao **{min_beats}–{max_beats}+ visual beats / shots (trung bình 2.5–4.5 giây/shot, tối thiểu 8–10 beats trong 30 giây đầu, không shot nào quá 7.5s mà thiếu biến đổi hình ảnh bên trong)**.
   - Ghi rõ cho từng beat: Cỡ cảnh luân phiên (`Wide / Medium / Tight Close-Up / Macro / Split / Brain`), cách hình dung trực quan đặc trưng của tập phim, nội dung hiển thị **bật sáng theo nhịp từng dòng** (cấm Frame-0 static slide dump), chuyển động camera có chủ đích (`cam_punch_in`, `cam_reframe_jump`, `cam_hold_and_surge`, `cam_punch_out`), kiểu chuyển cảnh (`whip_slide`, `zoom_through`, `inverse_zoom_land`, `hard_punch`), `draw_escalation_banner` tùy chọn theo chủ đề (VD `GIỜ THỨ 18`, `GIẢ THUYẾT #2`, `THÍ NGHIỆM 1`, `CẤP ĐỘ 3`), và gợi ý SFX riêng biệt.
   - Giữ nguyên 100% phong cách đồ họa đặc trưng KÌ LẠ: bối cảnh 2D multi-pass (`environment_engine.py`), nhân vật canonical (`character_rig.py`, đa dạng màu tóc tự nhiên), não bộ (`brain_engine.py`), chữ `Nunito` (`typography_engine.py`), và ảnh tư liệu thật 6-Gate.

Kiểm tra kỹ độ dài file `01_voiceover_google_ai_studio.txt` đủ ~{min_words}–{max_words} từ (TUYỆT ĐỐI không vượt quá {hard_max_words} từ / {max_d} phút), số `<long pause> <= {lp_cap}`, tỷ lệ câu ngắn `>= 35%` rồi kết thúc ngay. KHÔNG tạo audio và KHÔNG render video ở bước này!
"""


def build_stage4_video_prompt(
    content_dir: str,
    ep_dir: str,
    voice_wav_path: str,
    file_prefix: str,
) -> str:
    out_mp4 = os.path.join(ep_dir, f"{file_prefix}_1080p.mp4")
    return f"""BẠN ĐANG CHẠY Ở CHẾ ĐỘ TỰ ĐỘNG HÓA HOÀN TOÀN (AUTONOMOUS STUDIO MODE — KHÔNG DỪNG CHỜ NGƯỜI DÙNG DUYỆT).
Hãy đọc và tuân thủ NGHIÊM NGẶT 100% tiêu chuẩn kỹ thuật & nhịp phim của các tài liệu trong `{content_dir}`:
- `{os.path.join(content_dir, '.agents', 'rules', 'video-pacing-and-retention-standard.md')}`
- `{os.path.join(content_dir, '.agents', 'skills', 'edit-2d-animation', 'SKILL.md')}`
- `{os.path.join(content_dir, '.agents', 'skills', 'documentary-script-workflow', 'SKILL.md')}` (STEP 4 & STEP 5)

TÀI NGUYÊN ĐẦU VÀO CỦA TẬP PHIM NÀY:
- Thư mục tập phim: `{ep_dir}`
- File hồ sơ chủ đề: `{os.path.join(ep_dir, '00_topic_brief.json')}`
- File kịch bản voiceover: `{os.path.join(ep_dir, '01_voiceover_google_ai_studio.txt')}`
- File storyboard: `{os.path.join(ep_dir, '03_storyboard_full_15min.md')}`
- File voiceover hoàn chỉnh đã tạo bằng Gemini TTS: `{voice_wav_path}`

NHIỆM VỤ BƯỚC 4 — DỰNG & RENDER HOÀN CHỈNH VIDEO 2D 1080p 30FPS ("MẮT KHÔNG BAO GIỜ NGHỈ"):
1. **Phân tích nhịp giọng đọc chính xác (Audio-Driven Exact Sync)**: Đo chính xác độ dài `{voice_wav_path}`, dùng `sfx_engine.compute_video_fade_timeline(voice_dur_sec, fade_in_sec=2.5, fade_out_sec=3.0)`, cắt đoạn audio mẫu nghe kiểm tra timestamp bằng `read_file` hoặc phân tích khoảng lặng + khớp chính xác mọi visual beat & phụ đề (`t_voice = t - 2.5`). Đảm bảo mật độ **~11–15 shots/phút (trung bình 2.5–4.5s/shot, >= 8 beats trong 30s đầu, KHÔNG shot nào > 10s, tổng thời lượng hoàn chỉnh ≤ 25 phút)**.
2. **Tự tìm & kiểm định 6-Gate ảnh tư liệu thật**: Tải ảnh độ phân giải cao vào `{os.path.join(ep_dir, 'assets', 'historical')}`, chạy `verify_images.py` và mở soi TỪNG ẢNH bằng `read_file` — loại bỏ mọi ảnh mờ, sai chủ thể, dính watermark, cắt ghép nền trắng gắt.
3. **Tự tạo SFX riêng biệt + Mix nhạc nền Pure Waves mặc định**:
   - Tạo bộ SFX mới phong phú theo visual beats (`~2–4 SFX/phút`, tương đương `25–80+` điểm đặt SFX tinh tế tùy độ dài 10–25 phút) trong `{os.path.join(ep_dir, 'assets', 'sfx')}`, kiểm tra qua `build_audition_reel` + `read_file`, tuân thủ nghiêm anti-repetition (`max_repeats_per_sfx=3`, `min_gap_sec=45.0`, `strict_diversity=True`).
   - Mix với `pure_waves_bgm_10min.mp3` (`bgm_mode="pure_waves"`, `bgm_rms_db=-27.5`, `duck_db=-6.5`), Fade-In `2.5s` (voice chỉ bắt đầu khi hình ảnh rõ 100% ở `t = 2.5s`) và Fade-Out `3.0s` cuối video -> lưu tại `{os.path.join(ep_dir, 'build', 'audio_master_48k.wav')}`.
4. **Dựng cảnh Multi-Pass 2D + Pacing Engine + Nhân vật Canonical + Chữ Nunito + Watermark KÌ LẠ (GIỮ NGUYÊN 100% PHONG CÁCH ANIMATION KÌ LẠ)**:
   - Import đầy đủ các engine từ `.agents/skills/edit-2d-animation/scripts/`: `pacing_engine.py` (dùng `render_with_transitions`, `cam_punch_in`/`cam_punch_out`/`cam_reframe_jump`/`cam_hold_and_surge`/`cam_push_pull_wave`, `draw_staggered_panel`, `draw_escalation_banner`, `stagger_reveal`, `animated_counter`, `animated_bar_fill` — CẤM tĩnh từ Frame 0 và CẤM lặp 1 bố cục đơn điệu!), `environment_engine.py`, `character_rig.py` (đa dạng màu tóc tự nhiên, cấm màu chói trừ ngoại lệ lịch sử, mồ hôi trong viền đầu, đảm bảo tương phản tay chân đen rõ 100% bằng `draw_character_contrast_pool`; **CẤM TUYỆT ĐỐI ĐI BỘ / CHẠY TẠI CHỖ Ở BẤT KỲ GIÂY NÀO**), `brain_engine.py`, `typography_engine.py` (`Nunito`, **0 ô chữ nhật `□`**), `sfx_engine.py`.
   - **HAI CỔNG KIỂM ĐỊNH CỨNG BẮT BUỘC (EXIT CODE 0 TRƯỚC KHI RENDER)**:
     1. `py .agents/skills/edit-2d-animation/scripts/audit_locomotion.py <render_video.py>` -> exit 0
     2. `py .agents/skills/edit-2d-animation/scripts/audit_pacing.py <render_video.py>` -> exit 0 (xác minh mật độ shot `<= 5.0s` avg, hook `>= 8` beats/30s đầu, 0 cửa sổ 2s bị đứng hình, có dùng `pacing_engine` transitions, `<long pause>` chuẩn theo độ dài, và tổng thời lượng `<= 25:00`).
   - Gắn watermark `watermark_kila_lockup.png` nhỏ tinh tế góc trên-phải (`target_h ≈ 46px`, `alpha ≈ 0.22–0.26`) và gọi `apply_video_fade_in_out` cuối mỗi frame.
   - Render keyframe mẫu vào `{os.path.join(ep_dir, 'build', 'keyframes')}` và TỰ SOI KEYFRAME bằng `read_file`, sửa ngay nếu phát hiện lỗi trước khi render full.
5. **Render video 1080p 30fps hoàn chỉnh** bằng `py` (Python 3.15 + multiprocessing + `imageio_ffmpeg`) và lưu ĐÚNG đường dẫn:
   `{out_mp4}`

Xác minh file `{out_mp4}` tồn tại, phát được, có đủ cả hình và tiếng, rồi kết thúc ngay. KHÔNG cần tạo Thumbnail ở bước này (Bước 5 sẽ làm riêng).
"""


def build_stage5_thumbnail_prompt(
    content_dir: str,
    ep_dir: str,
    file_prefix: str,
) -> str:
    out_png = os.path.join(ep_dir, f"{file_prefix}_Thumbnail.png")
    out_jpg = os.path.join(ep_dir, f"{file_prefix}_Thumbnail_720p.jpg")
    out_cap = os.path.join(ep_dir, f"{file_prefix}_Caption.md")
    thumb_rule = os.path.join(content_dir, ".agents", "rules", "youtube-thumbnail-standard.md")
    return f"""BẠN ĐANG CHẠY Ở CHẾ ĐỘ TỰ ĐỘNG HÓA HOÀN TOÀN (AUTONOMOUS STUDIO MODE).
Hãy đọc và tuân thủ tuyệt đối:
- `{thumb_rule}`
- STEP 6 trong `{os.path.join(content_dir, '.agents', 'skills', 'documentary-script-workflow', 'SKILL.md')}`
- `{os.path.join(ep_dir, '00_topic_brief.json')}` + `{os.path.join(ep_dir, '03_storyboard_full_15min.md')}`

NHIỆM VỤ BƯỚC 5 — TẠO THUMBNAIL GEMINI & GÓI TIÊU ĐỀ/CAPTION:
1. **Tạo Thumbnail 16:9 BẰNG GEMINI IMAGE GENERATION ONLY (TUYỆT ĐỐI CẤM VẼ THUMBNAIL BẰNG CODE PYTHON/PIL/HTML/SVG!)**:
   - Dùng subagent `image-generator` (hoặc tool `image_gen`) với tỉ lệ `16:9`, tuân thủ 100% quy chuẩn tại `{thumb_rule}`:
     - **Nền đen tuyền vũ trụ (`#000000`)** + chọn chất liệu nghệ thuật hợp nhất (**Điêu khắc 3D lì Pop-Surrealism 2–3 chủ thể tối giản** xoay vòng đa tông **Đỏ lì / Xanh lam trầm `#345C8A` / Xám đá `#7E848E` / Tím thẫm `#4B336B`** / **Hội họa siêu thực tầm nhìn** / **3D Concept Art siêu thực**), ánh sáng studio sâu khối vừa độ — **CẤM neon huỳnh quang chói gắt**, tránh CGI bóng nhẫy rối mắt.
     - Chọn **1 trong 7 nguyên mẫu bố cục CTR cao** hợp nhất với tập phim (*Thực thể khổng lồ vs bóng người điêu khắc lì* / *Chia đôi 50-50 vạch trắng* / *Chuỗi cổng sáng liên hoàn* / *Đầu lì cắt lớp 3D hoặc Kim tự tháp phổ màu* / *Bùng nổ tâm điểm hướng tâm* / *Đầu lì mở nắp bản lề + vật thể ẩn dụ* / *Thăng hoa & bức tường mắt vũ trụ*).
     - **Chữ (luân phiên chọn 1 trong 3 chế độ)**: **Chế độ A — 0 chữ (Pure Visual)** khi ẩn dụ đã tự kể toàn bộ câu chuyện; **Chế độ B1 — 1 dòng Đỉnh Giữa `2–4 từ` VIẾT HOA ALL-CAPS Trắng tinh `#FFFFFF` + Đỏ rực `#FF2424`** cho từ khóa quyền lực; HOẶC **Chế độ B2 — Toàn Trắng `#FFFFFF` có mép vật thể 3D tiền cảnh hơi chồng nhẹ tạo chiều sâu** — sans-serif cực dày, KHÔNG hộp nền, KHÔNG viền hoạt hình, thụt vào 10–12% khỏi mép phải tránh icon YouTube.
     - **CẤM** logo góc của kênh khác, badge giả, nhân vật que hay cảnh phòng bừa bộn.
   - Lưu ảnh gốc vào: `{out_png}`
   - Mở soi ảnh `{out_png}` bằng `read_file` để kiểm tra **100% chính xác dấu tiếng Việt**, độ bật khi thu nhỏ, không rác chữ/logo lạ. Nếu sai dấu tiếng Việt hoặc bố cục xấu, gọi Gemini tạo/sửa lại ngay cho tới khi đạt chuẩn!
   - Sau khi bản PNG đạt chuẩn, dùng Pillow chỉ để resize/convert sang bản JPG nhẹ (< 2MB cho YouTube, `1280x720`) tại: `{out_jpg}` (KHÔNG vẽ thêm bất kỳ chữ hay hình gì bằng code!).

2. **Viết gói Tiêu đề & Caption YouTube tự nhiên, KHÔNG clickbait** lưu tại: `{out_cap}`:
   - 3–5 lựa chọn tiêu đề tiếng Việt tự nhiên, thông minh, gợi tò mò đúng bản chất (KHÔNG giật gân rẻ tiền, KHÔNG ALL-CAPS gào thét, KHÔNG spoil đáp án).
   - Mô tả ngắn 3–4 dòng tinh tế + bộ hashtag gọn gàng + bảng mốc thời gian (YouTube Chapters) khớp với kịch bản.

Xác nhận đủ 3 file (`{out_png}`, `{out_jpg}`, `{out_cap}`) rồi kết thúc!
"""


def build_stage7_drive_upload_prompt(
    content_dir: str,
    ep_dir: str,
    file_prefix: str,
    drive_folder_name: str = "Kila_Videos",
    drive_folder_id: str = "1ifHUzVQ70XmSHmYYSfVrrjnr44kPeY_a",
    drive_public_role: str = "writer",
) -> str:
    ep_folder_name = os.path.basename(os.path.normpath(ep_dir)) or file_prefix
    result_json = os.path.join(ep_dir, "drive_upload_result.json")
    role_clean = (drive_public_role or "writer").strip().lower()
    if role_clean not in ("writer", "reader", "private"):
        role_clean = "writer"
    share_instruction = (
        f"KHÔNG cần chạy `gdrive mutate share` lên thư mục gốc `{drive_folder_name}` (vì đã mở công khai sẵn — "
        f"chỉ chạy `gdrive mutate share <ROOT_ID> --type anyone --role {role_clean} --notify=false` nếu chính bạn vừa tạo mới thư mục gốc). "
        f"Với thư mục con `{ep_folder_name}` mới tạo, thử chạy `gdrive mutate share <EP_DRIVE_FOLDER_ID> --type anyone --role {role_clean} --notify=false` "
        "(nếu báo lỗi quyền nhẹ thì bỏ qua vì đã tự kế thừa quyền công khai từ thư mục cha)."
        if role_clean != "private"
        else "Giữ quyền riêng tư, không bật chia sẻ công khai `--type anyone`."
    )
    return f"""BẠN ĐANG CHẠY Ở CHẾ ĐỘ TỰ ĐỘNG HÓA HOÀN TOÀN (AUTONOMOUS STUDIO MODE).
NHIỆM VỤ BƯỚC 7/7 — UPLOAD THÀNH PHẨM VIDEO LÊN GOOGLE DRIVE (`{drive_folder_name}`):

1. **Kiểm tra công cụ `gdrive` CLI** (skill `gdrive` đã cài sẵn):
   - Chạy `gdrive --version` (nếu chưa có trên PATH thì chạy 1 lần `& "C:\\Users\\Jax\\.gemini\\config\\plugins\\gdrive\\skills\\gdrive\\scripts\\gdrive.cmd" --version`, sau đó chỉ gọi `gdrive`).
2. **Xác định thư mục gốc trên Google Drive**:
   - Thư mục gốc ưu tiên: ID `{drive_folder_id}` (tên `{drive_folder_name}`).
   - Nếu `{drive_folder_id}` trống hoặc không truy cập được, chạy `gdrive readonly search --name-exact "{drive_folder_name}" --json` để lấy thư mục chưa bị xóa; nếu chưa có thì tạo bằng `gdrive mutate mkdir "{drive_folder_name}"`.
3. **Tạo / dùng lại thư mục con của tập phim**:
   - Tìm trong thư mục gốc xem đã có thư mục con tên `{ep_folder_name}` chưa (`gdrive readonly ls <ROOT_ID> --json`). Nếu chưa có, tạo mới bằng `gdrive mutate mkdir "{ep_folder_name}" --parent <ROOT_ID>`.
   - {share_instruction}
4. **Chỉ upload các file thành phẩm** có trong `{ep_dir}` (KHÔNG upload thư mục `build/`, `assets/`, `*.wav`, `00_*`, `01_*`, `03_*`):
   - `*_1080p.mp4` (hoặc file `.mp4` hoàn chỉnh của tập)
   - `*_Thumbnail.png`
   - `*_Thumbnail_720p.jpg`
   - `*_Caption.md`
   - Kiểm tra `gdrive readonly ls <EP_DRIVE_FOLDER_ID> --json`: nếu file cùng tên chưa tồn tại thì chạy `gdrive mutate upload "<FILE_PATH>" --parent <EP_DRIVE_FOLDER_ID>`; nếu đã có thì dùng `gdrive mutate update <EXISTING_FILE_ID> "<FILE_PATH>"`.
5. **Lưu báo cáo kết quả** vào `{result_json}` dạng JSON hợp lệ:
   ```json
   {{
     "ok": true,
     "root_folder_name": "{drive_folder_name}",
     "root_folder_id": "<ROOT_ID>",
     "root_folder_url": "https://drive.google.com/drive/folders/<ROOT_ID>",
     "episode_folder_name": "{ep_folder_name}",
     "episode_folder_id": "<EP_DRIVE_FOLDER_ID>",
     "episode_folder_url": "https://drive.google.com/drive/folders/<EP_DRIVE_FOLDER_ID>",
     "public_role": "{role_clean}",
     "uploaded_files": ["..."]
   }}
   ```

Xác nhận file `{result_json}` đã ghi đầy đủ và các file thành phẩm đều có mặt trên Drive rồi kết thúc ngay!
"""
