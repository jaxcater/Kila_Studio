"""End-to-end 6-stage automated documentary loop engine (Mode 1 Queue & Mode 2 Auto-Niche)."""

import json
import os
import shutil
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

from .agy_runner import (
    AgyRunner,
    QuotaExhaustedError,
    build_stage1_idea_prompt,
    build_stage2_script_prompt,
    build_stage4_video_prompt,
    build_stage5_thumbnail_prompt,
    build_stage7_drive_upload_prompt,
    is_quota_error_text,
)
from .config_store import (
    atomic_write_json,
    get_active_account,
    get_all_produced_topics,
    get_disk_free_gb,
    get_next_pending_queue_item,
    get_next_ready_failover_account,
    inspect_workspace,
    load_accounts_store,
    load_config,
    mark_account_status,
    normalize_windows_dir_path,
    now_iso,
    record_account_event,
    record_produced_topic,
    recover_stale_running_queue_items,
    resolve_agy_exe,
    resolve_output_dir,
    safe_file_prefix,
    safe_folder_name,
    set_keep_awake,
    slugify_vi,
    update_queue_item,
)
from .constants import PIPELINE_STAGES, RUNS_DIR
from .tts_engine import synthesize_full_script


class PipelineController:
    """Thread-safe controller managing continuous unattended documentary production."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._thread: Optional[threading.Thread] = None
        self._stop_now_event = threading.Event()
        self._stop_after_current = False
        self._pause_event = threading.Event()
        self._runner = AgyRunner()

        self._status = "idle"  # idle | running | paused | waiting_quota | stopping | cooldown
        self._active_mode = ""
        self._active_account_id = ""
        self._active_account_name = ""
        self._active_account_type = ""
        self._quota_pause_reason = ""
        self._quota_pause_stage = ""
        self._session_started_at = ""
        self._session_completed = 0
        self._session_failed = 0
        self._session_limit: Optional[int] = None
        self._current_topic = ""
        self._current_folder = ""
        self._current_stage = ""
        self._stage_statuses: Dict[str, str] = {s["id"]: "pending" for s in PIPELINE_STAGES}
        self._tts_progress = {"done": 0, "total": 0}
        self._cooldown_remaining = 0
        self._last_error = ""
        self._logs: Deque[Dict[str, str]] = deque(maxlen=600)
        self._log_seq = 0

    def log(self, level: str, message: str) -> None:
        with self._lock:
            self._log_seq += 1
            self._logs.append({
                "seq": self._log_seq,
                "time": time.strftime("%H:%M:%S"),
                "level": level,
                "message": message,
            })

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()

    def get_snapshot(self, since_seq: int = 0) -> Dict[str, Any]:
        with self._lock:
            logs = [entry for entry in self._logs if entry["seq"] > since_seq]
            return {
                "status": self._status,
                "active_mode": self._active_mode,
                "active_account_id": self._active_account_id,
                "active_account_name": self._active_account_name,
                "active_account_type": self._active_account_type,
                "quota_pause_reason": self._quota_pause_reason,
                "quota_pause_stage": self._quota_pause_stage,
                "stop_after_current": self._stop_after_current,
                "session_started_at": self._session_started_at,
                "session_completed": self._session_completed,
                "session_failed": self._session_failed,
                "session_limit": self._session_limit,
                "current_topic": self._current_topic,
                "current_folder": self._current_folder,
                "current_stage": self._current_stage,
                "stage_statuses": dict(self._stage_statuses),
                "tts_progress": dict(self._tts_progress),
                "cooldown_remaining": self._cooldown_remaining,
                "last_error": self._last_error,
                "logs": logs,
                "latest_seq": self._log_seq,
            }

    @staticmethod
    def _validate_active_account_for_run() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        acc = get_active_account()
        if not acc.get("enabled", True):
            return (
                None,
                f"Tài khoản '{acc['name']}' đang bị tắt. Hãy bật lại hoặc chọn tài khoản khác trước khi chạy.",
            )
        if acc.get("auth_type") == "oauth" and acc.get("status") == "needs_login":
            return (
                None,
                f"Tài khoản OAuth '{acc['name']}' cần đăng nhập lại từ đầu trong agy.exe. "
                "Vui lòng bấm 'Đăng nhập lại (agy)' rồi 'Xác nhận kết nối' trước khi chạy!",
            )
        if acc.get("auth_type") == "gemini_api" and not (acc.get("gemini_api_key") or "").strip():
            return (
                None,
                f"Tài khoản '{acc['name']}' chưa có Gemini API Key. Vui lòng cập nhật trong mục Tài khoản.",
            )
        return acc, None

    def start(self, resume_folder: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return {"ok": False, "message": "Dây chuyền đang chạy sẵn rồi."}

            acc, acc_err = self._validate_active_account_for_run()
            if acc_err or acc is None:
                return {"ok": False, "message": acc_err or "Tài khoản Antigravity chưa sẵn sàng."}

            cfg = load_config()
            health = inspect_workspace(cfg["content_dir"], cfg)
            if not health["exists"]:
                return {"ok": False, "message": f"Không tìm thấy thư mục Content: {cfg['content_dir']}"}
            if not health["skills_ok"]:
                return {"ok": False, "message": "Thư mục đã chọn thiếu bộ skill KÌ LẠ trong .agents/skills/."}
            if not health["agy_ok"]:
                return {"ok": False, "message": "Không tìm thấy Antigravity CLI (agy.exe). Kiểm tra lại Cấu hình."}
            if not health["ffmpeg_ok"]:
                return {"ok": False, "message": "Không tìm thấy FFmpeg trên máy."}

            has_tts_key = bool((cfg.get("api_key") or "").strip()) or (
                acc.get("auth_type") == "gemini_api"
                and bool(acc.get("use_for_tts"))
                and bool((acc.get("gemini_api_key") or "").strip())
            )
            if not has_tts_key:
                return {"ok": False, "message": "Vui lòng nhập Gemini API Key trong mục Cấu hình AI & Giọng đọc trước khi chạy."}

            recovered = recover_stale_running_queue_items()
            if recovered > 0:
                self.log("info", f"Đã tự khôi phục {recovered} chủ đề bị gián đoạn trước đó về trạng thái Chờ chạy.")

            mode = cfg.get("mode", "queue")
            if not resume_folder and mode == "queue" and get_next_pending_queue_item() is None:
                return {
                    "ok": False,
                    "message": "Chế độ 1 chưa có chủ đề nào ở trạng thái Chờ chạy. Hãy thêm chủ đề vào Hàng đợi trước!",
                }

            self._stop_now_event.clear()
            self._pause_event.clear()
            self._stop_after_current = False
            self._status = "running"
            self._active_mode = "resume" if resume_folder else mode
            self._active_account_id = acc["id"]
            self._active_account_name = acc["name"]
            self._active_account_type = acc["auth_type"]
            self._quota_pause_reason = ""
            self._quota_pause_stage = ""
            self._session_started_at = now_iso()
            self._session_completed = 0
            self._session_failed = 0
            self._session_limit = (
                int(cfg.get("mode2_max_videos") or 1)
                if (mode == "auto_niche" and cfg.get("mode2_limit_enabled", True))
                else None
            )
            self._last_error = ""
            self._reset_stages()
            mark_account_status(acc["id"], acc.get("status") or "ready", used=True)

            self._thread = threading.Thread(
                target=self._run_loop,
                args=(resume_folder,),
                daemon=True,
                name="KiLaPipelineWorker",
            )
            self._thread.start()
            return {"ok": True, "message": f"Đã khởi động dây chuyền với tài khoản: {acc['name']}"}

    def pause(self) -> Dict[str, Any]:
        with self._lock:
            if self._status != "running":
                return {"ok": False, "message": "Dây chuyền hiện không ở trạng thái đang chạy."}
            self._pause_event.set()
            self._status = "paused"
            self.log("warn", "Đã yêu cầu Tạm dừng — hệ thống sẽ dừng giữa các bước hoặc lúc nghỉ.")
            return {"ok": True, "message": "Đã bật tạm dừng."}

    def resume(self) -> Dict[str, Any]:
        with self._lock:
            if self._status not in ("paused", "waiting_quota"):
                return {"ok": False, "message": "Dây chuyền không đang tạm dừng."}
            was_waiting_quota = self._status == "waiting_quota"
            if was_waiting_quota:
                acc, acc_err = self._validate_active_account_for_run()
                if acc_err or acc is None:
                    return {"ok": False, "message": acc_err or "Tài khoản mới chưa sẵn sàng."}
                self._active_account_id = acc["id"]
                self._active_account_name = acc["name"]
                self._active_account_type = acc["auth_type"]
                self._quota_pause_reason = ""
                self._quota_pause_stage = ""
                mark_account_status(acc["id"], "ready", used=True)
                self.log(
                    "ok",
                    f"Tiếp tục chu trình với tài khoản: {acc['name']} "
                    f"({'API Key' if acc['auth_type'] == 'gemini_api' else 'OAuth'})...",
                )
            else:
                self.log("info", "Tiếp tục chạy dây chuyền sản xuất...")

            self._pause_event.clear()
            self._status = "running"
            return {"ok": True, "message": "Đã tiếp tục chạy."}

    def stop_graceful(self) -> Dict[str, Any]:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                return {"ok": False, "message": "Dây chuyền đang không chạy."}
            self._stop_after_current = True
            self._pause_event.clear()
            self.log("warn", "Đã đặt lệnh: Dừng an toàn ngay sau khi hoàn tất video hiện tại.")
            return {"ok": True, "message": "Sẽ dừng ngay khi xong video đang chạy."}

    def stop_now(self) -> Dict[str, Any]:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._status = "idle"
                return {"ok": True, "message": "Dây chuyền đã dừng."}
            self._status = "stopping"
            self._stop_now_event.set()
            self._pause_event.clear()
        self.log("warn", "Đang DỪNG KHẨN CẤP dây chuyền và ngắt tiến trình con...")
        self._runner.terminate()
        return {"ok": True, "message": "Đang dừng ngay lập tức..."}

    def _reset_stages(self) -> None:
        self._current_stage = ""
        self._stage_statuses = {s["id"]: "pending" for s in PIPELINE_STAGES}
        self._tts_progress = {"done": 0, "total": 0}

    def _set_stage(self, stage_id: str, state: str) -> None:
        with self._lock:
            if state == "running":
                self._current_stage = stage_id
            self._stage_statuses[stage_id] = state

    def _wait_if_paused(self) -> None:
        while self._pause_event.is_set() and not self._stop_now_event.is_set():
            time.sleep(0.5)
        if self._stop_now_event.is_set():
            raise InterruptedError("Đã dừng theo yêu cầu.")

    def _enter_quota_wait(self, stage_id: str, reason: str, account_id: str) -> None:
        mark_account_status(account_id, "quota_exhausted")
        with self._lock:
            self._status = "waiting_quota"
            self._quota_pause_reason = reason
            self._quota_pause_stage = stage_id
            self._pause_event.set()
        self.log("warn", f"HẾT QUOTA / RATE LIMIT tại bước '{stage_id}': {reason}")
        self.log(
            "warn",
            "Hệ thống đã TẠM DỪNG AN TOÀN tại checkpoint. Hãy chọn tài khoản khác "
            "(hoặc đăng nhập lại tài khoản mới trong agy.exe) rồi bấm 'Tiếp tục' để chạy tiếp đúng bước đang dở!",
        )

    def _run_agy_stage_with_quota_guard(
        self,
        stage_id: str,
        stage_label: str,
        prompt: str,
        content_dir: str,
        timeout_sec: int,
        idle_timeout_sec: int = 1200,
        max_transient_retries: int = 2,
        artifact_ok_fn: Optional[Callable[[], bool]] = None,
        extra_dirs: Optional[List[str]] = None,
    ) -> Tuple[int, str]:
        exhausted_ids: set = set()
        transient_attempt = 0
        while not self._stop_now_event.is_set():
            if self._pause_event.is_set():
                exhausted_ids.clear()
            self._wait_if_paused()
            cfg_cur = load_config()
            acc = get_active_account()
            agy_exe = resolve_agy_exe(cfg_cur) or ""
            effective_model = (acc.get("preferred_model") or "").strip() or str(
                cfg_cur.get("agent_model") or "gemini-4-neon-xhigh"
            )
            with self._lock:
                self._active_account_id = acc["id"]
                self._active_account_name = acc["name"]
                self._active_account_type = acc["auth_type"]
            mark_account_status(acc["id"], acc.get("status") or "ready", used=True)
            record_account_event(acc["id"], inc_runs=True)
            try:
                ret, out = self._runner.run_prompt(
                    prompt=prompt,
                    content_dir=content_dir,
                    agent_model=effective_model,
                    agy_exe=agy_exe,
                    log=self.log,
                    stage_label=stage_label,
                    stop_event=self._stop_now_event,
                    timeout_sec=timeout_sec,
                    idle_timeout_sec=idle_timeout_sec,
                    account=acc,
                    extra_dirs=extra_dirs,
                )
                if ret == 0:
                    return ret, out
                if artifact_ok_fn and artifact_ok_fn():
                    self.log(
                        "warn",
                        f"[{stage_label}] Phiên CLI trả về mã {ret}, nhưng tệp đầu ra hợp lệ đã có sẵn — tự động tiếp tục!",
                    )
                    return 0, out
                if transient_attempt < max_transient_retries:
                    transient_attempt += 1
                    wait_s = 15 * transient_attempt
                    self.log(
                        "warn",
                        f"[{stage_label}] Lỗi tạm thời (mã {ret}) — tự động thử lại lần {transient_attempt}/{max_transient_retries} sau {wait_s}s...",
                    )
                    for _ in range(wait_s):
                        if self._stop_now_event.is_set():
                            raise InterruptedError("Đã dừng tiến trình Agent.")
                        self._wait_if_paused()
                        time.sleep(1)
                    continue
                return ret, out
            except TimeoutError as texc:
                if artifact_ok_fn and artifact_ok_fn():
                    self.log(
                        "warn",
                        f"[{stage_label}] Phiên CLI quá thời gian nhưng tệp đầu ra hợp lệ đã tạo xong — tự động tiếp tục!",
                    )
                    return 0, ""
                if transient_attempt < max_transient_retries:
                    transient_attempt += 1
                    wait_s = 15 * transient_attempt
                    self.log(
                        "warn",
                        f"[{stage_label}] {texc} — tự động thử lại lần {transient_attempt}/{max_transient_retries} sau {wait_s}s...",
                    )
                    for _ in range(wait_s):
                        if self._stop_now_event.is_set():
                            raise InterruptedError("Đã dừng tiến trình Agent.")
                        self._wait_if_paused()
                        time.sleep(1)
                    continue
                raise
            except QuotaExhaustedError as qexc:
                exhausted_ids.add(acc["id"])
                mark_account_status(acc["id"], "quota_exhausted")
                record_account_event(acc["id"], inc_quota_hits=True, last_error=str(qexc)[:240])
                if load_accounts_store().get("auto_failover_accounts", True):
                    next_acc = get_next_ready_failover_account(exhausted_ids, require_tts_key=False)
                    if next_acc is not None:
                        self.log(
                            "warn",
                            f"Tài khoản '{acc['name']}' hết quota tại bước '{stage_id}'. "
                            f"Tự động chuyển sang tài khoản dự phòng '{next_acc['name']}' và chạy tiếp ngay!",
                        )
                        with self._lock:
                            self._active_account_id = next_acc["id"]
                            self._active_account_name = next_acc["name"]
                            self._active_account_type = next_acc["auth_type"]
                        for _ in range(2):
                            if self._stop_now_event.is_set():
                                break
                            time.sleep(1)
                        continue
                self._enter_quota_wait(stage_id, str(qexc), acc["id"])
                continue
        raise InterruptedError("Đã dừng tiến trình Agent.")

    def _save_episode_state(self, ep_dir: str, state: Dict[str, Any]) -> None:
        ep_dir = normalize_windows_dir_path(ep_dir)
        os.makedirs(ep_dir, exist_ok=True)
        state["updated_at"] = now_iso()
        path = os.path.join(ep_dir, "pipeline_state.json")
        atomic_write_json(path, state)

    def _load_episode_state(self, ep_dir: str) -> Dict[str, Any]:
        ep_dir = normalize_windows_dir_path(ep_dir)
        path = os.path.join(ep_dir, "pipeline_state.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("completed_stages", [])
                    return data
            except Exception:
                pass
        return {"completed_stages": []}

    def _infer_completed_stages_from_disk(
        self,
        ep_dir: str,
        brief: Dict[str, Any],
        ep_state: Dict[str, Any],
    ) -> None:
        """Detect valid stage artifacts already on disk so interrupted runs resume cleanly."""
        if not ep_dir or not os.path.isdir(ep_dir):
            return
        completed: List[str] = ep_state.setdefault("completed_stages", [])

        brief_path = os.path.join(ep_dir, "00_topic_brief.json")
        outline_path = os.path.join(ep_dir, "00_outline.md")
        if (
            "idea" not in completed
            and os.path.exists(brief_path)
            and os.path.getsize(brief_path) > 50
            and os.path.exists(outline_path)
            and os.path.getsize(outline_path) > 200
        ):
            completed.append("idea")

        script_path = os.path.join(ep_dir, "01_voiceover_google_ai_studio.txt")
        if "script" not in completed and os.path.exists(script_path):
            try:
                with open(script_path, "r", encoding="utf-8", errors="replace") as f:
                    if len(f.read().strip()) >= 1500:
                        completed.append("script")
            except Exception:
                pass

        if "tts" not in completed:
            wav_candidate = ""
            saved_wav = normalize_windows_dir_path(str(ep_state.get("voice_wav") or ""))
            if saved_wav and os.path.exists(saved_wav) and os.path.getsize(saved_wav) > 100_000:
                wav_candidate = saved_wav
            else:
                for name in os.listdir(ep_dir):
                    if name.lower().endswith(".wav") and "voice" in name.lower():
                        full = os.path.join(ep_dir, name)
                        if os.path.getsize(full) > 100_000:
                            wav_candidate = full
                            break
            if wav_candidate:
                ep_state["voice_wav"] = wav_candidate
                completed.append("tts")

        mp4_found = self._find_mp4(ep_dir, str(ep_state.get("video_mp4") or ""))
        if "video" not in completed and mp4_found:
            ep_state["video_mp4"] = mp4_found
            completed.append("video")

        thumb_found = self._find_thumb(ep_dir)
        if "thumbnail" not in completed and thumb_found:
            ep_state["thumbnail"] = thumb_found
            completed.append("thumbnail")

        drive_res_path = os.path.join(ep_dir, "drive_upload_result.json")
        if "drive_upload" not in completed and os.path.exists(drive_res_path):
            try:
                with open(drive_res_path, "r", encoding="utf-8") as f:
                    dres = json.load(f)
                if isinstance(dres, dict) and dres.get("ok"):
                    ep_state["drive_url"] = dres.get("episode_folder_url") or dres.get("root_folder_url") or ""
                    completed.append("drive_upload")
            except Exception:
                pass

    def _run_loop(self, resume_folder: Optional[str]) -> None:
        cfg = load_config()
        if cfg.get("keep_awake", True):
            set_keep_awake(True)
            self.log("info", "Đã bật chế độ Giữ máy không ngủ (Keep-Awake) cho phiên treo máy.")

        try:
            if resume_folder:
                self.log("info", f"Tiếp tục hoàn thiện tập phim từ checkpoint: {resume_folder}")
                self._run_single_episode(cfg, mode="resume", resume_folder=resume_folder)
                return

            consecutive_failures = 0
            while not self._stop_now_event.is_set():
                self._wait_if_paused()
                cfg = load_config()
                if cfg.get("keep_awake", True):
                    set_keep_awake(True)
                mode = cfg.get("mode", "queue")
                self._active_mode = mode

                # Disk space safety guard
                free_gb = get_disk_free_gb(resolve_output_dir(cfg) or cfg["content_dir"])
                min_gb = float(cfg.get("min_free_gb") or 10.0)
                if free_gb < min_gb:
                    msg = f"Ổ cứng chỉ còn {free_gb:.1f} GB (dưới ngưỡng an toàn {min_gb:.1f} GB) — tự động dừng để bảo vệ máy!"
                    self.log("error", msg)
                    with self._lock:
                        self._last_error = msg
                    break

                # Mode 2 limit guard
                ep_ok = False
                if mode == "auto_niche":
                    limit_enabled = bool(cfg.get("mode2_limit_enabled", True))
                    max_videos = max(1, int(cfg.get("mode2_max_videos") or 1))
                    with self._lock:
                        self._session_limit = max_videos if limit_enabled else None
                        done_so_far = self._session_completed
                    if limit_enabled and done_so_far >= max_videos:
                        self.log("ok", f"Đã hoàn thành đủ giới hạn {done_so_far}/{max_videos} video ở Chế độ 2. Dừng sạch sẽ!")
                        break

                    ep_ok = self._run_single_episode(cfg, mode="auto_niche")

                else:
                    # Mode 1: Queue
                    next_item = get_next_pending_queue_item()
                    if not next_item:
                        self.log("ok", "Đã xử lý hết toàn bộ chủ đề trong Hàng đợi (Chế độ 1)!")
                        break
                    ep_ok = self._run_single_episode(cfg, mode="queue", queue_item=next_item)

                if ep_ok:
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
                    if consecutive_failures >= 5:
                        self.log(
                            "error",
                            f"Đã gặp lỗi {consecutive_failures} tập liên tiếp — tự động dừng để tránh vòng lặp lỗi kéo dài.",
                        )
                        break

                if self._stop_after_current or self._stop_now_event.is_set():
                    self.log("info", "Dừng vòng lặp theo lệnh dừng an toàn.")
                    break

                # Check again if Mode 2 just hit its cap or Mode 1 queue is now empty before cooling down
                cfg_after = load_config()
                if cfg_after.get("mode") == "auto_niche" and cfg_after.get("mode2_limit_enabled", True):
                    if self._session_completed >= max(1, int(cfg_after.get("mode2_max_videos") or 1)):
                        self.log("ok", f"Đã đạt đủ giới hạn {self._session_completed} video ở Chế độ 2!")
                        break
                elif cfg_after.get("mode") == "queue" and get_next_pending_queue_item() is None:
                    self.log("ok", "Hàng đợi Chế độ 1 đã hoàn tất toàn bộ!")
                    break

                # Cooldown pause between videos
                cooldown = max(5, int(cfg_after.get("cooldown_seconds") or 90))
                with self._lock:
                    self._status = "cooldown"
                    self._cooldown_remaining = cooldown
                self.log("info", f"Nghỉ giải nhiệt & giãn quota {cooldown} giây trước khi chạy video tiếp theo...")
                for rem in range(cooldown, 0, -1):
                    if self._stop_now_event.is_set() or self._stop_after_current:
                        break
                    self._wait_if_paused()
                    with self._lock:
                        self._cooldown_remaining = rem
                    time.sleep(1)
                with self._lock:
                    self._cooldown_remaining = 0
                    if not self._stop_now_event.is_set():
                        self._status = "running"

        except InterruptedError as exc:
            self.log("warn", str(exc))
        except Exception as exc:
            self.log("error", f"Lỗi ngoài dự kiến ở vòng lặp điều phối: {exc}")
            with self._lock:
                self._last_error = str(exc)
        finally:
            set_keep_awake(False)
            with self._lock:
                self._status = "idle"
                self._cooldown_remaining = 0
                self._stop_after_current = False

    def _run_single_episode(
        self,
        cfg: Dict[str, Any],
        mode: str,
        queue_item: Optional[Dict[str, Any]] = None,
        resume_folder: Optional[str] = None,
    ) -> bool:
        content_dir = cfg["content_dir"]
        videos_root = resolve_output_dir(cfg)
        os.makedirs(videos_root, exist_ok=True)
        duration_mode = str(cfg.get("duration_mode") or "auto").strip().lower()
        if duration_mode not in ("auto", "fixed"):
            duration_mode = "auto"
        max_dur = min(25, max(5, int(cfg.get("max_duration_min") or 25)))
        min_dur = min(max_dur, max(5, int(cfg.get("min_duration_min") or 10)))
        target_min = min(max_dur, max(min_dur, int(cfg.get("target_duration_min") or 15)))

        self._reset_stages()
        ep_dir = ""
        brief: Dict[str, Any] = {}
        ep_state: Dict[str, Any] = {"completed_stages": [], "mode": mode}

        try:
            # ---------------------------------------------------------------
            # STAGE 1: Idea & Outline
            # ---------------------------------------------------------------
            if resume_folder:
                ep_dir = normalize_windows_dir_path(resume_folder)
                ep_state = self._load_episode_state(ep_dir)
                brief_path = os.path.join(ep_dir, "00_topic_brief.json")
                if os.path.exists(brief_path):
                    try:
                        with open(brief_path, "r", encoding="utf-8") as f:
                            brief = json.load(f)
                    except Exception:
                        brief = {}
                self._infer_completed_stages_from_disk(ep_dir, brief, ep_state)
                with self._lock:
                    self._current_folder = ep_dir
                    self._current_topic = brief.get("title_vi") or os.path.basename(ep_dir)
                for st in ep_state.get("completed_stages", []):
                    self._set_stage(st, "done")
            else:
                if mode == "queue" and queue_item:
                    title = queue_item["title"]
                    existing_folder = normalize_windows_dir_path(str(queue_item.get("folder") or ""))
                    if existing_folder and os.path.isdir(existing_folder):
                        ep_dir = existing_folder
                    else:
                        folder_name = safe_folder_name(title)
                        ep_dir = normalize_windows_dir_path(os.path.join(videos_root, folder_name))
                    os.makedirs(ep_dir, exist_ok=True)
                    ep_state = self._load_episode_state(ep_dir)
                    brief_path = os.path.join(ep_dir, "00_topic_brief.json")
                    if os.path.exists(brief_path):
                        try:
                            with open(brief_path, "r", encoding="utf-8") as f:
                                brief = json.load(f)
                        except Exception:
                            brief = {}
                    self._infer_completed_stages_from_disk(ep_dir, brief, ep_state)
                    for st in ep_state.get("completed_stages", []):
                        self._set_stage(st, "done")
                    update_queue_item(queue_item["id"], status="running", folder=ep_dir, error="")
                    with self._lock:
                        self._current_topic = brief.get("title_vi") or title
                        self._current_folder = ep_dir
                    if ep_state.get("completed_stages"):
                        self.log(
                            "info",
                            f"=== TIẾP TỤC VIDEO TỪ CHECKPOINT ({', '.join(ep_state['completed_stages'])}): {title} ===",
                        )
                    else:
                        self.log("info", f"=== BẮT ĐẦU VIDEO (Chế độ 1): {title} ===")
                else:
                    with self._lock:
                        self._current_topic = "Đang tự săn ngách & chủ đề mới..."
                        self._current_folder = ""
                    self.log("info", f"=== BẮT ĐẦU VIDEO MỚI (Chế độ 2 — Tự tìm ngách, lượt #{self._session_completed + 1}) ===")

            if "idea" not in ep_state.get("completed_stages", []):
                self._wait_if_paused()
                self._set_stage("idea", "running")
                already = get_all_produced_topics(content_dir, videos_root)
                handoff_brief = os.path.join(RUNS_DIR, f"latest_brief_{int(time.time())}.json")
                prompt1 = build_stage1_idea_prompt(
                    content_dir=content_dir,
                    mode="queue" if (mode == "queue" and queue_item) else "auto_niche",
                    already_produced=already,
                    chosen_topic=queue_item["title"] if queue_item else None,
                    chosen_note=queue_item.get("note", "") if queue_item else "",
                    niche_hint=str(cfg.get("mode2_niche_hint") or ""),
                    target_duration_min=target_min,
                    duration_mode=duration_mode,
                    min_duration_min=min_dur,
                    max_duration_min=max_dur,
                    ep_dir_override=ep_dir or None,
                    brief_output_path=handoff_brief,
                    output_dir=videos_root,
                )

                def _stage1_ok() -> bool:
                    if os.path.exists(handoff_brief) and os.path.getsize(handoff_brief) > 50:
                        return True
                    if ep_dir:
                        b = os.path.join(ep_dir, "00_topic_brief.json")
                        o = os.path.join(ep_dir, "00_outline.md")
                        return (
                            os.path.exists(b)
                            and os.path.getsize(b) > 50
                            and os.path.exists(o)
                            and os.path.getsize(o) > 200
                        )
                    return False

                ret, _ = self._run_agy_stage_with_quota_guard(
                    stage_id="idea",
                    stage_label="Bước 1/6 · Chủ đề",
                    prompt=prompt1,
                    content_dir=content_dir,
                    timeout_sec=1800,
                    idle_timeout_sec=900,
                    artifact_ok_fn=_stage1_ok,
                    extra_dirs=[videos_root],
                )
                if ret != 0:
                    raise RuntimeError(f"Bước 1 (Tìm chủ đề & Dàn ý) thất bại (mã {ret}).")

                # Locate created brief JSON
                if os.path.exists(handoff_brief):
                    with open(handoff_brief, "r", encoding="utf-8") as f:
                        brief = json.load(f)
                    brief_dir = normalize_windows_dir_path(str(brief.get("folder_path") or ""))
                    if not ep_dir:
                        ep_dir = brief_dir or normalize_windows_dir_path(
                            os.path.join(
                                videos_root,
                                safe_folder_name(
                                    brief.get("folder_name")
                                    or brief.get("title_vi")
                                    or brief.get("slug")
                                    or f"video-{int(time.time())}"
                                ),
                            )
                        )
                    elif (
                        brief_dir
                        and os.path.isdir(brief_dir)
                        and os.path.exists(os.path.join(brief_dir, "00_topic_brief.json"))
                        and not os.path.exists(os.path.join(ep_dir, "00_topic_brief.json"))
                    ):
                        ep_dir = brief_dir
                elif ep_dir and os.path.exists(os.path.join(ep_dir, "00_topic_brief.json")):
                    with open(os.path.join(ep_dir, "00_topic_brief.json"), "r", encoding="utf-8") as f:
                        brief = json.load(f)
                else:
                    # Fallback: newest directory created inside videos_root
                    dirs = [
                        os.path.join(videos_root, d)
                        for d in os.listdir(videos_root)
                        if os.path.isdir(os.path.join(videos_root, d))
                    ]
                    if dirs:
                        newest = max(dirs, key=os.path.getmtime)
                        bpath = os.path.join(newest, "00_topic_brief.json")
                        if os.path.exists(bpath):
                            ep_dir = normalize_windows_dir_path(newest)
                            with open(bpath, "r", encoding="utf-8") as f:
                                brief = json.load(f)

                ep_dir = normalize_windows_dir_path(ep_dir)
                if not ep_dir:
                    raise RuntimeError("Bước 1 không tạo được thư mục tập phim hoặc file 00_topic_brief.json.")
                os.makedirs(ep_dir, exist_ok=True)

                # Ensure 00_topic_brief.json is saved inside ep_dir
                ep_brief_path = os.path.join(ep_dir, "00_topic_brief.json")
                if brief and not os.path.exists(ep_brief_path):
                    atomic_write_json(ep_brief_path, brief)

                topic_title = brief.get("title_vi") or brief.get("topic_short") or os.path.basename(ep_dir)
                with self._lock:
                    self._current_topic = topic_title
                    self._current_folder = ep_dir
                if queue_item:
                    update_queue_item(queue_item["id"], folder=ep_dir)

                ep_state.setdefault("completed_stages", []).append("idea")
                self._save_episode_state(ep_dir, ep_state)
                self._set_stage("idea", "done")
                self.log("ok", f"Chốt chủ đề: {topic_title} -> thư mục {os.path.basename(ep_dir)}")

            # Normalize metadata
            topic_title = brief.get("title_vi") or brief.get("topic_short") or os.path.basename(ep_dir)
            file_prefix = brief.get("file_prefix") or safe_file_prefix(topic_title)
            stage_extra_dirs = list(dict.fromkeys([d for d in (videos_root, os.path.dirname(ep_dir)) if d]))

            # ---------------------------------------------------------------
            # STAGE 2: Script & Storyboard for Google AI Studio
            # ---------------------------------------------------------------
            effective_target_min = target_min
            if duration_mode == "auto" and brief.get("target_duration_min") is not None:
                try:
                    brief_min = int(round(float(brief["target_duration_min"])))
                    effective_target_min = min(max_dur, max(min_dur, brief_min))
                except Exception:
                    effective_target_min = target_min
            if duration_mode == "auto":
                self.log(
                    "info",
                    f"Thời lượng linh hoạt chốt theo nội dung: ~{effective_target_min} phút "
                    f"(khung {min_dur}–{max_dur} phút, trần cứng ≤ 25 phút).",
                )
            script_path = os.path.join(ep_dir, "01_voiceover_google_ai_studio.txt")
            if "script" not in ep_state.get("completed_stages", []) or not os.path.exists(script_path):
                self._wait_if_paused()
                self._set_stage("script", "running")
                prompt2 = build_stage2_script_prompt(
                    content_dir=content_dir,
                    ep_dir=ep_dir,
                    style_instruction=str(cfg.get("style_instruction") or ""),
                    target_duration_min=effective_target_min,
                    duration_mode=duration_mode,
                    min_duration_min=min_dur,
                    max_duration_min=max_dur,
                )

                def _stage2_ok() -> bool:
                    if not os.path.exists(script_path):
                        return False
                    try:
                        with open(script_path, "r", encoding="utf-8", errors="replace") as f:
                            return len(f.read().strip()) >= 1500
                    except Exception:
                        return False

                ret, _ = self._run_agy_stage_with_quota_guard(
                    stage_id="script",
                    stage_label="Bước 2/6 · Kịch bản",
                    prompt=prompt2,
                    content_dir=content_dir,
                    timeout_sec=2400,
                    idle_timeout_sec=1200,
                    artifact_ok_fn=_stage2_ok,
                    extra_dirs=stage_extra_dirs,
                )
                if ret != 0 or not os.path.exists(script_path):
                    raise RuntimeError("Bước 2 không tạo được file 01_voiceover_google_ai_studio.txt.")
                with open(script_path, "r", encoding="utf-8") as f:
                    sc_len = len(f.read().strip())
                if sc_len < 1500:
                    raise RuntimeError(f"Kịch bản quá ngắn ({sc_len} ký tự) — kiểm tra lại file {script_path}.")
                if "script" not in ep_state["completed_stages"]:
                    ep_state["completed_stages"].append("script")
                self._save_episode_state(ep_dir, ep_state)
                self._set_stage("script", "done")
                self.log("ok", f"Đã viết xong kịch bản AI Studio ({sc_len:,} ký tự) & storyboard.")

            # ---------------------------------------------------------------
            # STAGE 3: Gemini TTS Audio Generation (Native Python!)
            # ---------------------------------------------------------------
            voice_wav = os.path.join(ep_dir, f"{file_prefix}_Voice.wav")
            if not os.path.exists(voice_wav) and ep_state.get("voice_wav"):
                saved_wav = normalize_windows_dir_path(str(ep_state["voice_wav"]))
                if saved_wav and os.path.exists(saved_wav) and os.path.getsize(saved_wav) > 100_000:
                    voice_wav = saved_wav
            if "tts" not in ep_state.get("completed_stages", []) or not os.path.exists(voice_wav):
                self._wait_if_paused()
                self._set_stage("tts", "running")
                with open(script_path, "r", encoding="utf-8") as f:
                    script_raw = f.read()

                chunks_dir = os.path.join(ep_dir, "build", "tts_chunks")

                def _on_tts_progress(done: int, total: int) -> None:
                    with self._lock:
                        self._tts_progress = {"done": done, "total": total}

                dur_sec = 0.0
                cfg_now = load_config()
                tts_exhausted_ids: set = set()
                while not self._stop_now_event.is_set():
                    if self._pause_event.is_set():
                        tts_exhausted_ids.clear()
                    self._wait_if_paused()
                    cfg_now = load_config()  # pick up any updated key/style
                    acc_now = get_active_account()
                    using_acc_tts_key = (
                        acc_now.get("auth_type") == "gemini_api"
                        and bool(acc_now.get("use_for_tts"))
                        and bool((acc_now.get("gemini_api_key") or "").strip())
                    )
                    if using_acc_tts_key:
                        cfg_now["api_key"] = acc_now["gemini_api_key"]
                    try:
                        dur_sec, _ = synthesize_full_script(
                            script_text=script_raw,
                            output_wav=voice_wav,
                            chunks_dir=chunks_dir,
                            cfg=cfg_now,
                            log=self.log,
                            progress_cb=_on_tts_progress,
                            stop_event=self._stop_now_event,
                        )
                        break
                    except RuntimeError as exc:
                        if is_quota_error_text(str(exc)):
                            if using_acc_tts_key:
                                tts_exhausted_ids.add(acc_now["id"])
                                mark_account_status(acc_now["id"], "quota_exhausted")
                                record_account_event(acc_now["id"], inc_quota_hits=True, last_error=str(exc)[:240])
                                if load_accounts_store().get("auto_failover_accounts", True):
                                    next_tts_acc = get_next_ready_failover_account(
                                        tts_exhausted_ids,
                                        require_tts_key=True,
                                    )
                                    if next_tts_acc is not None:
                                        self.log(
                                            "warn",
                                            f"API Key TTS của '{acc_now['name']}' hết quota — "
                                            f"tự động chuyển sang '{next_tts_acc['name']}' và chạy tiếp từ đoạn dở!",
                                        )
                                        with self._lock:
                                            self._active_account_id = next_tts_acc["id"]
                                            self._active_account_name = next_tts_acc["name"]
                                            self._active_account_type = next_tts_acc["auth_type"]
                                        continue
                            self._enter_quota_wait("tts", str(exc), acc_now["id"])
                            continue
                        raise

                # Optionally mirror a working copy into Content root if enabled
                if cfg_now.get("mirror_voice_to_content_root", False):
                    mirror_path = os.path.join(content_dir, f"{file_prefix}_Voice.wav")
                    shutil.copy2(voice_wav, mirror_path)
                    self.log("info", f"Đã lưu bản sao voice vào thư mục Content: {os.path.basename(mirror_path)}")

                ep_state["voice_wav"] = voice_wav
                ep_state["voice_duration_sec"] = round(dur_sec, 2)
                if "tts" not in ep_state["completed_stages"]:
                    ep_state["completed_stages"].append("tts")
                self._save_episode_state(ep_dir, ep_state)
                self._set_stage("tts", "done")

            # ---------------------------------------------------------------
            # STAGE 4: 2D Animated Documentary Video Render (1080p 30fps)
            # ---------------------------------------------------------------
            expected_mp4 = os.path.join(ep_dir, f"{file_prefix}_1080p.mp4")
            if "video" not in ep_state.get("completed_stages", []) or not self._find_mp4(ep_dir, expected_mp4):
                self._wait_if_paused()
                self._set_stage("video", "running")
                prompt4 = build_stage4_video_prompt(
                    content_dir=content_dir,
                    ep_dir=ep_dir,
                    voice_wav_path=voice_wav,
                    file_prefix=file_prefix,
                )
                ret, _ = self._run_agy_stage_with_quota_guard(
                    stage_id="video",
                    stage_label="Bước 4/6 · Dựng Video 1080p",
                    prompt=prompt4,
                    content_dir=content_dir,
                    timeout_sec=18000,  # up to 5 hours for up to 25-min 1080p render + audits
                    idle_timeout_sec=2400,
                    artifact_ok_fn=lambda: self._find_mp4(ep_dir, expected_mp4) is not None,
                    extra_dirs=stage_extra_dirs,
                )
                mp4_found = self._find_mp4(ep_dir, expected_mp4)
                if ret != 0 or not mp4_found:
                    raise RuntimeError("Bước 4 không xuất ra được file video MP4 1080p hợp lệ.")
                ep_state["video_mp4"] = mp4_found
                if "video" not in ep_state["completed_stages"]:
                    ep_state["completed_stages"].append("video")
                self._save_episode_state(ep_dir, ep_state)
                self._set_stage("video", "done")
                size_mb = os.path.getsize(mp4_found) / (1024 * 1024)
                self.log("ok", f"Render xong video 1080p: {os.path.basename(mp4_found)} ({size_mb:.1f} MB)")

            # ---------------------------------------------------------------
            # STAGE 5: Gemini Thumbnail & Natural YouTube Caption
            # ---------------------------------------------------------------
            if "thumbnail" not in ep_state.get("completed_stages", []):
                self._wait_if_paused()
                self._set_stage("thumbnail", "running")
                prompt5 = build_stage5_thumbnail_prompt(
                    content_dir=content_dir,
                    ep_dir=ep_dir,
                    file_prefix=file_prefix,
                )
                ret, _ = self._run_agy_stage_with_quota_guard(
                    stage_id="thumbnail",
                    stage_label="Bước 5/6 · Thumbnail & Caption",
                    prompt=prompt5,
                    content_dir=content_dir,
                    timeout_sec=1800,
                    idle_timeout_sec=900,
                    artifact_ok_fn=lambda: self._find_thumb(ep_dir) is not None,
                    extra_dirs=stage_extra_dirs,
                )
                thumb_found = self._find_thumb(ep_dir)
                if ret != 0 or not thumb_found:
                    raise RuntimeError("Bước 5 không tạo được ảnh Thumbnail Gemini hợp lệ.")
                ep_state["thumbnail"] = thumb_found
                if "thumbnail" not in ep_state["completed_stages"]:
                    ep_state["completed_stages"].append("thumbnail")
                self._save_episode_state(ep_dir, ep_state)
                self._set_stage("thumbnail", "done")
                self.log("ok", f"Tạo xong Thumbnail Gemini & gói Caption: {os.path.basename(thumb_found)}")

            # ---------------------------------------------------------------
            # STAGE 6: Final Packaging, Optional Temp Cleanup & Ledger
            # ---------------------------------------------------------------
            self._set_stage("package", "running")
            cfg_final = load_config()
            if cfg_final.get("clean_temp_segments", False):
                seg_dir = os.path.join(ep_dir, "build", "segments")
                if os.path.isdir(seg_dir):
                    shutil.rmtree(seg_dir, ignore_errors=True)
                    self.log("info", "Đã dọn file tạm build/segments để tiết kiệm ổ cứng.")

            # Rename folder cleanly to Vietnamese readable topic name if desired & safe
            mp4_found = self._find_mp4(ep_dir, expected_mp4) or ""
            thumb_found = self._find_thumb(ep_dir) or ""

            record_produced_topic({
                "slug": brief.get("slug") or slugify_vi(topic_title),
                "title": topic_title,
                "folder_name": os.path.basename(ep_dir),
                "folder_path": ep_dir,
                "mode": mode,
                "pillar": brief.get("pillar", ""),
                "video_file": os.path.basename(mp4_found) if mp4_found else "",
                "thumbnail_file": os.path.basename(thumb_found) if thumb_found else "",
            })

            if queue_item:
                update_queue_item(queue_item["id"], status="done", folder=ep_dir, error="")

            if "package" not in ep_state["completed_stages"]:
                ep_state["completed_stages"].append("package")
            self._save_episode_state(ep_dir, ep_state)
            self._set_stage("package", "done")

            # ---------------------------------------------------------------
            # STAGE 7: Auto Upload Deliverables to Google Drive
            # ---------------------------------------------------------------
            drive_res_path = os.path.join(ep_dir, "drive_upload_result.json")
            if cfg_final.get("auto_upload_drive", True):
                if "drive_upload" not in ep_state.get("completed_stages", []) or not os.path.exists(drive_res_path):
                    self._wait_if_paused()
                    self._set_stage("drive_upload", "running")
                    prompt7 = build_stage7_drive_upload_prompt(
                        content_dir=content_dir,
                        ep_dir=ep_dir,
                        file_prefix=file_prefix,
                        drive_folder_name=str(cfg_final.get("drive_folder_name") or "Kila_Videos"),
                        drive_folder_id=str(cfg_final.get("drive_folder_id") or ""),
                        drive_public_role=str(cfg_final.get("drive_public_role") or "writer"),
                    )
                    ret, _ = self._run_agy_stage_with_quota_guard(
                        stage_id="drive_upload",
                        stage_label="Bước 7/7 · Upload Google Drive",
                        prompt=prompt7,
                        content_dir=content_dir,
                        timeout_sec=1800,
                        idle_timeout_sec=600,
                        artifact_ok_fn=lambda: os.path.exists(drive_res_path),
                        extra_dirs=stage_extra_dirs,
                    )
                    if ret != 0 or not os.path.exists(drive_res_path):
                        raise RuntimeError("Bước 7 không upload hoàn tất lên Google Drive.")
                    try:
                        with open(drive_res_path, "r", encoding="utf-8") as f:
                            dres = json.load(f)
                        ep_url = (dres or {}).get("episode_folder_url") or (dres or {}).get("root_folder_url") or ""
                    except Exception:
                        ep_url = ""
                    ep_state["drive_url"] = ep_url
                    if "drive_upload" not in ep_state["completed_stages"]:
                        ep_state["completed_stages"].append("drive_upload")
                    self._save_episode_state(ep_dir, ep_state)
                    self._set_stage("drive_upload", "done")
                    self.log("ok", f"Đã upload thành phẩm lên Google Drive: {ep_url or cfg_final.get('drive_folder_name', 'Kila_Videos')}")
                else:
                    self._set_stage("drive_upload", "done")
            else:
                self._set_stage("drive_upload", "done")
                self.log("info", "Tự động upload Google Drive đang tắt — bỏ qua Bước 7.")

            ep_state["status"] = "completed"
            self._save_episode_state(ep_dir, ep_state)

            with self._lock:
                self._session_completed += 1
                completed_acc_id = self._active_account_id
            if completed_acc_id:
                record_account_event(completed_acc_id, inc_videos=True)
            self.log("ok", f"HOÀN TẤT TRỌN GÓI TẬP PHIM: {topic_title} -> {ep_dir}")
            return True

        except InterruptedError:
            if queue_item:
                try:
                    update_queue_item(queue_item["id"], status="pending", error="Tạm dừng bởi người dùng")
                except Exception:
                    pass
            raise
        except Exception as exc:
            err_msg = str(exc)
            self.log("error", f"Tập phim gặp lỗi: {err_msg}")
            with self._lock:
                self._session_failed += 1
                self._last_error = err_msg
                if self._current_stage:
                    self._stage_statuses[self._current_stage] = "failed"
            if ep_dir:
                try:
                    ep_dir = normalize_windows_dir_path(ep_dir)
                    ep_state["status"] = "failed"
                    ep_state["last_error"] = err_msg
                    self._save_episode_state(ep_dir, ep_state)
                except Exception as save_exc:
                    self.log("warn", f"Không lưu được pipeline_state.json: {save_exc}")
            if queue_item:
                try:
                    update_queue_item(queue_item["id"], status="failed", folder=ep_dir, error=err_msg[:300])
                except Exception as q_exc:
                    self.log("warn", f"Không cập nhật được hàng đợi: {q_exc}")
            return False

    @staticmethod
    def _find_mp4(ep_dir: str, preferred: str) -> Optional[str]:
        if preferred and os.path.exists(preferred) and os.path.getsize(preferred) > 100_000:
            return preferred
        if os.path.isdir(ep_dir):
            for name in os.listdir(ep_dir):
                if name.lower().endswith(".mp4"):
                    full = os.path.join(ep_dir, name)
                    if os.path.getsize(full) > 100_000:
                        return full
        return None

    @staticmethod
    def _find_thumb(ep_dir: str) -> Optional[str]:
        if not os.path.isdir(ep_dir):
            return None
        for name in os.listdir(ep_dir):
            if "thumb" in name.lower() and name.lower().endswith((".png", ".jpg", ".jpeg")):
                full = os.path.join(ep_dir, name)
                if os.path.getsize(full) > 10_000:
                    return full
        return None
