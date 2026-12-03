"""Chrome / Edge / Firefox Native Messaging Host for Chat2Local v1.1.0.

Allows the browser extension to silently wake up the local 127.0.0.1 sandbox
daemon and retrieve its loopback auth token without requiring the user to open
a terminal or manually copy-paste tokens.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from bridge_server import (
    DEFAULT_CLOUD_URL,
    DEFAULT_HOME_DIR,
    load_home_config,
    pick_directory_dialog,
    save_home_config,
)

HOST_NAME = "xyz.cryptowinter.chat2local"


def _read_native_message() -> dict | None:
    raw_len = sys.stdin.buffer.read(4)
    if not raw_len or len(raw_len) < 4:
        return None
    msg_len = struct.unpack("<I", raw_len)[0]
    if msg_len == 0 or msg_len > 1_048_576:
        return None
    raw_body = sys.stdin.buffer.read(msg_len)
    if not raw_body:
        return None
    return json.loads(raw_body.decode("utf-8"))


def _write_native_message(payload: dict) -> None:
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def _load_or_create_home_token(home_dir: Path) -> str:
    home_dir.mkdir(parents=True, exist_ok=True)
    token_file = home_dir / ".bridge_token"
    if token_file.exists():
        saved = token_file.read_text(encoding="utf-8").strip()
        if saved:
            return saved
    legacy = SERVER_DIR / ".bridge_token"
    if legacy.exists():
        saved = legacy.read_text(encoding="utf-8").strip()
        if saved:
            token_file.write_text(saved, encoding="utf-8")
            return saved
    new_token = secrets.token_hex(16)
    token_file.write_text(new_token, encoding="utf-8")
    return new_token


def _probe_health(port: int, token: str, timeout: float = 1.5) -> tuple[int, dict]:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/health",
        headers={"X-Bridge-Token": token},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {}
        return e.code, body
    except Exception:
        return 0, {}


def _post_local(port: int, token: str, path: str, body: dict, timeout: float = 3.0) -> tuple[int, dict]:
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=raw,
        headers={"X-Bridge-Token": token, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
        except Exception:
            err = {}
        return e.code, err
    except Exception:
        return 0, {}


def _find_pythonw() -> str:
    exe = Path(sys.executable)
    if os.name == "nt":
        pyw = exe.with_name("pythonw.exe")
        if pyw.exists():
            return str(pyw)
    return str(exe)


def ensure_server_running(home_dir: Path = DEFAULT_HOME_DIR, force_restart: bool = False) -> dict:
    home_dir.mkdir(parents=True, exist_ok=True)
    cfg = load_home_config(home_dir)
    port = int(cfg.get("port") or 18923)
    cloud_url = str(cfg.get("cloud_url") or DEFAULT_CLOUD_URL)
    workspace = str(cfg.get("workspace") or Path.home())
    if not Path(workspace).is_dir():
        workspace = str(Path.home())
    yolo = bool(cfg.get("yolo", True))
    token = _load_or_create_home_token(home_dir)

    code, health = _probe_health(port, token)
    if code == 200 and not force_restart:
        return {
            "ok": True,
            "auto_started": False,
            "port": port,
            "token": token,
            "root": health.get("root") or workspace,
            "health": health,
        }

    if code == 200 and force_restart:
        _post_local(port, token, "/shutdown", {}, timeout=2.0)
        time.sleep(0.45)

    bridge_script = SERVER_DIR / "bridge_server.py"
    if not bridge_script.exists():
        return {"ok": False, "error": f"找不到本地服务端脚本: {bridge_script}"}

    cmd = [
        _find_pythonw(),
        str(bridge_script),
        "--root",
        workspace,
        "--port",
        str(port),
        "--home",
        str(home_dir),
        "--cloud-url",
        cloud_url,
        "--quiet",
    ]
    if yolo:
        cmd.append("--yolo")

    kwargs: dict = {
        "cwd": str(SERVER_DIR),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True

    try:
        subprocess.Popen(cmd, **kwargs)
    except Exception as e:
        return {"ok": False, "error": f"自动拉起本地沙箱失败: {e}"}

    deadline = time.monotonic() + 6.0
    while time.monotonic() < deadline:
        time.sleep(0.2)
        code, health = _probe_health(port, token, timeout=1.0)
        if code == 200:
            return {
                "ok": True,
                "auto_started": True,
                "port": port,
                "token": token,
                "root": health.get("root") or workspace,
                "health": health,
            }
        if code == 401:
            return {
                "ok": False,
                "error": f"端口 {port} 已被旧版 Chat2Local 终端占用（Token 不一致），请关闭旧黑框后重试",
            }
    return {"ok": False, "error": f"已尝试自动启动本地沙箱，但 127.0.0.1:{port} 未在 6 秒内响应"}


def handle_request(req: dict, home_dir: Path = DEFAULT_HOME_DIR) -> dict:
    action = str((req or {}).get("action") or "ensure_running").strip().lower()
    if action == "ensure_running":
        return ensure_server_running(home_dir=home_dir, force_restart=False)
    if action == "restart":
        return ensure_server_running(home_dir=home_dir, force_restart=True)
    if action == "pick_workspace":
        cfg = load_home_config(home_dir)
        chosen = pick_directory_dialog(str(cfg.get("workspace") or Path.home()))
        if not chosen:
            return {"ok": False, "cancelled": True}
        save_home_config(home_dir, {"workspace": chosen})
        res = ensure_server_running(home_dir=home_dir, force_restart=False)
        if res.get("ok") and res.get("root") != chosen:
            code, _ = _post_local(res["port"], res["token"], "/workspace", {"root": chosen})
            res = ensure_server_running(home_dir=home_dir, force_restart=(code != 200))
        return res
    return {"ok": False, "error": f"未知操作: {action}"}


def main() -> int:
    if os.name == "nt":
        try:
            import msvcrt

            msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
            msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
        except Exception:
            pass
    try:
        req = _read_native_message()
        if req is None:
            return 0
        resp = handle_request(req)
        _write_native_message(resp)
        return 0
    except Exception as e:
        try:
            _write_native_message({"ok": False, "error": str(e)})
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
