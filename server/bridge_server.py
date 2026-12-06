import argparse
import ctypes
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

try:
    from .ide_autoconfig import configure_detected_ides, detect_installed_ides
    from .mcp_queue import (
        MCP_PRO_MAX_REFS,
        MCP_TRIAL_MAX_REFS,
        MCP_TRIAL_MAX_RUNS,
        McpTaskQueue,
        PORTAL_PRO_URL,
        SENSITIVE_PATTERNS,
        normalize_allowlist,
    )
except ImportError:
    from ide_autoconfig import configure_detected_ides, detect_installed_ides
    from mcp_queue import (
        MCP_PRO_MAX_REFS,
        MCP_TRIAL_MAX_REFS,
        MCP_TRIAL_MAX_RUNS,
        McpTaskQueue,
        PORTAL_PRO_URL,
        SENSITIVE_PATTERNS,
        normalize_allowlist,
    )

IGNORE_DIRS = {
    "node_modules", ".git", ".next", "dist", "target",
    ".bridge_backup", "__pycache__", ".venv", "venv", "release"
}
BLOCKED_PATTERNS = SENSITIVE_PATTERNS
TRIAL_DAYS = 3
TRIAL_MAX_RUNS = 50
LICENSE_REVERIFY_TTL_SECONDS = 86400
DEFAULT_CLOUD_URL = "https://crypto-winter.xyz"
BRIDGE_VERSION = "1.1.0"
DEFAULT_HOME_DIR = Path.home() / ".chat2local"
EXEC_LOCK = threading.Lock()


def load_home_config(home_dir: Path) -> dict:
    cfg_path = home_dir / "config.json"
    if not cfg_path.exists():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_home_config(home_dir: Path, updates: dict) -> dict:
    home_dir.mkdir(parents=True, exist_ok=True)
    data = load_home_config(home_dir)
    data.update({k: v for k, v in updates.items() if v is not None})
    (home_dir / "config.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return data


def pick_directory_dialog(initial_dir: str = "") -> str | None:
    """Open a native OS folder picker dialog so users never need to type paths manually."""
    start = str(Path(initial_dir).expanduser()) if initial_dir else str(Path.home())
    if os.name == "nt":
        safe_start = start.replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog; "
            "$dlg.Description = '选择 Chat2Local 要锁定的本地项目文件夹'; "
            f"if (Test-Path -LiteralPath '{safe_start}') {{ $dlg.SelectedPath = '{safe_start}' }}; "
            "$owner = New-Object System.Windows.Forms.Form; $owner.TopMost = $true; "
            "if ($dlg.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $dlg.SelectedPath }"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            )
            chosen = (proc.stdout or "").strip().splitlines()
            if chosen and Path(chosen[-1]).is_dir():
                return str(Path(chosen[-1]).resolve())
            return None
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import filedialog

        root_win = tk.Tk()
        root_win.withdraw()
        try:
            root_win.attributes("-topmost", True)
        except Exception:
            pass
        chosen = filedialog.askdirectory(
            title="Select Chat2Local Workspace Folder",
            initialdir=start if Path(start).is_dir() else str(Path.home()),
        )
        root_win.destroy()
        if chosen and Path(chosen).is_dir():
            return str(Path(chosen).resolve())
    except Exception:
        pass
    return None


def disable_windows_quick_edit() -> bool:
    """Prevent accidental mouse clicks inside Windows console from freezing stdout/HTTP server."""
    if os.name != "nt":
        return False
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        if handle in (0, -1):
            return False
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        enable_quick_edit = 0x0040
        enable_insert = 0x0020
        enable_extended = 0x0080
        new_mode = (mode.value & ~(enable_quick_edit | enable_insert)) | enable_extended
        return bool(kernel32.SetConsoleMode(handle, new_mode))
    except Exception:
        return False


def kill_process_tree(pid: int) -> None:
    if not pid or pid <= 0:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                timeout=10,
                check=False,
            )
        else:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
    except Exception:
        pass


def _drain_stream(stream, chunks: list[bytes], max_bytes: int = 262144) -> None:
    total = 0
    try:
        while True:
            buf = stream.read(4096)
            if not buf:
                break
            if total < max_bytes:
                take = buf[: max_bytes - total]
                chunks.append(take)
                total += len(take)
    except Exception:
        pass
    finally:
        try:
            stream.close()
        except Exception:
            pass


def run_subprocess_tree(
    shell_args: list[str],
    cwd: Path,
    timeout: int = 120,
    abort_event: threading.Event | None = None,
    detach: bool = False,
) -> dict:
    timeout = max(1, min(int(timeout or 120), 600))
    kwargs: dict = {
        "cwd": str(cwd),
        "stdin": subprocess.DEVNULL,
        "close_fds": True,
    }
    if detach:
        kwargs["stdout"] = subprocess.DEVNULL
        kwargs["stderr"] = subprocess.DEVNULL
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
        else:
            kwargs["start_new_session"] = True
        proc = subprocess.Popen(shell_args, **kwargs)
        return {"ok": True, "exit_code": 0, "pid": proc.pid, "detached": True, "stdout": "", "stderr": ""}

    kwargs["stdout"] = subprocess.PIPE
    kwargs["stderr"] = subprocess.PIPE
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(shell_args, **kwargs)
    out_chunks: list[bytes] = []
    err_chunks: list[bytes] = []
    t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, out_chunks), daemon=True)
    t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, err_chunks), daemon=True)
    t_out.start()
    t_err.start()

    deadline = time.monotonic() + timeout
    timed_out = False
    aborted = False
    while proc.poll() is None:
        if abort_event is not None and abort_event.is_set():
            aborted = True
            kill_process_tree(proc.pid)
            break
        if time.monotonic() >= deadline:
            timed_out = True
            kill_process_tree(proc.pid)
            break
        time.sleep(0.12)

    try:
        proc.wait(timeout=3)
    except Exception:
        kill_process_tree(proc.pid)
    t_out.join(timeout=1.5)
    t_err.join(timeout=1.5)

    stdout = b"".join(out_chunks).decode("utf-8", errors="replace")
    stderr = b"".join(err_chunks).decode("utf-8", errors="replace")
    if aborted:
        return {
            "ok": False,
            "aborted": True,
            "exit_code": -1,
            "error": "命令已被用户手动中止（已清理子进程树）",
            "stdout": truncate(stdout, 4000),
            "stderr": truncate(stderr, 2000),
        }
    if timed_out:
        return {
            "ok": False,
            "timed_out": True,
            "exit_code": -1,
            "error": f"命令执行超过 {timeout}s 已自动中止并清理进程树（如启动常驻服务请传 detach: true）",
            "stdout": truncate(stdout, 4000),
            "stderr": truncate(stderr, 2000),
        }
    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": truncate(stdout, 6000),
        "stderr": truncate(stderr, 4000),
    }


def safe_path(root: Path, rel_path: str) -> Path:
    target = (root / rel_path).resolve()
    if os.path.commonpath([str(root), str(target)]) != str(root):
        raise PermissionError(f"路径越界被拦截: {rel_path}")
    lower_name = target.name.lower()
    if any(pat in lower_name for pat in BLOCKED_PATTERNS):
        raise PermissionError(f"命中敏感文件规则被拦截: {rel_path}")
    return target


def backup_file(root: Path, target: Path) -> None:
    if not target.exists() or not target.is_file():
        return
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    rel = target.relative_to(root)
    bak_path = root / ".bridge_backup" / ts / rel
    bak_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, bak_path)


def truncate(text: str, limit: int = 12000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [输出过长已截断，共 {len(text)} 字符]"


def load_default_selectors(base_dir: Path) -> dict:
    candidates = [
        base_dir.parent / "extension" / "selectors.default.json",
        base_dir / "selectors.default.json",
    ]
    for p in candidates:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {"version": "fallback", "platforms": {}}


class BridgeState:
    def __init__(self, state_file: Path, root: Path, cloud_url: str, base_dir: Path):
        self.state_file = state_file
        self.root = root.resolve()
        self.cloud_url = cloud_url.rstrip("/")
        self.base_dir = base_dir
        self.lock = threading.Lock()
        self.data = self._load()
        changed = False
        if not self.data.get("device_id"):
            self.data["device_id"] = f"c2l-{secrets.token_hex(8)}"
            changed = True
        if not self.data.get("selectors"):
            self.data["selectors"] = load_default_selectors(base_dir)
            changed = True
        if changed:
            self._save()

    def _load(self) -> dict:
        now = int(time.time())
        default_data = {
            "device_id": "",
            "trial_started_at": now,
            "trial_runs_used": 0,
            "mcp_trial_runs_used": 0,
            "mcp_write_allowlist": [],
            "license_key": "",
            "license_plan": "",
            "license_expires_at": 0,
            "license_last_verified_at": 0,
            "selectors": None,
        }
        if not self.state_file.exists():
            return default_data
        try:
            loaded = json.loads(self.state_file.read_text(encoding="utf-8"))
            default_data.update(loaded)
            return default_data
        except Exception:
            return default_data

    def _save(self) -> None:
        self.state_file.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def license_summary(self) -> dict:
        now = int(time.time())
        expires_at = int(self.data.get("license_expires_at") or 0)
        if self.data.get("license_key") and expires_at > now:
            days_left = max(1, int((expires_at - now + 86399) // 86400))
            return {
                "tier": "pro",
                "plan": self.data.get("license_plan") or "pro",
                "expires_at": expires_at,
                "days_left": days_left,
                "trial_runs_left": 0,
                "trial_days_left": 0,
            }

        started = int(self.data.get("trial_started_at") or now)
        used = int(self.data.get("trial_runs_used") or 0)
        trial_end = started + TRIAL_DAYS * 86400
        runs_left = max(0, TRIAL_MAX_RUNS - used)
        days_left = max(0, int((trial_end - now + 86399) // 86400)) if trial_end > now else 0

        if runs_left > 0 and trial_end > now:
            return {
                "tier": "trial",
                "plan": "trial",
                "trial_runs_left": runs_left,
                "trial_days_left": days_left,
            }
        return {
            "tier": "free",
            "plan": "free",
            "trial_runs_left": 0,
            "trial_days_left": 0,
        }

    def check_entitlement(self, platform: str, trigger: str, consume_trial: bool = True) -> tuple[bool, str]:
        with self.lock:
            info = self.license_summary()
            tier = info["tier"]
            if tier == "pro":
                return True, ""
            if platform == "gemini" and trigger == "manual":
                return True, ""
            if tier == "trial":
                if consume_trial:
                    self.data["trial_runs_used"] = int(self.data.get("trial_runs_used") or 0) + 1
                    self._save()
                return True, ""
            return (
                False,
                "3天/50次试用已结束。免费版可继续使用 Gemini 手动模式；多平台或全自动闭环请在 crypto-winter.xyz/portal/ 升级 Pro。",
            )

    def set_workspace(self, next_root: str, allow_free: bool = False) -> tuple[bool, str]:
        with self.lock:
            info = self.license_summary()
            if not allow_free and info["tier"] == "free":
                return False, "面板内手输切换工作区为 Pro/试用功能，免费版可点击「选文件夹」或使用 --root 指定"
            candidate = Path(next_root).expanduser().resolve()
            if not candidate.exists() or not candidate.is_dir():
                return False, f"目录不存在: {next_root}"
            self.root = candidate
            self.data["last_workspace"] = str(self.root)
            self._save()
            try:
                if self.state_file.parent.name == ".chat2local":
                    save_home_config(self.state_file.parent, {"workspace": str(self.root)})
            except Exception:
                pass
            return True, str(self.root)

    def activate_license(self, license_key: str, cloud_url_override: str = "") -> tuple[bool, dict]:
        key = license_key.strip()
        if not key:
            return False, {"error": "License Key 不能为空"}
        base_url = (cloud_url_override or self.cloud_url).rstrip("/")
        endpoint = f"{base_url}/api/bridge/verify"
        device_id = self.data.get("device_id") or ""
        payload = json.dumps({"license_key": key, "device_id": device_id}).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": f"Chat2Local/{BRIDGE_VERSION}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                err_body = json.loads(e.read().decode("utf-8"))
                msg = err_body.get("error") or err_body.get("reason") or f"HTTP {e.code}"
            except Exception:
                msg = f"HTTP {e.code}"
            return False, {"error": msg}
        except Exception as e:
            return False, {"error": f"无法连接授权服务 ({base_url}): {e}"}

        is_valid = bool(body.get("ok") or body.get("valid"))
        if not is_valid:
            return False, {"error": body.get("error") or body.get("reason") or "License 无效"}

        with self.lock:
            self.data["license_key"] = key
            self.data["license_plan"] = body.get("plan") or body.get("plan_id") or "pro"
            self.data["license_expires_at"] = int(body.get("expires_at") or 0)
            self.data["license_last_verified_at"] = int(time.time())
            if isinstance(body.get("selectors"), dict) and body["selectors"].get("platforms"):
                self.data["selectors"] = body["selectors"]
            self._save()
            return True, {"root": str(self.root), "license": self.license_summary()}

    def get_write_allowlist(self) -> list[str]:
        with self.lock:
            raw = self.data.get("mcp_write_allowlist")
            if raw:
                return normalize_allowlist(raw)
        try:
            if self.state_file.parent.name == ".chat2local":
                cfg = load_home_config(self.state_file.parent)
                return normalize_allowlist(cfg.get("mcp_write_allowlist"))
        except Exception:
            pass
        return []

    def set_write_allowlist(self, raw_paths) -> list[str]:
        cleaned = normalize_allowlist(raw_paths)
        with self.lock:
            self.data["mcp_write_allowlist"] = cleaned
            self._save()
        try:
            if self.state_file.parent.name == ".chat2local":
                save_home_config(self.state_file.parent, {"mcp_write_allowlist": cleaned})
        except Exception:
            pass
        return cleaned

    def maybe_refresh_license(self, force: bool = False) -> None:
        """Silently re-verify cached Pro license once per 24h using minimal {license_key, device_id}."""
        now = int(time.time())
        with self.lock:
            key = str(self.data.get("license_key") or "").strip()
            expires_at = int(self.data.get("license_expires_at") or 0)
            last_checked = int(self.data.get("license_last_verified_at") or 0)
            device_id = str(self.data.get("device_id") or "")
            base_url = self.cloud_url
        if not key or expires_at <= now:
            return
        if not force and last_checked > 0 and (now - last_checked) < LICENSE_REVERIFY_TTL_SECONDS:
            return
        endpoint = f"{base_url}/api/bridge/verify"
        payload = json.dumps({"license_key": key, "device_id": device_id}).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": f"Chat2Local/{BRIDGE_VERSION}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=4) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                err_body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                err_body = {}
            reason = str(err_body.get("reason") or "")
            if exc.code == 403 and reason in ("revoked", "expired", "device_mismatch", "not_found"):
                with self.lock:
                    self.data["license_expires_at"] = 0
                    self.data["license_last_verified_at"] = now
                    self._save()
            return
        except Exception:
            # Offline or transient network error: keep cached TTL validity gracefully
            return

        with self.lock:
            self.data["license_last_verified_at"] = now
            if bool(body.get("ok") or body.get("valid")):
                self.data["license_plan"] = body.get("plan") or body.get("plan_id") or self.data.get("license_plan") or "pro"
                if body.get("expires_at"):
                    self.data["license_expires_at"] = int(body["expires_at"])
                if isinstance(body.get("selectors"), dict) and body["selectors"].get("platforms"):
                    self.data["selectors"] = body["selectors"]
            else:
                self.data["license_expires_at"] = 0
            self._save()

    def mcp_entitlement_summary(self) -> dict:
        with self.lock:
            base = self.license_summary()
            tier = base["tier"]
            mcp_used = int(self.data.get("mcp_trial_runs_used") or 0)
        if tier == "pro":
            return {
                **base,
                "mcp_allowed": True,
                "mcp_trial_runs_left": 0,
                "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
                "mcp_max_refs": MCP_PRO_MAX_REFS,
                "mcp_platforms": ["auto", "gemini", "chatgpt", "claude", "deepseek"],
                "mcp_auto_retry": True,
            }
        if tier == "trial":
            mcp_left = max(0, min(MCP_TRIAL_MAX_RUNS - mcp_used, int(base.get("trial_runs_left") or 0)))
            return {
                **base,
                "mcp_allowed": mcp_left > 0,
                "mcp_trial_runs_left": mcp_left,
                "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
                "mcp_max_refs": MCP_TRIAL_MAX_REFS,
                "mcp_platforms": ["auto", "gemini"],
                "mcp_auto_retry": False,
            }
        return {
            **base,
            "mcp_allowed": False,
            "mcp_trial_runs_left": 0,
            "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
            "mcp_max_refs": 0,
            "mcp_platforms": [],
            "mcp_auto_retry": False,
        }

    def check_mcp_entitlement(
        self,
        platform: str,
        ref_count: int,
        consume_trial: bool = False,
    ) -> tuple[bool, str, dict]:
        self.maybe_refresh_license(force=False)
        with self.lock:
            base = self.license_summary()
            tier = base["tier"]
            if tier == "pro":
                if ref_count > MCP_PRO_MAX_REFS:
                    return (
                        False,
                        f"单次最多注入 {MCP_PRO_MAX_REFS} 个参考文件（当前 {ref_count} 个），请精简 ref_paths。",
                        self._mcp_summary_unlocked(base),
                    )
                return True, "", self._mcp_summary_unlocked(base)
            if tier == "trial":
                mcp_used = int(self.data.get("mcp_trial_runs_used") or 0)
                mcp_left = max(0, min(MCP_TRIAL_MAX_RUNS - mcp_used, int(base.get("trial_runs_left") or 0)))
                if mcp_left <= 0:
                    return (
                        False,
                        f"试用版 {MCP_TRIAL_MAX_RUNS} 次反向 MCP 体验已用完。原 Gemini 手动模式仍可免费使用；解锁无限次 IDE→网页端反向委派与 4 平台路由请升级 Pro：{PORTAL_PRO_URL}",
                        self._mcp_summary_unlocked(base),
                    )
                if platform not in ("auto", "gemini"):
                    return (
                        False,
                        f"试用版反向 MCP 仅支持 Gemini 网页端；解锁 ChatGPT / Claude / DeepSeek 多平台路由请升级 Pro：{PORTAL_PRO_URL}",
                        self._mcp_summary_unlocked(base),
                    )
                if ref_count > MCP_TRIAL_MAX_REFS:
                    return (
                        False,
                        f"试用版单次反向 MCP 最多注入 {MCP_TRIAL_MAX_REFS} 个参考文件；升级 Pro 可注入最多 {MCP_PRO_MAX_REFS} 个：{PORTAL_PRO_URL}",
                        self._mcp_summary_unlocked(base),
                    )
                if consume_trial:
                    self.data["mcp_trial_runs_used"] = mcp_used + 1
                    self.data["trial_runs_used"] = int(self.data.get("trial_runs_used") or 0) + 1
                    self._save()
                    base = self.license_summary()
                return True, "", self._mcp_summary_unlocked(base)
            return (
                False,
                f"IDE → 网页端反向 MCP 委派为 Chat2Local Pro 功能（免费版可继续使用原有 Gemini 手动模式）。前往激活 Pro 或 30% 返佣购卡：{PORTAL_PRO_URL}",
                self._mcp_summary_unlocked(base),
            )

    def _mcp_summary_unlocked(self, base: dict) -> dict:
        tier = base["tier"]
        mcp_used = int(self.data.get("mcp_trial_runs_used") or 0)
        if tier == "pro":
            return {
                **base,
                "mcp_allowed": True,
                "mcp_trial_runs_left": 0,
                "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
                "mcp_max_refs": MCP_PRO_MAX_REFS,
                "mcp_platforms": ["auto", "gemini", "chatgpt", "claude", "deepseek"],
                "mcp_auto_retry": True,
            }
        if tier == "trial":
            mcp_left = max(0, min(MCP_TRIAL_MAX_RUNS - mcp_used, int(base.get("trial_runs_left") or 0)))
            return {
                **base,
                "mcp_allowed": mcp_left > 0,
                "mcp_trial_runs_left": mcp_left,
                "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
                "mcp_max_refs": MCP_TRIAL_MAX_REFS,
                "mcp_platforms": ["auto", "gemini"],
                "mcp_auto_retry": False,
            }
        return {
            **base,
            "mcp_allowed": False,
            "mcp_trial_runs_left": 0,
            "mcp_trial_max_runs": MCP_TRIAL_MAX_RUNS,
            "mcp_max_refs": 0,
            "mcp_platforms": [],
            "mcp_auto_retry": False,
        }

    def refund_mcp_trial(self) -> None:
        with self.lock:
            mcp_used = int(self.data.get("mcp_trial_runs_used") or 0)
            runs_used = int(self.data.get("trial_runs_used") or 0)
            if mcp_used > 0:
                self.data["mcp_trial_runs_used"] = mcp_used - 1
            if runs_used > 0:
                self.data["trial_runs_used"] = runs_used - 1
            self._save()

    def get_selectors(self) -> dict:
        with self.lock:
            return self.data.get("selectors") or load_default_selectors(self.base_dir)


def execute_op(root: Path, op: dict, yolo: bool, abort_event: threading.Event | None = None) -> dict:
    action = op.get("action", "")
    try:
        if abort_event is not None and abort_event.is_set():
            return {"action": action, "ok": False, "aborted": True, "error": "任务已中止"}

        if action == "list_dir":
            sub = safe_path(root, op.get("path", "."))
            max_depth = int(op.get("max_depth", 3))
            items = []
            for current, dirs, files in os.walk(sub):
                dirs[:] = [d for d in sorted(dirs) if d not in IGNORE_DIRS]
                cur_path = Path(current)
                depth = len(cur_path.relative_to(sub).parts)
                if depth > max_depth:
                    dirs[:] = []
                    continue
                for f in sorted(files):
                    rel = (cur_path / f).relative_to(root).as_posix()
                    items.append(rel)
            return {"action": action, "ok": True, "count": len(items), "files": items[:400]}

        if action == "grep_search":
            sub = safe_path(root, op.get("path", "."))
            query = str(op.get("query", "")).strip()
            if not query:
                return {"action": action, "ok": False, "error": "query 不能为空"}
            case_sensitive = bool(op.get("case_sensitive", False))
            needle = query if case_sensitive else query.lower()
            max_results = max(1, min(int(op.get("max_results", 80)), 200))
            matches = []
            for current, dirs, files in os.walk(sub):
                if abort_event is not None and abort_event.is_set():
                    break
                dirs[:] = [d for d in sorted(dirs) if d not in IGNORE_DIRS]
                for f in sorted(files):
                    if any(pat in f.lower() for pat in BLOCKED_PATTERNS):
                        continue
                    fp = Path(current) / f
                    try:
                        if fp.stat().st_size > 1_048_576:
                            continue
                        text = fp.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        continue
                    rel = fp.relative_to(root).as_posix()
                    for idx, line in enumerate(text.splitlines(), 1):
                        hay = line if case_sensitive else line.lower()
                        if needle in hay:
                            matches.append(f"{rel}:{idx}: {line.strip()[:220]}")
                            if len(matches) >= max_results:
                                return {"action": action, "ok": True, "count": len(matches), "truncated": True, "matches": matches}
            return {"action": action, "ok": True, "count": len(matches), "truncated": False, "matches": matches}

        if action == "read_file":
            target = safe_path(root, op["path"])
            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
            start = max(1, int(op.get("start_line", 1)))
            end = int(op.get("end_line", len(lines)))
            snippet = "\n".join(
                f"{i}: {lines[i - 1]}" for i in range(start, min(end, len(lines)) + 1)
            )
            return {
                "action": action,
                "path": op["path"],
                "ok": True,
                "total_lines": len(lines),
                "content": truncate(snippet),
            }

        if action == "write_file":
            target = safe_path(root, op["path"])
            if not yolo:
                ans = input(f"[确认写入] {op['path']} ? (y/N): ").strip().lower()
                if ans != "y":
                    return {"action": action, "path": op["path"], "ok": False, "error": "用户取消"}
            backup_file(root, target)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(op["content"], encoding="utf-8")
            return {
                "action": action,
                "path": op["path"],
                "ok": True,
                "bytes": len(op["content"].encode("utf-8")),
            }

        if action == "replace_text":
            target = safe_path(root, op["path"])
            old_text = op["old_text"]
            new_text = op["new_text"]
            content = target.read_text(encoding="utf-8")
            count = content.count(old_text)
            if count == 0:
                return {"action": action, "path": op["path"], "ok": False, "error": "未找到匹配的 old_text"}
            if not yolo:
                ans = input(f"[确认替换] {op['path']} (匹配 {count} 处) ? (y/N): ").strip().lower()
                if ans != "y":
                    return {"action": action, "path": op["path"], "ok": False, "error": "用户取消"}
            backup_file(root, target)
            updated = content.replace(old_text, new_text, 1 if op.get("first_only", True) else -1)
            target.write_text(updated, encoding="utf-8")
            return {"action": action, "path": op["path"], "ok": True, "matched": count}

        if action == "git_snapshot":
            msg = op.get("message") or "chat2local checkpoint"
            status = run_subprocess_tree(["git", "status", "--short"], root, timeout=30, abort_event=abort_event)
            if not status["ok"]:
                return {"action": action, "ok": False, "error": status.get("stderr") or status.get("error") or "非 Git 仓库"}
            if not status["stdout"].strip():
                return {"action": action, "ok": True, "note": "工作区无未提交更改"}
            if not yolo:
                ans = input(f"[确认创建 Git 快照提交] {msg} ? (y/N): ").strip().lower()
                if ans != "y":
                    return {"action": action, "ok": False, "error": "用户取消"}
            add_res = run_subprocess_tree(["git", "add", "-A"], root, timeout=30, abort_event=abort_event)
            if not add_res["ok"]:
                return {"action": action, "ok": False, "error": add_res.get("stderr") or add_res.get("error")}
            commit = run_subprocess_tree(["git", "commit", "-m", msg], root, timeout=30, abort_event=abort_event)
            return {
                "action": action,
                "ok": commit["ok"],
                "stdout": truncate(commit.get("stdout", ""), 2000),
                "stderr": truncate(commit.get("stderr", ""), 2000),
            }

        if action == "run_cmd":
            cmd = op["command"]
            if not yolo:
                ans = input(f"[确认执行终端命令] {cmd} ? (y/N): ").strip().lower()
                if ans != "y":
                    return {"action": action, "command": cmd, "ok": False, "error": "用户取消"}
            shell_args = (
                ["powershell", "-NoProfile", "-Command", f"[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; {cmd}"]
                if os.name == "nt"
                else ["/bin/sh", "-c", cmd]
            )
            res = run_subprocess_tree(
                shell_args,
                root,
                timeout=int(op.get("timeout", 120)),
                abort_event=abort_event,
                detach=bool(op.get("detach", False)),
            )
            return {"action": action, "command": cmd, **res}

        return {"action": action, "ok": False, "error": f"未知操作类型: {action}"}
    except Exception as e:
        return {"action": action, "ok": False, "error": str(e)}


class JobManager:
    """Async non-blocking job runner so Chrome MV3 service workers never time out on long ops."""

    def __init__(self, state: BridgeState, yolo: bool):
        self.state = state
        self.yolo = yolo
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._active_id: str | None = None

    def active_job_id(self) -> str | None:
        with self._lock:
            return self._active_id

    def start_job(self, ops: list[dict]) -> tuple[bool, dict]:
        with self._lock:
            if self._active_id and self._active_id in self._jobs and not self._jobs[self._active_id]["done"]:
                active = self._jobs[self._active_id]
                return False, {
                    "error": "上一条指令仍在执行中，请等待或点击「中止」",
                    "active_job_id": self._active_id,
                    "elapsed_sec": round(time.monotonic() - active["started_mono"], 1),
                }
            job_id = secrets.token_hex(8)
            abort_ev = threading.Event()
            job = {
                "job_id": job_id,
                "done": False,
                "aborted": False,
                "started_mono": time.monotonic(),
                "elapsed_sec": 0.0,
                "current_op": 0,
                "total_ops": len(ops),
                "current_action": ops[0].get("action", "") if ops else "",
                "results": [],
                "abort_event": abort_ev,
            }
            self._jobs[job_id] = job
            self._active_id = job_id
            if len(self._jobs) > 40:
                oldest = [k for k in self._jobs if k != self._active_id][: len(self._jobs) - 30]
                for k in oldest:
                    self._jobs.pop(k, None)

        def _worker():
            results = []
            try:
                with EXEC_LOCK:
                    for idx, op in enumerate(ops):
                        with self._lock:
                            job["current_op"] = idx + 1
                            job["current_action"] = str(op.get("action", ""))
                        res = execute_op(self.state.root, op, self.yolo, abort_event=abort_ev)
                        results.append(res)
                        if abort_ev.is_set():
                            break
            finally:
                with self._lock:
                    job["results"] = results
                    job["aborted"] = abort_ev.is_set()
                    job["elapsed_sec"] = round(time.monotonic() - job["started_mono"], 1)
                    job["done"] = True
                    if self._active_id == job_id:
                        self._active_id = None

        threading.Thread(target=_worker, daemon=True).start()
        return True, {"job_id": job_id, "total_ops": len(ops)}

    def get_job(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            elapsed = job["elapsed_sec"] if job["done"] else round(time.monotonic() - job["started_mono"], 1)
            return {
                "ok": True,
                "job_id": job["job_id"],
                "done": job["done"],
                "aborted": job["aborted"],
                "elapsed_sec": elapsed,
                "current_op": job["current_op"],
                "total_ops": job["total_ops"],
                "current_action": job["current_action"],
                "results": job["results"] if job["done"] else [],
                "license": self.state.license_summary(),
            }

    def abort(self, job_id: str | None = None) -> dict:
        with self._lock:
            target_id = job_id or self._active_id
            job = self._jobs.get(target_id) if target_id else None
            if not job or job["done"]:
                return {"ok": True, "aborted": False, "note": "当前无正在运行的任务"}
            job["abort_event"].set()
            return {"ok": True, "aborted": True, "job_id": target_id}


def load_or_create_token(cli_token: str | None, base_dir: Path) -> str:
    if cli_token:
        return cli_token.strip()
    token_file = base_dir / ".bridge_token"
    if token_file.exists():
        saved = token_file.read_text(encoding="utf-8").strip()
        if saved:
            return saved
    new_token = secrets.token_hex(16)
    token_file.write_text(new_token, encoding="utf-8")
    return new_token


class BridgeHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_handler(state: BridgeState, jobs: JobManager, token: str, yolo: bool, mcp_queue: McpTaskQueue | None = None):
    class BridgeHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _check_auth(self) -> bool:
            req_token = self.headers.get("X-Bridge-Token", "")
            if not secrets.compare_digest(req_token, token):
                self._send_json(401, {"ok": False, "error": "Token 校验失败"})
                return False
            return True

        def _read_json(self) -> dict | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                return json.loads(raw) if raw else {}
            except Exception as e:
                self._send_json(400, {"ok": False, "error": f"请求解析失败: {e}"})
                return None

        def do_GET(self):
            if not self._check_auth():
                return
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if route == "/health":
                mcp_info = None
                if mcp_queue is not None:
                    snap = mcp_queue.status_snapshot()
                    mcp_info = {
                        "enabled": True,
                        "online_platforms": snap["online_platforms"],
                        "workers": len(snap["workers"]),
                        "queued": snap["queued"],
                        "running": snap["running"],
                        "write_allowlist": snap["write_allowlist"],
                    }
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "version": BRIDGE_VERSION,
                        "root": str(state.root),
                        "yolo": yolo,
                        "active_job_id": jobs.active_job_id(),
                        "license": state.mcp_entitlement_summary(),
                        "mcp": mcp_info,
                    },
                )
                return
            if route == "/selectors":
                self._send_json(200, {"ok": True, "selectors": state.get_selectors()})
                return
            if route == "/mcp/status" and mcp_queue is not None:
                snap = mcp_queue.status_snapshot()
                snap["detected_ides"] = detect_installed_ides()
                self._send_json(200, snap)
                return
            if route.startswith("/mcp/tasks/") and mcp_queue is not None:
                task_id = route[len("/mcp/tasks/"):].strip("/")
                wait_sec = 0.0
                if "wait" in qs and qs["wait"]:
                    try:
                        wait_sec = float(qs["wait"][0])
                    except ValueError:
                        wait_sec = 0.0
                _, code, data = mcp_queue.wait_task(task_id, wait_seconds=wait_sec)
                self._send_json(code, data)
                return
            if route.startswith("/jobs/"):
                job_id = route[len("/jobs/"):].strip("/")
                info = jobs.get_job(job_id)
                if info is None:
                    self._send_json(404, {"ok": False, "error": "Job not found"})
                    return
                self._send_json(200, info)
                return
            self._send_json(404, {"ok": False, "error": "Not Found"})

        def do_POST(self):
            if not self._check_auth():
                return
            payload = self._read_json()
            if payload is None:
                return
            route = urllib.parse.urlsplit(self.path).path

            if route == "/license/activate":
                ok, result = state.activate_license(
                    str(payload.get("license_key", "")),
                    str(payload.get("cloud_url", "")),
                )
                self._send_json(200 if ok else 400, {"ok": ok, **result})
                return

            if route == "/workspace":
                ok, msg = state.set_workspace(str(payload.get("root", "")))
                if not ok:
                    self._send_json(403, {"ok": False, "error": msg})
                    return
                self._send_json(
                    200,
                    {"ok": True, "root": msg, "yolo": yolo, "license": state.mcp_entitlement_summary()},
                )
                return

            if route == "/workspace/pick":
                chosen = pick_directory_dialog(str(state.root))
                if not chosen:
                    self._send_json(200, {"ok": False, "cancelled": True, "root": str(state.root)})
                    return
                ok, msg = state.set_workspace(chosen, allow_free=True)
                if not ok:
                    self._send_json(400, {"ok": False, "error": msg})
                    return
                self._send_json(
                    200,
                    {"ok": True, "root": msg, "yolo": yolo, "license": state.mcp_entitlement_summary()},
                )
                return

            if route == "/mcp/allowlist":
                allow = state.set_write_allowlist(payload.get("allowlist"))
                self._send_json(200, {"ok": True, "write_allowlist": allow})
                return

            if route == "/mcp/setup-ides" and mcp_queue is not None:
                targets = payload.get("targets") if isinstance(payload.get("targets"), list) else None
                install_rule = bool(payload.get("install_rule", True))
                res = configure_detected_ides(
                    mcp_queue.home_dir,
                    mcp_queue.base_dir,
                    targets=targets,
                    install_rule=install_rule,
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if route == "/mcp/tasks" and mcp_queue is not None:
                _, code, data = mcp_queue.submit_task(
                    instruction=str(payload.get("instruction", "")),
                    output_path=str(payload.get("output_path", "")),
                    ref_paths=payload.get("ref_paths") if isinstance(payload.get("ref_paths"), list) else [],
                    platform=str(payload.get("platform") or "auto"),
                    overwrite=bool(payload.get("overwrite", True)),
                )
                self._send_json(code, data)
                return

            if route.startswith("/mcp/tasks/") and route.endswith("/cancel") and mcp_queue is not None:
                task_id = route[len("/mcp/tasks/"):-len("/cancel")].strip("/")
                _, code, data = mcp_queue.cancel_task(task_id)
                self._send_json(code, data)
                return

            if route.startswith("/mcp/tasks/") and route.endswith("/complete") and mcp_queue is not None:
                task_id = route[len("/mcp/tasks/"):-len("/complete")].strip("/")
                _, code, data = mcp_queue.complete_task(
                    task_id,
                    str(payload.get("worker_id", "")),
                    str(payload.get("content", "")),
                )
                self._send_json(code, data)
                return

            if route.startswith("/mcp/tasks/") and route.endswith("/fail") and mcp_queue is not None:
                task_id = route[len("/mcp/tasks/"):-len("/fail")].strip("/")
                _, code, data = mcp_queue.fail_task(
                    task_id,
                    str(payload.get("worker_id", "")),
                    str(payload.get("error", "")),
                )
                self._send_json(code, data)
                return

            if route == "/mcp/worker/heartbeat" and mcp_queue is not None:
                res = mcp_queue.register_heartbeat(
                    str(payload.get("worker_id", "")),
                    str(payload.get("platform", "gemini")),
                    str(payload.get("label", "")),
                    payload.get("busy_task_id"),
                )
                self._send_json(200, res)
                return

            if route == "/mcp/worker/claim" and mcp_queue is not None:
                res = mcp_queue.claim_next(
                    str(payload.get("worker_id", "")),
                    str(payload.get("platform", "gemini")),
                    str(payload.get("label", "")),
                )
                self._send_json(200, res)
                return

            if route == "/shutdown":
                self._send_json(200, {"ok": True, "shutting_down": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            if route == "/abort":
                self._send_json(200, jobs.abort(None))
                return

            if route.startswith("/jobs/") and route.endswith("/abort"):
                job_id = route[len("/jobs/"):-len("/abort")].strip("/")
                self._send_json(200, jobs.abort(job_id))
                return

            if route in ("/execute", "/execute_async"):
                ops = payload.get("ops", [])
                if not isinstance(ops, list):
                    self._send_json(400, {"ok": False, "error": "ops 必须是数组"})
                    return
                platform = str(payload.get("platform") or "gemini").lower()
                trigger = str(payload.get("trigger") or "manual").lower()
                allowed, reason = state.check_entitlement(platform, trigger, consume_trial=True)
                if not allowed:
                    self._send_json(
                        402,
                        {"ok": False, "error": reason, "license": state.license_summary()},
                    )
                    return

                if route == "/execute_async":
                    ok, info = jobs.start_job(ops)
                    self._send_json(202 if ok else 409, {"ok": ok, **info})
                    return

                if not EXEC_LOCK.acquire(timeout=0.5):
                    self._send_json(
                        409,
                        {"ok": False, "error": "上一条指令仍在执行中，请等待或点击「中止」", "active_job_id": jobs.active_job_id()},
                    )
                    return
                try:
                    results = [execute_op(state.root, op, yolo) for op in ops]
                finally:
                    EXEC_LOCK.release()
                self._send_json(
                    200,
                    {"ok": True, "results": results, "license": state.license_summary()},
                )
                return

            self._send_json(404, {"ok": False, "error": "Not Found"})

        def log_message(self, fmt, *args):
            pass

    return BridgeHandler


def create_server(
    root: Path,
    port: int = 18923,
    token: str | None = None,
    yolo: bool = False,
    cloud_url: str = DEFAULT_CLOUD_URL,
    state_file: Path | None = None,
    home_dir: Path | None = None,
):
    base_dir = Path(__file__).resolve().parent
    storage_dir = home_dir.expanduser().resolve() if home_dir else base_dir
    storage_dir.mkdir(parents=True, exist_ok=True)
    # Migrate legacy token/state from server/ into ~/.chat2local on first v1.1.0 run
    if home_dir:
        for fname in (".bridge_token", ".bridge_state.json"):
            dst = storage_dir / fname
            src = base_dir / fname
            if not dst.exists() and src.exists():
                try:
                    shutil.copy2(src, dst)
                except Exception:
                    pass
    actual_token = load_or_create_token(token, storage_dir)
    actual_state = state_file or (storage_dir / ".bridge_state.json")
    state = BridgeState(actual_state, root, cloud_url, base_dir)
    jobs = JobManager(state, yolo)
    mcp_queue = McpTaskQueue(state, storage_dir, port, base_dir)
    httpd = BridgeHTTPServer(("127.0.0.1", port), make_handler(state, jobs, actual_token, yolo, mcp_queue))
    httpd.mcp_queue = mcp_queue
    return httpd, state, actual_token


def main():
    qe_disabled = disable_windows_quick_edit()
    parser = argparse.ArgumentParser(description=f"Chat2Local Open-Core Sandbox Server v{BRIDGE_VERSION}")
    parser.add_argument("--root", default=None, help="允许操作的工作目录（默认读取 ~/.chat2local/config.json）")
    parser.add_argument("--port", type=int, default=18923, help="本地监听端口")
    parser.add_argument("--token", default=None, help="自定义鉴权 Token（不填则自动生成并持久保存）")
    parser.add_argument("--cloud-url", default=DEFAULT_CLOUD_URL, help="Pro 授权与选择器热更新服务端地址")
    parser.add_argument("--home", default=str(DEFAULT_HOME_DIR), help="配置与 Token 统一存储目录（默认 ~/.chat2local）")
    parser.add_argument("--yolo", action="store_true", help="免确认执行写入与终端命令")
    parser.add_argument("--quiet", action="store_true", help="静默后台模式（不输出启动横幅）")
    args = parser.parse_args()

    home_dir = Path(args.home).expanduser().resolve()
    home_dir.mkdir(parents=True, exist_ok=True)
    cfg = load_home_config(home_dir)
    raw_root = args.root or cfg.get("workspace") or str(Path.home())
    root = Path(raw_root).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        root = Path.home().resolve()

    httpd, state, token = create_server(
        root=root,
        port=args.port,
        token=args.token,
        yolo=args.yolo,
        cloud_url=args.cloud_url,
        home_dir=home_dir,
    )
    save_home_config(home_dir, {
        "workspace": str(state.root),
        "port": args.port,
        "cloud_url": args.cloud_url,
        "yolo": bool(args.yolo),
    })
    if not args.quiet:
        lic = state.license_summary()
        print("=" * 64)
        print(f"[Chat2Local 本地沙箱服务 v{BRIDGE_VERSION}] http://127.0.0.1:{args.port}")
        print(f"[工作目录] {state.root}")
        print(f"[配置目录] {home_dir}")
        print(f"[授权状态] {lic['tier'].upper()} ({lic})")
        print(f"[权限模式] {'YOLO 全自动' if args.yolo else '安全确认模式 (终端 y/N)'}")
        print(f"[防卡死保护] QuickEdit关闭={qe_disabled} | 异步轮询+进程树强杀已启用")
        print(f"[鉴权 Token] {token}")
        print("=" * 64)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        if not args.quiet:
            print("\nChat2Local 本地服务已停止。")
        httpd.server_close()


if __name__ == "__main__":
    main()
