"""Thread-safe configuration, topic queue, produced-topic ledger, and workspace utilities."""

import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from .constants import (
    DATA_DIR,
    DEFAULT_AGY_EXE,
    DEFAULT_CONFIG,
    DEFAULT_CONTENT_DIR,
    DEFAULT_MAX_DURATION_MIN,
    DEFAULT_MIN_DURATION_MIN,
    DEFAULT_OAUTH_ACCOUNT_ID,
    DEFAULT_VIDEOS_DIR,
    HARD_MAX_DURATION_MIN,
    PREVIEW_DIR,
    RUNS_DIR,
)

_LOCK = threading.RLock()

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
QUEUE_PATH = os.path.join(DATA_DIR, "queue.json")
LEDGER_PATH = os.path.join(DATA_DIR, "ledger.json")
ACCOUNTS_PATH = os.path.join(DATA_DIR, "accounts.json")


def ensure_data_dirs() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RUNS_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)


def _read_json(path: str, default: Any) -> Any:
    ensure_data_dirs()
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


_WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def _write_json(path: str, payload: Any) -> None:
    ensure_data_dirs()
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
        for attempt in range(6):
            try:
                os.replace(tmp, path)
                return
            except (PermissionError, OSError):
                if attempt == 5:
                    raise
                time.sleep(0.05 * (attempt + 1))
    except Exception:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass
        raise


def atomic_write_json(path: str, payload: Any) -> None:
    """Thread/process-safe atomic JSON writer with Windows file-lock retries."""
    _write_json(path, payload)


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def slugify_vi(text: str) -> str:
    """Convert Vietnamese topic name into a clean folder-safe ASCII slug."""
    s = (text or "").strip().lower()
    s = s.replace("đ", "d").replace("Đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:72] or f"video-{int(time.time())}"


def safe_folder_name(text: str, max_len: int = 72) -> str:
    """Convert Vietnamese topic name into a readable, strictly Windows-safe folder name."""
    s = (text or "").strip()
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .-_")
    if len(s) > max_len:
        cut = s[:max_len]
        if " " in cut and len(cut.rsplit(" ", 1)[0]) >= max_len // 2:
            s = cut.rsplit(" ", 1)[0]
        else:
            s = cut
    s = s.strip(" .-_")
    if not s:
        return slugify_vi(text)
    if s.upper() in _WINDOWS_RESERVED_NAMES:
        s = f"{s}_ep"
    return s


def normalize_windows_dir_path(path: str) -> str:
    """Strip invalid trailing spaces/dots from each Windows directory segment."""
    raw = (path or "").strip()
    if not raw:
        return ""
    norm = os.path.normpath(raw)
    drive, tail = os.path.splitdrive(norm)
    has_root = tail.startswith(os.sep)
    parts = [p for p in tail.split(os.sep) if p]
    cleaned: List[str] = []
    for p in parts:
        if p in (".", ".."):
            cleaned.append(p)
        else:
            cp = p.rstrip(" .")
            if cp:
                cleaned.append(cp)
    joined = os.sep.join(cleaned)
    if drive:
        return f"{drive}{os.sep if has_root else ''}{joined}"
    return (os.sep if has_root else "") + joined


def safe_file_prefix(text: str) -> str:
    """Convert topic name into clean Camel_Snake filename prefix."""
    slug = slugify_vi(text)
    parts = [p.capitalize() for p in slug.split("-") if p]
    return "_".join(parts)[:64] or "KiLa_Episode"


# ---------------------------------------------------------------------------
# Config persistence
# ---------------------------------------------------------------------------

def normalize_duration_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure flexible duration settings stay within valid bounds and never exceed 25 minutes."""
    mode = str(cfg.get("duration_mode") or "auto").strip().lower()
    if mode not in ("auto", "fixed"):
        mode = "auto"
    try:
        max_d = int(cfg.get("max_duration_min") or DEFAULT_MAX_DURATION_MIN)
    except Exception:
        max_d = DEFAULT_MAX_DURATION_MIN
    max_d = max(5, min(HARD_MAX_DURATION_MIN, max_d))

    try:
        min_d = int(cfg.get("min_duration_min") or DEFAULT_MIN_DURATION_MIN)
    except Exception:
        min_d = DEFAULT_MIN_DURATION_MIN
    min_d = max(5, min(max_d, min_d))

    try:
        tgt_d = int(cfg.get("target_duration_min") or 15)
    except Exception:
        tgt_d = 15
    tgt_d = max(min_d, min(max_d, tgt_d))

    cfg["duration_mode"] = mode
    cfg["min_duration_min"] = min_d
    cfg["max_duration_min"] = max_d
    cfg["target_duration_min"] = tgt_d
    return cfg


def load_config() -> Dict[str, Any]:
    with _LOCK:
        stored = _read_json(CONFIG_PATH, {})
        cfg = dict(DEFAULT_CONFIG)
        if isinstance(stored, dict):
            cfg.update(stored)
        return normalize_duration_config(cfg)


def save_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    with _LOCK:
        cfg = load_config()
        for k, v in updates.items():
            if k in DEFAULT_CONFIG:
                cfg[k] = v
        normalize_duration_config(cfg)
        _write_json(CONFIG_PATH, cfg)
        return cfg


def get_effective_tts_model(cfg: Dict[str, Any]) -> str:
    custom = (cfg.get("custom_tts_model") or "").strip()
    return custom if custom else (cfg.get("tts_model") or "gemini-3.8-flash-tts").strip()


def resolve_output_dir(cfg: Optional[Dict[str, Any]] = None) -> str:
    """Resolve the active root directory where finished documentary episodes are exported."""
    raw = str((cfg or {}).get("output_dir") or "").strip()
    return normalize_windows_dir_path(raw or DEFAULT_VIDEOS_DIR)


def get_video_search_roots(content_dir: str, output_dir: Optional[str] = None) -> List[str]:
    """Return deduplicated video roots ordered by priority (active output_dir first, legacy <content_dir>/videos second)."""
    candidates = [
        normalize_windows_dir_path(str(output_dir or "").strip() or DEFAULT_VIDEOS_DIR),
    ]
    if content_dir:
        candidates.append(normalize_windows_dir_path(os.path.join(content_dir, "videos")))
    roots: List[str] = []
    seen: Set[str] = set()
    for c in candidates:
        if not c:
            continue
        key = os.path.normcase(os.path.abspath(c))
        if key not in seen:
            seen.add(key)
            roots.append(c)
    return roots


# ---------------------------------------------------------------------------
# Antigravity Accounts Store (OAuth Manual Login + Gemini API Key Profiles)
# ---------------------------------------------------------------------------

def _default_accounts_store() -> Dict[str, Any]:
    return {
        "active_account_id": DEFAULT_OAUTH_ACCOUNT_ID,
        "last_logged_in_oauth_id": DEFAULT_OAUTH_ACCOUNT_ID,
        "auto_failover_accounts": True,
        "rotation_strategy": "priority",  # priority | round_robin | least_used
        "quota_cooldown_minutes": 30,
        "accounts": [
            {
                "id": DEFAULT_OAUTH_ACCOUNT_ID,
                "name": "Tài khoản Antigravity mặc định (OAuth)",
                "auth_type": "oauth",
                "tier": "pro",
                "status": "ready",  # ready | needs_login | quota_exhausted
                "enabled": True,
                "use_g1_credits": False,
                "use_for_tts": False,
                "preferred_model": "",
                "email_hint": "",
                "note": "Phiên Google OAuth mặc định đang đăng nhập trên agy.exe",
                "gemini_api_key": "",
                "adc_credentials_path": "",
                "adc_quota_project": "",
                "adc_location": "global",
                "cooldown_until": 0.0,
                "runs_count": 0,
                "videos_completed": 0,
                "quota_hits": 0,
                "last_error": "",
                "last_verified_at": "",
                "last_used_at": "",
                "created_at": now_iso(),
            }
        ],
    }


def _normalize_account_entry(raw: Dict[str, Any]) -> Dict[str, Any]:
    auth_type = str(raw.get("auth_type") or "oauth").strip().lower()
    if auth_type not in ("oauth", "gemini_api", "adc"):
        auth_type = "oauth"
    default_tier = "payg" if auth_type == "adc" else ("free" if auth_type == "gemini_api" else "pro")
    tier = str(raw.get("tier") or default_tier).strip().lower()
    if tier not in ("free", "pro", "ultra", "payg"):
        tier = default_tier
    status = str(raw.get("status") or ("ready" if auth_type in ("gemini_api", "adc") else "needs_login")).strip()
    if status not in ("ready", "needs_login", "quota_exhausted"):
        status = "needs_login" if auth_type == "oauth" else "ready"
    try:
        cooldown_until = float(raw.get("cooldown_until") or 0.0)
    except Exception:
        cooldown_until = 0.0
    return {
        "id": str(raw.get("id") or f"acc_{uuid.uuid4().hex[:8]}"),
        "name": str(raw.get("name") or "Tài khoản Antigravity").strip(),
        "auth_type": auth_type,
        "tier": tier,
        "status": status,
        "enabled": bool(raw.get("enabled", True)),
        "use_g1_credits": bool(raw.get("use_g1_credits", False)),
        "use_for_tts": bool(raw.get("use_for_tts", False)),
        "preferred_model": str(raw.get("preferred_model") or "").strip(),
        "email_hint": str(raw.get("email_hint") or "").strip(),
        "note": str(raw.get("note") or "").strip(),
        "gemini_api_key": str(raw.get("gemini_api_key") or "").strip(),
        "adc_credentials_path": str(raw.get("adc_credentials_path") or "").strip(),
        "adc_quota_project": str(raw.get("adc_quota_project") or "").strip(),
        "adc_location": str(raw.get("adc_location") or "global").strip() or "global",
        "cooldown_until": cooldown_until,
        "runs_count": int(raw.get("runs_count") or 0),
        "videos_completed": int(raw.get("videos_completed") or 0),
        "quota_hits": int(raw.get("quota_hits") or 0),
        "last_error": str(raw.get("last_error") or ""),
        "last_verified_at": str(raw.get("last_verified_at") or ""),
        "last_used_at": str(raw.get("last_used_at") or ""),
        "created_at": str(raw.get("created_at") or now_iso()),
    }


def mask_secret(secret: str) -> str:
    s = (secret or "").strip()
    if not s:
        return ""
    if len(s) <= 10:
        return "*" * len(s)
    return f"{s[:6]}...{s[-4:]}"


def _sanitize_account(acc: Dict[str, Any]) -> Dict[str, Any]:
    key = (acc.get("gemini_api_key") or "").strip()
    out = dict(acc)
    out.pop("gemini_api_key", None)
    out["has_api_key"] = bool(key)
    out["gemini_api_key_masked"] = mask_secret(key)
    out["instant_switch"] = acc.get("auth_type") in ("gemini_api", "adc")
    cd_until = float(acc.get("cooldown_until") or 0.0)
    out["cooldown_remaining_sec"] = max(0, int(cd_until - time.time())) if cd_until > 0 else 0
    return out


def load_accounts_store() -> Dict[str, Any]:
    with _LOCK:
        stored = _read_json(ACCOUNTS_PATH, None)
        if not isinstance(stored, dict) or not isinstance(stored.get("accounts"), list) or not stored["accounts"]:
            store = _default_accounts_store()
            _write_json(ACCOUNTS_PATH, store)
            return store

        accounts = [_normalize_account_entry(a) for a in stored["accounts"] if isinstance(a, dict)]
        if not accounts:
            store = _default_accounts_store()
            _write_json(ACCOUNTS_PATH, store)
            return store

        ids = {a["id"] for a in accounts}
        active_id = str(stored.get("active_account_id") or "")
        if active_id not in ids:
            active_id = accounts[0]["id"]

        last_oauth = str(stored.get("last_logged_in_oauth_id") or "")
        if last_oauth and last_oauth not in ids:
            last_oauth = ""

        rotation = str(stored.get("rotation_strategy") or "priority").strip().lower()
        if rotation not in ("priority", "round_robin", "least_used"):
            rotation = "priority"
        try:
            cd_min = max(5, min(1440, int(stored.get("quota_cooldown_minutes") or 30)))
        except Exception:
            cd_min = 30

        now_ts = time.time()
        recovered = False
        for acc in accounts:
            cd_until = float(acc.get("cooldown_until") or 0.0)
            if acc.get("status") == "quota_exhausted" and cd_until > 0 and now_ts >= cd_until:
                if acc["auth_type"] == "oauth" and last_oauth != acc["id"]:
                    acc["status"] = "needs_login"
                else:
                    acc["status"] = "ready"
                acc["cooldown_until"] = 0.0
                acc["last_error"] = ""
                recovered = True

        store = {
            "active_account_id": active_id,
            "last_logged_in_oauth_id": last_oauth,
            "auto_failover_accounts": bool(stored.get("auto_failover_accounts", True)),
            "rotation_strategy": rotation,
            "quota_cooldown_minutes": cd_min,
            "accounts": accounts,
        }
        if recovered:
            _write_json(ACCOUNTS_PATH, store)
        return store


def save_accounts_store(store: Dict[str, Any]) -> Dict[str, Any]:
    with _LOCK:
        _write_json(ACCOUNTS_PATH, store)
        return store


def get_accounts_public_payload() -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        active_id = store["active_account_id"]
        sanitized = [_sanitize_account(a) for a in store["accounts"]]
        active_acc = next((a for a in sanitized if a["id"] == active_id), sanitized[0])
        summary = {
            "total": len(sanitized),
            "enabled": sum(1 for a in sanitized if a.get("enabled", True)),
            "ready": sum(1 for a in sanitized if a.get("enabled", True) and a.get("status") == "ready"),
            "needs_login": sum(1 for a in sanitized if a.get("status") == "needs_login"),
            "quota_exhausted": sum(1 for a in sanitized if a.get("status") == "quota_exhausted"),
            "api_key_count": sum(1 for a in sanitized if a.get("auth_type") == "gemini_api"),
            "adc_count": sum(1 for a in sanitized if a.get("auth_type") == "adc"),
            "oauth_count": sum(1 for a in sanitized if a.get("auth_type") == "oauth"),
            "instant_switch_count": sum(1 for a in sanitized if a.get("instant_switch") and a.get("enabled", True)),
        }
        return {
            "active_account_id": active_id,
            "last_logged_in_oauth_id": store.get("last_logged_in_oauth_id", ""),
            "auto_failover_accounts": bool(store.get("auto_failover_accounts", True)),
            "rotation_strategy": store.get("rotation_strategy", "priority"),
            "quota_cooldown_minutes": int(store.get("quota_cooldown_minutes") or 30),
            "summary": summary,
            "active_account": active_acc,
            "accounts": sanitized,
        }


def get_account_by_id(account_id: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        for a in store["accounts"]:
            if a["id"] == account_id:
                return dict(a)
        return None


def get_active_account() -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        active_id = store["active_account_id"]
        for a in store["accounts"]:
            if a["id"] == active_id:
                return dict(a)
        return dict(store["accounts"][0])


def add_account(data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    with _LOCK:
        name = str(data.get("name") or "").strip()
        if not name:
            raise ValueError("Vui lòng nhập tên gợi nhớ cho tài khoản.")
        auth_type = str(data.get("auth_type") or "oauth").strip().lower()
        if auth_type not in ("oauth", "gemini_api", "adc"):
            raise ValueError("Loại tài khoản phải là oauth, gemini_api hoặc adc.")

        gemini_api_key = str(data.get("gemini_api_key") or "").strip()
        adc_path = str(data.get("adc_credentials_path") or "").strip()
        adc_project = str(data.get("adc_quota_project") or "").strip()
        adc_location = str(data.get("adc_location") or "global").strip() or "global"
        if auth_type == "gemini_api" and not gemini_api_key:
            raise ValueError("Vui lòng nhập Gemini API Key cho tài khoản dạng API Key.")
        if auth_type == "adc" and not (adc_path or adc_project):
            raise ValueError("Vui lòng nhập file JSON Credentials hoặc Project ID cho Google Cloud ADC.")

        store = load_accounts_store()
        new_acc = _normalize_account_entry({
            "id": f"acc_{uuid.uuid4().hex[:8]}",
            "name": name,
            "auth_type": auth_type,
            "tier": data.get("tier") or "",
            "status": "needs_login" if auth_type == "oauth" else "ready",
            "use_g1_credits": bool(data.get("use_g1_credits", False)),
            "use_for_tts": bool(data.get("use_for_tts", False)) if auth_type == "gemini_api" else False,
            "preferred_model": str(data.get("preferred_model") or "").strip(),
            "email_hint": str(data.get("email_hint") or "").strip(),
            "note": str(data.get("note") or "").strip(),
            "gemini_api_key": gemini_api_key if auth_type == "gemini_api" else "",
            "adc_credentials_path": adc_path if auth_type == "adc" else "",
            "adc_quota_project": adc_project if auth_type == "adc" else "",
            "adc_location": adc_location if auth_type == "adc" else "global",
            "last_verified_at": "",
            "last_used_at": "",
            "created_at": now_iso(),
        })
        store["accounts"].append(new_acc)
        if data.get("select_now"):
            store["active_account_id"] = new_acc["id"]
        save_accounts_store(store)
        return _sanitize_account(new_acc), get_accounts_public_payload()


def update_account(account_id: str, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        target = next((a for a in store["accounts"] if a["id"] == account_id), None)
        if target is None:
            return None, get_accounts_public_payload()

        if "name" in data and str(data.get("name") or "").strip():
            target["name"] = str(data["name"]).strip()
        if "tier" in data and str(data.get("tier") or "").strip().lower() in ("free", "pro", "ultra", "payg"):
            target["tier"] = str(data["tier"]).strip().lower()
        if "email_hint" in data:
            target["email_hint"] = str(data.get("email_hint") or "").strip()
        if "preferred_model" in data:
            target["preferred_model"] = str(data.get("preferred_model") or "").strip()
        if "note" in data:
            target["note"] = str(data.get("note") or "").strip()
        if "use_g1_credits" in data:
            target["use_g1_credits"] = bool(data.get("use_g1_credits"))
        if "use_for_tts" in data:
            target["use_for_tts"] = bool(data.get("use_for_tts"))
        if target["auth_type"] == "gemini_api" and "gemini_api_key" in data:
            new_key = str(data.get("gemini_api_key") or "").strip()
            if new_key:
                target["gemini_api_key"] = new_key
                target["status"] = "ready"
                target["cooldown_until"] = 0.0
        if target["auth_type"] == "adc":
            if "adc_credentials_path" in data:
                target["adc_credentials_path"] = str(data.get("adc_credentials_path") or "").strip()
            if "adc_quota_project" in data:
                target["adc_quota_project"] = str(data.get("adc_quota_project") or "").strip()
            if "adc_location" in data:
                target["adc_location"] = str(data.get("adc_location") or "global").strip() or "global"
            if target["status"] == "needs_login":
                target["status"] = "ready"

        save_accounts_store(store)
        return _sanitize_account(target), get_accounts_public_payload()


def delete_account(account_id: str) -> Tuple[bool, str, Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        if len(store["accounts"]) <= 1:
            return False, "Không thể xóa tài khoản cuối cùng.", get_accounts_public_payload()
        idx = next((i for i, a in enumerate(store["accounts"]) if a["id"] == account_id), -1)
        if idx < 0:
            return False, "Không tìm thấy tài khoản cần xóa.", get_accounts_public_payload()

        store["accounts"].pop(idx)
        if store.get("last_logged_in_oauth_id") == account_id:
            store["last_logged_in_oauth_id"] = ""

        if store["active_account_id"] == account_id:
            next_acc = store["accounts"][0]
            store["active_account_id"] = next_acc["id"]
            if next_acc["auth_type"] == "oauth" and store.get("last_logged_in_oauth_id") != next_acc["id"]:
                next_acc["status"] = "needs_login"

        save_accounts_store(store)
        return True, "Đã xóa tài khoản.", get_accounts_public_payload()


def select_account(account_id: str) -> Tuple[Optional[Dict[str, Any]], bool, Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        target = next((a for a in store["accounts"] if a["id"] == account_id), None)
        if target is None:
            return None, False, get_accounts_public_payload()

        store["active_account_id"] = account_id
        target["enabled"] = True
        if target["auth_type"] == "oauth":
            needs_login = (
                store.get("last_logged_in_oauth_id") != account_id
                or target.get("status") == "needs_login"
            )
            if needs_login:
                target["status"] = "needs_login"
        elif target["auth_type"] == "adc":
            has_adc = bool((target.get("adc_credentials_path") or "").strip() or (target.get("adc_quota_project") or "").strip())
            needs_login = not has_adc
            if has_adc and target.get("status") == "needs_login":
                target["status"] = "ready"
        else:
            has_key = bool((target.get("gemini_api_key") or "").strip())
            needs_login = not has_key
            if has_key and target.get("status") == "needs_login":
                target["status"] = "ready"

        save_accounts_store(store)
        return _sanitize_account(target), needs_login, get_accounts_public_payload()


def mark_oauth_login_started(account_id: str) -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        prev_oauth = store.get("last_logged_in_oauth_id", "")
        for acc in store["accounts"]:
            if acc["id"] == account_id:
                acc["status"] = "needs_login"
                acc["enabled"] = True
            elif prev_oauth and acc["id"] == prev_oauth and acc["auth_type"] == "oauth":
                acc["status"] = "needs_login"
        store["last_logged_in_oauth_id"] = ""
        if any(a["id"] == account_id for a in store["accounts"]):
            store["active_account_id"] = account_id
        save_accounts_store(store)
        return get_accounts_public_payload()


def mark_account_status(
    account_id: str,
    status: str,
    verified: bool = False,
    used: bool = False,
) -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        target = next((a for a in store["accounts"] if a["id"] == account_id), None)
        if target is not None:
            if status in ("ready", "needs_login", "quota_exhausted"):
                target["status"] = status
                if status == "ready":
                    target["last_error"] = ""
                    target["cooldown_until"] = 0.0
                elif status == "quota_exhausted":
                    cd_min = max(5, min(1440, int(store.get("quota_cooldown_minutes") or 30)))
                    target["cooldown_until"] = time.time() + cd_min * 60.0
            if verified:
                target["last_verified_at"] = now_iso()
                if target["auth_type"] == "oauth" and status == "ready":
                    store["last_logged_in_oauth_id"] = account_id
                    for other in store["accounts"]:
                        if other["id"] != account_id and other["auth_type"] == "oauth":
                            other["status"] = "needs_login"
            if used:
                target["last_used_at"] = now_iso()
            save_accounts_store(store)
        return get_accounts_public_payload()


def set_accounts_settings(updates: Dict[str, Any]) -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        if "auto_failover_accounts" in updates:
            store["auto_failover_accounts"] = bool(updates["auto_failover_accounts"])
        if "rotation_strategy" in updates:
            rot = str(updates.get("rotation_strategy") or "priority").strip().lower()
            if rot in ("priority", "round_robin", "least_used"):
                store["rotation_strategy"] = rot
        if "quota_cooldown_minutes" in updates:
            try:
                store["quota_cooldown_minutes"] = max(5, min(1440, int(updates["quota_cooldown_minutes"])))
            except Exception:
                pass
        save_accounts_store(store)
        return get_accounts_public_payload()


def move_account(account_id: str, direction: str) -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        accounts = store["accounts"]
        idx = next((i for i, a in enumerate(accounts) if a["id"] == account_id), -1)
        if idx >= 0:
            if direction == "up" and idx > 0:
                accounts[idx - 1], accounts[idx] = accounts[idx], accounts[idx - 1]
            elif direction == "down" and idx < len(accounts) - 1:
                accounts[idx + 1], accounts[idx] = accounts[idx], accounts[idx + 1]
            save_accounts_store(store)
        return get_accounts_public_payload()


def toggle_account_enabled(account_id: str, enabled: Optional[bool] = None) -> Tuple[bool, str, Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        accounts = store["accounts"]
        target = next((a for a in accounts if a["id"] == account_id), None)
        if target is None:
            return False, "Không tìm thấy tài khoản.", get_accounts_public_payload()

        new_val = (not target.get("enabled", True)) if enabled is None else bool(enabled)
        if not new_val:
            other_enabled = [a for a in accounts if a["id"] != account_id and a.get("enabled", True)]
            if not other_enabled:
                return False, "Phải giữ ít nhất 1 tài khoản đang bật.", get_accounts_public_payload()
            target["enabled"] = False
            if store["active_account_id"] == account_id:
                next_acc = other_enabled[0]
                store["active_account_id"] = next_acc["id"]
                if next_acc["auth_type"] == "oauth" and store.get("last_logged_in_oauth_id") != next_acc["id"]:
                    next_acc["status"] = "needs_login"
        else:
            target["enabled"] = True

        save_accounts_store(store)
        state_lbl = "bật" if target["enabled"] else "tắt"
        return True, f"Đã {state_lbl} tài khoản '{target['name']}'.", get_accounts_public_payload()


def reset_account_status(account_id: Optional[str] = None) -> Tuple[int, Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        count = 0
        for acc in store["accounts"]:
            if account_id and acc["id"] != account_id:
                continue
            if acc.get("status") == "quota_exhausted":
                if acc["auth_type"] == "oauth" and store.get("last_logged_in_oauth_id") != acc["id"]:
                    acc["status"] = "needs_login"
                else:
                    acc["status"] = "ready"
                acc["cooldown_until"] = 0.0
                acc["last_error"] = ""
                count += 1
            elif account_id and (acc.get("last_error") or acc.get("cooldown_until")):
                acc["last_error"] = ""
                acc["cooldown_until"] = 0.0
        if count > 0 or account_id:
            save_accounts_store(store)
        return count, get_accounts_public_payload()


def bulk_add_gemini_api_accounts(
    lines_text: str,
    use_for_tts: bool = True,
    preferred_model: str = "",
) -> Tuple[int, List[str], Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        existing_keys = {
            (a.get("gemini_api_key") or "").strip()
            for a in store["accounts"]
            if a.get("auth_type") == "gemini_api" and (a.get("gemini_api_key") or "").strip()
        }
        api_counter = sum(1 for a in store["accounts"] if a.get("auth_type") == "gemini_api")
        added = 0
        warnings: List[str] = []

        for raw_line in (lines_text or "").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            name = ""
            key = ""
            if "|" in line:
                left, right = line.split("|", 1)
                name, key = left.strip(), right.strip()
            elif "," in line:
                left, right = line.split(",", 1)
                name, key = left.strip(), right.strip()
            else:
                key = line

            if not key or len(key) < 12 or " " in key:
                warnings.append(f"Bỏ qua dòng không hợp lệ: {line[:32]}")
                continue
            if key in existing_keys:
                warnings.append(f"Bỏ qua API Key trùng lặp ({mask_secret(key)})")
                continue

            api_counter += 1
            if not name:
                name = f"Gemini API #{api_counter}"

            new_acc = _normalize_account_entry({
                "id": f"acc_{uuid.uuid4().hex[:8]}",
                "name": name,
                "auth_type": "gemini_api",
                "status": "ready",
                "enabled": True,
                "use_for_tts": bool(use_for_tts),
                "preferred_model": (preferred_model or "").strip(),
                "gemini_api_key": key,
                "created_at": now_iso(),
            })
            store["accounts"].append(new_acc)
            existing_keys.add(key)
            added += 1

        if added > 0:
            save_accounts_store(store)
        return added, warnings, get_accounts_public_payload()


def record_account_event(
    account_id: str,
    inc_runs: bool = False,
    inc_videos: bool = False,
    inc_quota_hits: bool = False,
    last_error: Optional[str] = None,
) -> None:
    if not account_id:
        return
    with _LOCK:
        store = load_accounts_store()
        target = next((a for a in store["accounts"] if a["id"] == account_id), None)
        if target is None:
            return
        if inc_runs:
            target["runs_count"] = int(target.get("runs_count") or 0) + 1
            target["last_used_at"] = now_iso()
        if inc_videos:
            target["videos_completed"] = int(target.get("videos_completed") or 0) + 1
        if inc_quota_hits:
            target["quota_hits"] = int(target.get("quota_hits") or 0) + 1
        if last_error is not None:
            target["last_error"] = str(last_error)[:240]
        save_accounts_store(store)


def _is_account_runnable(cand: Dict[str, Any], last_oauth: str, require_tts_key: bool = False) -> bool:
    if not cand.get("enabled", True):
        return False
    if cand.get("status") != "ready":
        return False
    if float(cand.get("cooldown_until") or 0.0) > time.time():
        return False
    atype = cand.get("auth_type")
    if atype == "oauth":
        return (not require_tts_key) and cand["id"] == last_oauth
    if atype == "adc":
        if require_tts_key:
            return False
        return bool((cand.get("adc_credentials_path") or "").strip() or (cand.get("adc_quota_project") or "").strip())
    if atype == "gemini_api":
        if not (cand.get("gemini_api_key") or "").strip():
            return False
        if require_tts_key and not cand.get("use_for_tts"):
            return False
        return True
    return False


def get_next_ready_failover_account(
    exclude_ids: Set[str],
    require_tts_key: bool = False,
) -> Optional[Dict[str, Any]]:
    """Find next enabled & ready account respecting rotation_strategy, switch active_account_id, and return it."""
    with _LOCK:
        store = load_accounts_store()
        accounts = store["accounts"]
        if not accounts:
            return None
        active_id = store.get("active_account_id", "")
        last_oauth = store.get("last_logged_in_oauth_id", "")
        strategy = store.get("rotation_strategy", "priority")

        if strategy == "least_used":
            ordered = sorted(
                accounts,
                key=lambda a: (
                    int(a.get("quota_hits") or 0),
                    int(a.get("runs_count") or 0),
                    int(a.get("videos_completed") or 0),
                ),
            )
        elif strategy == "priority":
            ordered = [a for a in accounts if a["id"] != active_id]
        else:
            start_idx = next((i for i, a in enumerate(accounts) if a["id"] == active_id), -1)
            ordered = accounts[start_idx + 1:] + accounts[:max(0, start_idx + 1)]

        for cand in ordered:
            cid = cand["id"]
            if cid in exclude_ids:
                continue
            if not _is_account_runnable(cand, last_oauth, require_tts_key=require_tts_key):
                continue
            store["active_account_id"] = cid
            save_accounts_store(store)
            return dict(cand)
        return None


def pick_best_account() -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """Pick the healthiest ready account (preferring 1-click instant switch & fewest quota hits)."""
    with _LOCK:
        store = load_accounts_store()
        accounts = store["accounts"]
        last_oauth = store.get("last_logged_in_oauth_id", "")
        runnable = [
            (idx, a) for idx, a in enumerate(accounts)
            if _is_account_runnable(a, last_oauth, require_tts_key=False)
        ]
        if not runnable:
            return None, get_accounts_public_payload()
        tier_rank = {"ultra": 0, "pro": 1, "payg": 2, "free": 3}
        _, best = min(
            runnable,
            key=lambda pair: (
                0 if pair[1].get("auth_type") in ("gemini_api", "adc") else 1,
                int(pair[1].get("quota_hits") or 0),
                int(pair[1].get("runs_count") or 0),
                tier_rank.get(str(pair[1].get("tier") or "free"), 3),
                pair[0],
            ),
        )
        store["active_account_id"] = best["id"]
        save_accounts_store(store)
        return _sanitize_account(best), get_accounts_public_payload()


def export_accounts_payload() -> Dict[str, Any]:
    with _LOCK:
        store = load_accounts_store()
        return {
            "version": 2,
            "exported_at": now_iso(),
            "auto_failover_accounts": bool(store.get("auto_failover_accounts", True)),
            "rotation_strategy": store.get("rotation_strategy", "priority"),
            "quota_cooldown_minutes": int(store.get("quota_cooldown_minutes") or 30),
            "accounts": list(store["accounts"]),
        }


def import_accounts_payload(data: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    with _LOCK:
        store = load_accounts_store()
        raw_list = data.get("accounts") if isinstance(data, dict) else None
        if not isinstance(raw_list, list):
            raise ValueError("File JSON không hợp lệ (thiếu danh sách 'accounts').")

        existing_ids = {a["id"] for a in store["accounts"]}
        existing_keys = {
            (a.get("gemini_api_key") or "").strip()
            for a in store["accounts"]
            if a.get("auth_type") == "gemini_api" and (a.get("gemini_api_key") or "").strip()
        }
        existing_adcs = {
            ((a.get("adc_credentials_path") or "").strip(), (a.get("adc_quota_project") or "").strip())
            for a in store["accounts"]
            if a.get("auth_type") == "adc"
        }
        added = 0
        for raw in raw_list:
            if not isinstance(raw, dict):
                continue
            entry = _normalize_account_entry(raw)
            if entry["id"] in existing_ids:
                continue
            if entry["auth_type"] == "gemini_api":
                k = entry.get("gemini_api_key", "")
                if not k or k in existing_keys:
                    continue
                existing_keys.add(k)
            elif entry["auth_type"] == "adc":
                adc_sig = (entry.get("adc_credentials_path", ""), entry.get("adc_quota_project", ""))
                if not any(adc_sig) or adc_sig in existing_adcs:
                    continue
                existing_adcs.add(adc_sig)
            existing_ids.add(entry["id"])
            if entry["auth_type"] == "oauth" and entry["id"] != store.get("last_logged_in_oauth_id"):
                entry["status"] = "needs_login"
            store["accounts"].append(entry)
            added += 1

        if "rotation_strategy" in data and str(data["rotation_strategy"]).lower() in ("priority", "round_robin", "least_used"):
            store["rotation_strategy"] = str(data["rotation_strategy"]).lower()
        if "quota_cooldown_minutes" in data:
            try:
                store["quota_cooldown_minutes"] = max(5, min(1440, int(data["quota_cooldown_minutes"])))
            except Exception:
                pass
        save_accounts_store(store)
        return added, get_accounts_public_payload()


# ---------------------------------------------------------------------------
# Topic Queue (Mode 1)
# ---------------------------------------------------------------------------

def load_queue() -> List[Dict[str, Any]]:
    with _LOCK:
        items = _read_json(QUEUE_PATH, [])
        return items if isinstance(items, list) else []


def save_queue(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    with _LOCK:
        _write_json(QUEUE_PATH, items)
        return items


def add_queue_items(titles_or_items: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    with _LOCK:
        items = load_queue()
        for entry in titles_or_items:
            title = (entry.get("title") or "").strip()
            if not title:
                continue
            note = (entry.get("note") or "").strip()
            items.append({
                "id": uuid.uuid4().hex[:10],
                "title": title,
                "note": note,
                "status": "pending",  # pending | running | done | failed
                "folder": "",
                "error": "",
                "created_at": now_iso(),
                "updated_at": now_iso(),
            })
        save_queue(items)
        return items


def update_queue_item(item_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
    with _LOCK:
        items = load_queue()
        target = None
        for item in items:
            if item.get("id") == item_id:
                item.update(fields)
                item["updated_at"] = now_iso()
                target = item
                break
        if target is not None:
            save_queue(items)
        return target


def delete_queue_item(item_id: str) -> List[Dict[str, Any]]:
    with _LOCK:
        items = [it for it in load_queue() if it.get("id") != item_id]
        save_queue(items)
        return items


def move_queue_item(item_id: str, direction: str) -> List[Dict[str, Any]]:
    with _LOCK:
        items = load_queue()
        idx = next((i for i, it in enumerate(items) if it.get("id") == item_id), -1)
        if idx < 0:
            return items
        if direction == "up" and idx > 0:
            items[idx - 1], items[idx] = items[idx], items[idx - 1]
        elif direction == "down" and idx < len(items) - 1:
            items[idx + 1], items[idx] = items[idx], items[idx + 1]
        save_queue(items)
        return items


def get_next_pending_queue_item() -> Optional[Dict[str, Any]]:
    with _LOCK:
        for it in load_queue():
            if it.get("status") == "pending":
                return dict(it)
        return None


def recover_stale_running_queue_items() -> int:
    """Reset any queue items stuck in 'running' (e.g. from crash/restart) and normalize folder paths."""
    with _LOCK:
        items = load_queue()
        changed = False
        recovered = 0
        for it in items:
            if it.get("folder"):
                norm_folder = normalize_windows_dir_path(str(it["folder"]))
                if norm_folder and norm_folder != it["folder"]:
                    it["folder"] = norm_folder
                    changed = True
            if it.get("status") == "running":
                it["status"] = "pending"
                it["error"] = "Tự khôi phục từ phiên gián đoạn trước — sẽ chạy tiếp từ checkpoint."
                it["updated_at"] = now_iso()
                recovered += 1
                changed = True
        if changed:
            save_queue(items)
        return recovered


# ---------------------------------------------------------------------------
# Produced Topics Ledger (Duplicate Guard)
# ---------------------------------------------------------------------------

def load_ledger() -> List[Dict[str, Any]]:
    with _LOCK:
        items = _read_json(LEDGER_PATH, [])
        return items if isinstance(items, list) else []


def record_produced_topic(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    with _LOCK:
        items = load_ledger()
        slug = entry.get("slug") or slugify_vi(entry.get("title", ""))
        existing = next((i for i, it in enumerate(items) if it.get("slug") == slug), None)
        record = {
            "slug": slug,
            "title": entry.get("title", slug),
            "folder_name": entry.get("folder_name", slug),
            "folder_path": entry.get("folder_path", ""),
            "mode": entry.get("mode", "auto_niche"),
            "pillar": entry.get("pillar", ""),
            "video_file": entry.get("video_file", ""),
            "thumbnail_file": entry.get("thumbnail_file", ""),
            "completed_at": now_iso(),
        }
        if existing is not None:
            items[existing] = record
        else:
            items.insert(0, record)
        _write_json(LEDGER_PATH, items)
        return items


def get_all_produced_topics(content_dir: str, output_dir: Optional[str] = None) -> List[str]:
    """Combine existing folder names in active output_dir + legacy <content_dir>/videos and ledger titles/slugs."""
    seen: List[str] = []
    seen_norm = set()

    def _add(val: str) -> None:
        v = (val or "").strip()
        if not v:
            return
        k = slugify_vi(v)
        if k not in seen_norm:
            seen_norm.add(k)
            seen.append(v)

    for it in load_ledger():
        _add(it.get("title", ""))
        _add(it.get("folder_name", ""))

    for videos_dir in get_video_search_roots(content_dir, output_dir):
        if os.path.isdir(videos_dir):
            for name in sorted(os.listdir(videos_dir)):
                full = os.path.join(videos_dir, name)
                if os.path.isdir(full) and not name.startswith("."):
                    brief_path = os.path.join(full, "00_topic_brief.json")
                    if os.path.exists(brief_path):
                        try:
                            with open(brief_path, "r", encoding="utf-8") as f:
                                brief = json.load(f)
                            _add(brief.get("title_vi") or brief.get("title") or name)
                        except Exception:
                            _add(name)
                    else:
                        _add(name)
    return seen


# ---------------------------------------------------------------------------
# System, FFmpeg, Antigravity, Disk, Keep-Awake & Folder Picker
# ---------------------------------------------------------------------------

def resolve_ffmpeg_exe() -> Optional[str]:
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    which = shutil.which("ffmpeg")
    if which:
        return which
    candidates = [
        r"C:\Users\Jax\AppData\Roaming\com.openselena.omniget\bin\ffmpeg.exe",
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def resolve_agy_exe(cfg: Optional[Dict[str, Any]] = None) -> Optional[str]:
    candidates = []
    if cfg and cfg.get("agy_exe"):
        candidates.append(cfg["agy_exe"])
    env_agy = os.environ.get("ANTIGRAVITY_AGENTAPI_EXE")
    if env_agy:
        candidates.append(env_agy)
    candidates.extend([
        DEFAULT_AGY_EXE,
        os.path.expanduser(r"~\.gemini\bin\agy.exe"),
        shutil.which("agy") or "",
    ])
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def get_disk_free_gb(path: str) -> float:
    try:
        target = path if os.path.exists(path) else os.path.dirname(path) or "C:\\"
        usage = shutil.disk_usage(target)
        return round(usage.free / (1024 ** 3), 2)
    except Exception:
        return 0.0


def set_keep_awake(enabled: bool) -> None:
    """Prevent Windows from sleeping while unattended rendering is active."""
    if os.name != "nt":
        return
    try:
        ES_CONTINUOUS = 0x80000000
        ES_SYSTEM_REQUIRED = 0x00000001
        ES_DISPLAY_REQUIRED = 0x00000002
        flags = (ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED) if enabled else ES_CONTINUOUS
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def inspect_workspace(content_dir: str, cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Check selected Content folder health and available engines."""
    exists = bool(content_dir and os.path.isdir(content_dir))
    skills_dir = os.path.join(content_dir, ".agents", "skills") if exists else ""
    has_idea = os.path.exists(os.path.join(skills_dir, "kila-idea-hunter", "SKILL.md"))
    has_doc = os.path.exists(os.path.join(skills_dir, "documentary-script-workflow", "SKILL.md"))
    has_anim = os.path.exists(os.path.join(skills_dir, "edit-2d-animation", "SKILL.md"))
    has_rig = os.path.exists(os.path.join(skills_dir, "edit-2d-animation", "scripts", "character_rig.py"))
    has_env = os.path.exists(os.path.join(skills_dir, "edit-2d-animation", "scripts", "environment_engine.py"))
    has_bgm = os.path.exists(
        os.path.join(skills_dir, "edit-2d-animation", "references", "audio", "pure_waves_bgm_10min.mp3")
    )
    has_watermark = os.path.exists(
        os.path.join(skills_dir, "edit-2d-animation", "references", "brand", "watermark_kila_lockup.png")
    )
    ffmpeg_exe = resolve_ffmpeg_exe()
    agy_exe = resolve_agy_exe(cfg)
    has_genai = False
    try:
        import google.genai  # noqa: F401
        has_genai = True
    except Exception:
        has_genai = False

    output_dir = resolve_output_dir(cfg)
    seen_ep_names: Set[str] = set()
    for videos_dir in get_video_search_roots(content_dir if exists else "", output_dir):
        if videos_dir and os.path.isdir(videos_dir):
            for name in os.listdir(videos_dir):
                if os.path.isdir(os.path.join(videos_dir, name)) and not name.startswith("."):
                    seen_ep_names.add(name.lower())
    video_count = len(seen_ep_names)

    return {
        "content_dir": content_dir,
        "output_dir": output_dir,
        "exists": exists,
        "skills_ok": has_idea and has_doc and has_anim,
        "engines_ok": has_rig and has_env and has_bgm,
        "has_watermark": has_watermark,
        "ffmpeg_ok": bool(ffmpeg_exe),
        "ffmpeg_exe": ffmpeg_exe or "",
        "agy_ok": bool(agy_exe),
        "agy_exe": agy_exe or "",
        "genai_ok": has_genai,
        "disk_free_gb": get_disk_free_gb(output_dir or (content_dir if exists else DEFAULT_CONTENT_DIR)),
        "video_count": video_count,
    }


def open_native_folder_dialog(
    initial_dir: str = "",
    description: str = "Chon thu muc Content chua bo skill KI LA",
) -> Optional[str]:
    """Open native Windows FolderBrowserDialog via PowerShell STA."""
    if os.name != "nt":
        return None
    safe_init = (initial_dir or DEFAULT_CONTENT_DIR).replace("'", "''")
    safe_desc = (description or "Chon thu muc").replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog; "
        f"$dlg.Description = '{safe_desc}'; "
        f"if (Test-Path '{safe_init}') {{ $dlg.SelectedPath = '{safe_init}' }}; "
        "$dlg.ShowNewFolderButton = $true; "
        "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; "
        "if ($dlg.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $dlg.SelectedPath }"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=120,
            encoding="utf-8",
            errors="replace",
        )
        chosen = (proc.stdout or "").strip()
        if chosen and os.path.isdir(chosen):
            return chosen
    except Exception:
        pass
    return None


def scan_videos_library(content_dir: str, output_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """Scan active output_dir and legacy <content_dir>/videos/* for documentary episodes."""
    episodes: List[Dict[str, Any]] = []
    seen_folders: Set[str] = set()
    for videos_dir in get_video_search_roots(content_dir, output_dir):
        if not os.path.isdir(videos_dir):
            continue
        for folder_name in os.listdir(videos_dir):
            ep_dir = os.path.join(videos_dir, folder_name)
            if not os.path.isdir(ep_dir) or folder_name.startswith("."):
                continue
            fkey = folder_name.lower()
            if fkey in seen_folders:
                continue
            seen_folders.add(fkey)

            files = os.listdir(ep_dir)
            mp4 = next((f for f in files if f.lower().endswith(".mp4")), "")
            thumb_png = next((f for f in files if "thumb" in f.lower() and f.lower().endswith(".png")), "")
            thumb_jpg = next((f for f in files if "thumb" in f.lower() and f.lower().endswith((".jpg", ".jpeg"))), "")
            thumb = thumb_jpg or thumb_png
            voice = next((f for f in files if f.lower().endswith((".wav", ".mp3")) and "voice" in f.lower()), "")
            if not voice:
                voice = next((f for f in files if f.lower().endswith((".wav", ".mp3"))), "")
            caption_file = next((f for f in files if "caption" in f.lower() and f.lower().endswith(".md")), "")
            script_file = next((f for f in files if "voiceover" in f.lower() and f.lower().endswith(".txt")), "")
            storyboard_file = next((f for f in files if "storyboard" in f.lower() and f.lower().endswith(".md")), "")

            title = folder_name.replace("-", " ").replace("_", " ").strip()
            pillar = ""
            thumbnail_hook = ""
            brief_path = os.path.join(ep_dir, "00_topic_brief.json")
            if os.path.exists(brief_path):
                try:
                    with open(brief_path, "r", encoding="utf-8") as f:
                        brief = json.load(f)
                    title = brief.get("title_vi") or brief.get("title") or title
                    pillar = brief.get("pillar") or ""
                    thumbnail_hook = brief.get("thumbnail_hook") or ""
                except Exception:
                    pass
            elif caption_file:
                try:
                    with open(os.path.join(ep_dir, caption_file), "r", encoding="utf-8") as f:
                        first_line = f.readline().strip().lstrip("# ").strip()
                    if first_line:
                        first_line = re.sub(r"^Gói\s+Tiêu\s+Đề.*?[—–-]\s*", "", first_line, flags=re.IGNORECASE)
                        first_line = re.sub(r"\s*\(`?KÌ LẠ`?\)\s*$", "", first_line, flags=re.IGNORECASE).strip()
                        if first_line:
                            title = first_line
                except Exception:
                    pass

            state_info = {}
            state_path = os.path.join(ep_dir, "pipeline_state.json")
            if os.path.exists(state_path):
                try:
                    with open(state_path, "r", encoding="utf-8") as f:
                        state_info = json.load(f)
                except Exception:
                    pass

            mp4_size_mb = 0.0
            if mp4:
                try:
                    mp4_size_mb = round(os.path.getsize(os.path.join(ep_dir, mp4)) / (1024 * 1024), 1)
                except Exception:
                    pass

            mtime = os.path.getmtime(ep_dir)
            complete = bool(mp4 and thumb)
            episodes.append({
                "folder_name": folder_name,
                "folder_path": ep_dir,
                "title": title,
                "pillar": pillar,
                "thumbnail_hook": thumbnail_hook,
                "mp4": mp4,
                "mp4_size_mb": mp4_size_mb,
                "thumbnail": thumb,
                "thumbnail_png": thumb_png,
                "voice": voice,
                "caption_file": caption_file,
                "script_file": script_file,
                "storyboard_file": storyboard_file,
                "complete": complete,
                "checkpoint": state_info,
                "modified_at": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                "_mtime": mtime,
            })

    episodes.sort(key=lambda e: e["_mtime"], reverse=True)
    for e in episodes:
        e.pop("_mtime", None)
    return episodes
