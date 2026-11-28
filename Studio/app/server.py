"""Local HTTP API & desktop UI server for KÌ LẠ Studio (zero external web-framework dependencies)."""

import argparse
import json
import mimetypes
import os
import re
import socket
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from .agy_runner import (
    launch_interactive_agy_login,
    list_available_agy_models,
    verify_agy_account,
)
from .config_store import (
    add_account,
    add_queue_items,
    bulk_add_gemini_api_accounts,
    delete_account,
    delete_queue_item,
    ensure_data_dirs,
    export_accounts_payload,
    get_account_by_id,
    get_accounts_public_payload,
    get_active_account,
    get_video_search_roots,
    import_accounts_payload,
    inspect_workspace,
    load_accounts_store,
    load_config,
    load_ledger,
    load_queue,
    mark_account_status,
    mark_oauth_login_started,
    move_account,
    move_queue_item,
    open_native_folder_dialog,
    pick_best_account,
    record_account_event,
    recover_stale_running_queue_items,
    reset_account_status,
    resolve_output_dir,
    save_config,
    scan_videos_library,
    select_account,
    set_accounts_settings,
    toggle_account_enabled,
    update_account,
    update_queue_item,
)
from .constants import (
    APP_NAME,
    APP_SUBTITLE,
    DEFAULT_AGENT_MODELS,
    DEFAULT_PORT,
    DEFAULT_STYLE_INSTRUCTION,
    DEFAULT_VOICE_TEST_TEXT,
    GEMINI_VOICES,
    PIPELINE_STAGES,
    PREVIEW_DIR,
    TTS_MODELS,
    WEB_DIR,
)
from .pipeline import PipelineController
from .tts_engine import synthesize_voice_preview, test_gemini_api_key

CONTROLLER = PipelineController()
_CACHED_AGY_MODELS: Optional[list] = None


def _get_agent_models(cfg: Dict[str, Any], force_refresh: bool = False) -> list:
    global _CACHED_AGY_MODELS
    if _CACHED_AGY_MODELS is None or force_refresh:
        live = list_available_agy_models(cfg, account=get_active_account())
        if live:
            _CACHED_AGY_MODELS = live
        elif _CACHED_AGY_MODELS is None:
            _CACHED_AGY_MODELS = DEFAULT_AGENT_MODELS
    return _CACHED_AGY_MODELS


class KiLaHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep terminal quiet unless explicitly debugging
        return

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _send_file(self, file_path: str, cache_control: str = "no-cache") -> None:
        if not file_path or not os.path.isfile(file_path):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        mime, _ = mimetypes.guess_type(file_path)
        if not mime:
            ext = os.path.splitext(file_path)[1].lower()
            mime = {
                ".ttf": "font/ttf",
                ".woff2": "font/woff2",
                ".webp": "image/webp",
                ".mp4": "video/mp4",
                ".wav": "audio/wav",
                ".mp3": "audio/mpeg",
                ".md": "text/plain; charset=utf-8",
                ".txt": "text/plain; charset=utf-8",
            }.get(ext, "application/octet-stream")

        file_size = os.path.getsize(file_path)
        range_hdr = self.headers.get("Range")
        try:
            if range_hdr:
                m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
                if m:
                    start = int(m.group(1)) if m.group(1) else 0
                    end = int(m.group(2)) if m.group(2) else file_size - 1
                    end = min(end, file_size - 1)
                    if start <= end < file_size:
                        length = end - start + 1
                        self.send_response(HTTPStatus.PARTIAL_CONTENT)
                        self.send_header("Content-Type", mime)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                        self.send_header("Content-Length", str(length))
                        self.send_header("Cache-Control", cache_control)
                        self.end_headers()
                        with open(file_path, "rb") as f:
                            f.seek(start)
                            remaining = length
                            while remaining > 0:
                                chunk = f.read(min(65536, remaining))
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                                remaining -= len(chunk)
                        return

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(file_size))
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            with open(file_path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        # Static web UI
        if path in ("/", "/index.html"):
            return self._send_file(os.path.join(WEB_DIR, "index.html"))
        if path in ("/styles.css", "/app.js"):
            return self._send_file(os.path.join(WEB_DIR, path.lstrip("/")))

        # Brand assets & bundled Nunito fonts from selected Content folder
        if path == "/brand/watermark.png":
            cfg = load_config()
            wm = os.path.join(
                cfg["content_dir"], ".agents", "skills", "edit-2d-animation",
                "references", "brand", "watermark_kila_lockup.png",
            )
            return self._send_file(wm, cache_control="public, max-age=3600")

        if path.startswith("/brand/fonts/"):
            fname = os.path.basename(path)
            cfg = load_config()
            fpath = os.path.join(
                cfg["content_dir"], ".agents", "skills", "edit-2d-animation",
                "references", "fonts", fname,
            )
            return self._send_file(fpath, cache_control="public, max-age=86400")

        # Preview generated voice audio
        if path.startswith("/api/preview-audio/"):
            fname = os.path.basename(path)
            return self._send_file(os.path.join(PREVIEW_DIR, fname))

        # Media inside active output_dir or legacy <content_dir>/videos/<folder>/<file>
        if path == "/api/library/media":
            folder = (qs.get("folder") or [""])[0]
            fname = (qs.get("file") or [""])[0]
            cfg = load_config()
            if not folder or os.path.basename(folder) != folder or not fname or os.path.basename(fname) != fname:
                self.send_error(HTTPStatus.FORBIDDEN, "Forbidden path")
                return
            target = _resolve_library_file(cfg, folder, fname)
            if not target:
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return
            return self._send_file(target)

        if path == "/api/library/text":
            folder = (qs.get("folder") or [""])[0]
            fname = (qs.get("file") or [""])[0]
            cfg = load_config()
            target = _resolve_library_file(cfg, folder, fname)
            if not target:
                return self._send_json({"ok": False, "text": ""}, 404)
            with open(target, "r", encoding="utf-8", errors="replace") as f:
                return self._send_json({"ok": True, "text": f.read()})

        # API: Initial bootstrap data
        if path == "/api/bootstrap":
            cfg = load_config()
            out_dir = resolve_output_dir(cfg)
            return self._send_json({
                "app": {"name": APP_NAME, "subtitle": APP_SUBTITLE},
                "config": cfg,
                "workspace": inspect_workspace(cfg["content_dir"], cfg),
                "catalog": {
                    "tts_models": TTS_MODELS,
                    "voices": GEMINI_VOICES,
                    "agent_models": _get_agent_models(cfg),
                    "stages": PIPELINE_STAGES,
                    "default_style_instruction": DEFAULT_STYLE_INSTRUCTION,
                    "default_voice_test_text": DEFAULT_VOICE_TEST_TEXT,
                },
                "queue": load_queue(),
                "ledger": load_ledger(),
                "library": scan_videos_library(cfg["content_dir"], out_dir),
                "pipeline": CONTROLLER.get_snapshot(0),
                "accounts": get_accounts_public_payload(),
            })

        if path == "/api/state":
            since = int((qs.get("since") or ["0"])[0] or 0)
            cfg = load_config()
            return self._send_json({
                "pipeline": CONTROLLER.get_snapshot(since),
                "workspace": inspect_workspace(cfg["content_dir"], cfg),
                "queue": load_queue(),
                "ledger_count": len(load_ledger()),
                "accounts": get_accounts_public_payload(),
            })

        if path == "/api/accounts":
            return self._send_json(get_accounts_public_payload())

        if path == "/api/accounts/export":
            return self._send_json(export_accounts_payload())

        if path == "/api/library":
            cfg = load_config()
            return self._send_json({"items": scan_videos_library(cfg["content_dir"], resolve_output_dir(cfg))})

        if path == "/api/ledger":
            return self._send_json({"items": load_ledger()})

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()

        if path == "/api/config":
            cfg = save_config(body)
            return self._send_json({
                "ok": True,
                "config": cfg,
                "workspace": inspect_workspace(cfg["content_dir"], cfg),
                "library": scan_videos_library(cfg["content_dir"], resolve_output_dir(cfg)),
            })

        if path == "/api/pick-folder":
            cfg = load_config()
            chosen = open_native_folder_dialog(cfg.get("content_dir", ""))
            if not chosen:
                return self._send_json({"ok": False, "cancelled": True})
            cfg = save_config({"content_dir": chosen})
            return self._send_json({
                "ok": True,
                "content_dir": chosen,
                "config": cfg,
                "workspace": inspect_workspace(chosen, cfg),
                "library": scan_videos_library(chosen, resolve_output_dir(cfg)),
            })

        if path == "/api/pick-output-folder":
            cfg = load_config()
            chosen = open_native_folder_dialog(
                resolve_output_dir(cfg),
                description="Chon thu muc xuat video KI LA (mac dinh Documents\\Kila_Video)",
            )
            if not chosen:
                return self._send_json({"ok": False, "cancelled": True})
            os.makedirs(chosen, exist_ok=True)
            cfg = save_config({"output_dir": chosen})
            return self._send_json({
                "ok": True,
                "output_dir": chosen,
                "config": cfg,
                "workspace": inspect_workspace(cfg["content_dir"], cfg),
                "library": scan_videos_library(cfg["content_dir"], chosen),
            })

        if path == "/api/test-api":
            key = str(body.get("api_key") or load_config().get("api_key") or "")
            return self._send_json(test_gemini_api_key(key))

        if path == "/api/test-voice":
            cfg = load_config()
            merged = dict(cfg)
            for k in ("api_key", "tts_model", "custom_tts_model", "voice_mode", "voice_name", "custom_voice_id", "style_instruction"):
                if k in body:
                    merged[k] = body[k]
            try:
                res = synthesize_voice_preview(merged, sample_text=body.get("sample_text"))
                return self._send_json(res)
            except Exception as exc:
                return self._send_json({"ok": False, "message": str(exc)}, status=400)

        # Queue management
        if path == "/api/queue/add":
            entries = body.get("items")
            if not isinstance(entries, list):
                entries = [{"title": body.get("title", ""), "note": body.get("note", "")}]
            items = add_queue_items(entries)
            return self._send_json({"ok": True, "queue": items})

        if path == "/api/queue/delete":
            items = delete_queue_item(str(body.get("id") or ""))
            return self._send_json({"ok": True, "queue": items})

        if path == "/api/queue/move":
            items = move_queue_item(str(body.get("id") or ""), str(body.get("direction") or "up"))
            return self._send_json({"ok": True, "queue": items})

        if path == "/api/queue/reset":
            update_queue_item(str(body.get("id") or ""), status="pending", error="")
            return self._send_json({"ok": True, "queue": load_queue()})

        # Account management (OAuth manual fresh-login + Gemini API Key profiles)
        if path == "/api/accounts/add":
            try:
                new_acc, payload = add_account(body)
            except ValueError as exc:
                return self._send_json({"ok": False, "message": str(exc)}, status=400)
            login_launched = False
            msg = f"Đã thêm tài khoản '{new_acc['name']}'."
            if new_acc["auth_type"] == "oauth" and body.get("launch_login"):
                cfg = load_config()
                payload = mark_oauth_login_started(new_acc["id"])
                full_acc = get_account_by_id(new_acc["id"]) or new_acc
                try:
                    launch_res = launch_interactive_agy_login(cfg, full_acc)
                    login_launched = True
                    msg = launch_res.get("message") or msg
                except Exception as exc:
                    msg = f"Đã thêm tài khoản nhưng không mở được cửa sổ đăng nhập agy.exe: {exc}"
            return self._send_json({
                "ok": True,
                "account": new_acc,
                "accounts": payload,
                "login_launched": login_launched,
                "message": msg,
            })

        if path == "/api/accounts/update":
            acc_id = str(body.get("id") or "").strip()
            updated, payload = update_account(acc_id, body)
            if updated is None:
                return self._send_json({"ok": False, "message": "Không tìm thấy tài khoản."}, status=404)
            return self._send_json({
                "ok": True,
                "account": updated,
                "accounts": payload,
                "message": f"Đã cập nhật tài khoản '{updated['name']}'.",
            })

        if path == "/api/accounts/delete":
            acc_id = str(body.get("id") or "").strip()
            snap = CONTROLLER.get_snapshot(0)
            if snap.get("status") not in ("idle", "waiting_quota", "paused") and snap.get("active_account_id") == acc_id:
                return self._send_json(
                    {"ok": False, "message": "Không thể xóa tài khoản đang chạy dây chuyền."},
                    status=400,
                )
            ok, msg, payload = delete_account(acc_id)
            return self._send_json({"ok": ok, "message": msg, "accounts": payload}, status=200 if ok else 400)

        if path == "/api/accounts/select":
            acc_id = str(body.get("id") or "").strip()
            acc, needs_login, payload = select_account(acc_id)
            if acc is None:
                return self._send_json({"ok": False, "message": "Không tìm thấy tài khoản."}, status=404)
            if acc.get("auth_type") == "oauth" and needs_login:
                msg = (
                    f"Đã chọn '{acc['name']}'. Vì agy.exe chỉ giữ 1 phiên Google OAuth, "
                    "hãy bấm 'Đăng nhập lại (agy)' để đăng nhập lại từ đầu rồi Xác nhận kết nối."
                )
            else:
                msg = f"Đã chọn tài khoản chạy: {acc['name']}."
                threading.Thread(
                    target=_get_agent_models,
                    args=(load_config(), True),
                    daemon=True,
                ).start()
            return self._send_json({
                "ok": True,
                "needs_login": needs_login,
                "account": acc,
                "accounts": payload,
                "message": msg,
            })

        if path == "/api/accounts/launch-login":
            acc_id = str(body.get("id") or "").strip()
            acc = get_account_by_id(acc_id) if acc_id else get_active_account()
            if acc is None:
                return self._send_json({"ok": False, "message": "Không tìm thấy tài khoản."}, status=404)
            if acc.get("auth_type") != "oauth":
                return self._send_json(
                    {"ok": False, "message": "Chỉ tài khoản Google OAuth mới cần đăng nhập qua cửa sổ agy.exe."},
                    status=400,
                )
            payload = mark_oauth_login_started(acc["id"])
            cfg = load_config()
            try:
                launch_res = launch_interactive_agy_login(cfg, acc)
                return self._send_json({
                    "ok": True,
                    "message": launch_res["message"],
                    "accounts": payload,
                })
            except Exception as exc:
                return self._send_json({"ok": False, "message": str(exc), "accounts": payload}, status=400)

        if path == "/api/accounts/verify":
            global _CACHED_AGY_MODELS
            acc_id = str(body.get("id") or "").strip()
            acc = get_account_by_id(acc_id) if acc_id else get_active_account()
            if acc is None:
                return self._send_json({"ok": False, "message": "Không tìm thấy tài khoản."}, status=404)
            cfg = load_config()
            res = verify_agy_account(cfg, acc)
            if res.get("ok"):
                payload = mark_account_status(acc["id"], "ready", verified=True)
                _CACHED_AGY_MODELS = res["models"]
                return self._send_json({
                    "ok": True,
                    "message": res["message"],
                    "models": res["models"],
                    "accounts": payload,
                })
            payload = get_accounts_public_payload()
            return self._send_json({
                "ok": False,
                "message": res.get("message") or "Xác nhận kết nối thất bại.",
                "accounts": payload,
            }, status=400)

        if path == "/api/accounts/settings":
            payload = set_accounts_settings(body)
            return self._send_json({"ok": True, "accounts": payload})

        if path == "/api/accounts/pick-best":
            best, payload = pick_best_account()
            if best is None:
                return self._send_json(
                    {"ok": False, "message": "Không có tài khoản nào đang sẵn sàng để chọn tự động.", "accounts": payload},
                    status=400,
                )
            return self._send_json({
                "ok": True,
                "account": best,
                "accounts": payload,
                "message": f"Đã tự động chọn tài khoản khỏe nhất: {best['name']}.",
            })

        if path == "/api/accounts/import":
            try:
                added, payload = import_accounts_payload(body)
                return self._send_json({
                    "ok": True,
                    "added_count": added,
                    "accounts": payload,
                    "message": f"Đã khôi phục thêm {added} tài khoản từ file JSON.",
                })
            except ValueError as exc:
                return self._send_json({"ok": False, "message": str(exc)}, status=400)

        if path == "/api/accounts/move":
            acc_id = str(body.get("id") or "").strip()
            direction = str(body.get("direction") or "up").strip()
            payload = move_account(acc_id, direction)
            return self._send_json({"ok": True, "accounts": payload})

        if path == "/api/accounts/toggle":
            acc_id = str(body.get("id") or "").strip()
            snap = CONTROLLER.get_snapshot(0)
            enabled_arg = body.get("enabled")
            if (
                enabled_arg is False
                and snap.get("status") not in ("idle", "paused", "waiting_quota")
                and snap.get("active_account_id") == acc_id
            ):
                return self._send_json(
                    {"ok": False, "message": "Không thể tắt tài khoản đang chạy dây chuyền."},
                    status=400,
                )
            ok, msg, payload = toggle_account_enabled(acc_id, enabled_arg)
            return self._send_json({"ok": ok, "message": msg, "accounts": payload}, status=200 if ok else 400)

        if path == "/api/accounts/reset-status":
            acc_id = str(body.get("id") or "").strip() or None
            reset_cnt, payload = reset_account_status(acc_id)
            msg = (
                f"Đã đặt lại trạng thái sẵn sàng cho {reset_cnt} tài khoản."
                if reset_cnt > 0
                else "Không có tài khoản nào đang ở trạng thái hết quota."
            )
            return self._send_json({"ok": True, "reset_count": reset_cnt, "message": msg, "accounts": payload})

        if path == "/api/accounts/import-keys":
            text = str(body.get("text") or "")
            use_for_tts = bool(body.get("use_for_tts", True))
            preferred_model = str(body.get("preferred_model") or "").strip()
            added, warnings, payload = bulk_add_gemini_api_accounts(
                lines_text=text,
                use_for_tts=use_for_tts,
                preferred_model=preferred_model,
            )
            if added == 0:
                msg = warnings[0] if warnings else "Không tìm thấy API Key hợp lệ nào để thêm."
                return self._send_json(
                    {"ok": False, "added_count": 0, "warnings": warnings, "message": msg, "accounts": payload},
                    status=400,
                )
            msg = f"Đã thêm {added} tài khoản Gemini API Key mới."
            if warnings:
                msg += f" ({len(warnings)} dòng bỏ qua)"
            return self._send_json({
                "ok": True,
                "added_count": added,
                "warnings": warnings,
                "message": msg,
                "accounts": payload,
            })

        if path == "/api/accounts/verify-all":
            cfg = load_config()
            store = load_accounts_store()
            last_oauth = store.get("last_logged_in_oauth_id", "")
            active_id = store.get("active_account_id", "")
            verified_ok = 0
            verified_fail = 0
            skipped = 0
            for acc in store["accounts"]:
                if not acc.get("enabled", True):
                    skipped += 1
                    continue
                if acc.get("auth_type") == "oauth" and acc["id"] != last_oauth:
                    skipped += 1
                    continue
                res = verify_agy_account(cfg, acc)
                if res.get("ok"):
                    mark_account_status(acc["id"], "ready", verified=True)
                    verified_ok += 1
                    if acc["id"] == active_id and res.get("models"):
                        _CACHED_AGY_MODELS = res["models"]
                else:
                    verified_fail += 1
                    record_account_event(acc["id"], last_error=res.get("message") or "Kiểm tra thất bại")
            payload = get_accounts_public_payload()
            msg = f"Kiểm tra xong: {verified_ok} sẵn sàng, {verified_fail} lỗi, {skipped} bỏ qua (tắt hoặc OAuth chưa đăng nhập)."
            return self._send_json({
                "ok": True,
                "verified_ok": verified_ok,
                "verified_fail": verified_fail,
                "skipped": skipped,
                "message": msg,
                "accounts": payload,
            })

        # Pipeline actions
        if path == "/api/pipeline/start":
            # Save any quick mode/limit settings passed on start
            quick_keys = ("mode", "mode2_limit_enabled", "mode2_max_videos", "mode2_niche_hint", "keep_awake")
            updates = {k: body[k] for k in quick_keys if k in body}
            if updates:
                save_config(updates)
            req_acc_id = str(body.get("account_id") or "").strip()
            if req_acc_id and req_acc_id != get_active_account()["id"]:
                select_account(req_acc_id)
            resume_folder = body.get("resume_folder")
            res = CONTROLLER.start(resume_folder=resume_folder)
            return self._send_json(res, status=200 if res.get("ok") else 400)

        if path == "/api/pipeline/pause":
            return self._send_json(CONTROLLER.pause())

        if path == "/api/pipeline/resume":
            res = CONTROLLER.resume()
            return self._send_json(res, status=200 if res.get("ok") else 400)

        if path == "/api/pipeline/stop-graceful":
            return self._send_json(CONTROLLER.stop_graceful())

        if path == "/api/pipeline/stop-now":
            return self._send_json(CONTROLLER.stop_now())

        if path == "/api/logs/clear":
            CONTROLLER.clear_logs()
            return self._send_json({"ok": True})

        if path == "/api/open-folder":
            cfg = load_config()
            out_dir = resolve_output_dir(cfg)
            target = str(body.get("path") or out_dir or cfg.get("content_dir") or "")
            if target and out_dir and os.path.normcase(os.path.abspath(target)) == os.path.normcase(os.path.abspath(out_dir)):
                os.makedirs(target, exist_ok=True)
            if target and os.path.exists(target):
                if os.name == "nt":
                    os.startfile(target)  # type: ignore[attr-defined]
                return self._send_json({"ok": True})
            return self._send_json({"ok": False, "message": "Đường dẫn không tồn tại."}, 404)

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")


def _resolve_library_file(cfg: Dict[str, Any], folder: str, fname: str) -> Optional[str]:
    """Resolve a library episode file safely across active output_dir and legacy <content_dir>/videos."""
    if not folder or os.path.basename(folder) != folder or not fname or os.path.basename(fname) != fname:
        return None
    for root in get_video_search_roots(cfg.get("content_dir", ""), resolve_output_dir(cfg)):
        base = os.path.abspath(root)
        target = os.path.abspath(os.path.join(base, folder, fname))
        if target.startswith(base + os.sep) and os.path.isfile(target):
            return target
    return None


def find_free_port(preferred: int = DEFAULT_PORT) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def launch_desktop_window(url: str) -> None:
    """Open KÌ LẠ Studio in native Chrome/Edge App Window (no browser tabs/address bar)."""
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for exe in chrome_candidates:
        if os.path.exists(exe):
            try:
                subprocess.Popen(
                    [exe, f"--app={url}", "--window-size=1420,900"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
    webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(description="KÌ LẠ Studio — Automated 2D Documentary Suite")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    ensure_data_dirs()
    recovered = recover_stale_running_queue_items()
    if recovered > 0:
        print(f"[{APP_NAME}] Đã khôi phục {recovered} chủ đề bị gián đoạn trước đó về Hàng đợi.", flush=True)
    port = find_free_port(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", port), KiLaHandler)
    url = f"http://127.0.0.1:{port}"
    print(f"[{APP_NAME}] Server đang chạy tại {url}", flush=True)

    if not args.no_browser:
        threading.Timer(0.6, launch_desktop_window, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\n[{APP_NAME}] Đang tắt server...", flush=True)
        CONTROLLER.stop_now()
        server.shutdown()


if __name__ == "__main__":
    main()
