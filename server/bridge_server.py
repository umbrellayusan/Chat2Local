import argparse
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request

IGNORE_DIRS = {
    "node_modules", ".git", ".next", "dist", "target",
    ".bridge_backup", "__pycache__", ".venv", "venv", "release"
}
BLOCKED_PATTERNS = (
    ".env", ".pem", ".key", "id_rsa", "mnemonic",
    "private_key", ".bridge_token", ".bridge_state"
)
TRIAL_DAYS = 3
TRIAL_MAX_RUNS = 50
DEFAULT_CLOUD_URL = "https://crypto-winter.xyz"
EXEC_LOCK = threading.Lock()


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
        if not self.data.get("selectors"):
            self.data["selectors"] = load_default_selectors(base_dir)
            self._save()

    def _load(self) -> dict:
        now = int(time.time())
        default_data = {
            "trial_started_at": now,
            "trial_runs_used": 0,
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

    def set_workspace(self, next_root: str) -> tuple[bool, str]:
        with self.lock:
            info = self.license_summary()
            if info["tier"] == "free":
                return False, "面板内切换工作区为 Pro/试用功能，免费版请通过启动参数 --root 指定"
            candidate = Path(next_root).expanduser().resolve()
            if not candidate.exists() or not candidate.is_dir():
                return False, f"目录不存在: {next_root}"
            self.root = candidate
            return True, str(self.root)

    def activate_license(self, license_key: str, cloud_url_override: str = "") -> tuple[bool, dict]:
        key = license_key.strip()
        if not key:
            return False, {"error": "License Key 不能为空"}
        base_url = (cloud_url_override or self.cloud_url).rstrip("/")
        endpoint = f"{base_url}/api/bridge/verify"
        payload = json.dumps({"license_key": key}).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Chat2Local/1.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                err_body = json.loads(e.read().decode("utf-8"))
                msg = err_body.get("error") or f"HTTP {e.code}"
            except Exception:
                msg = f"HTTP {e.code}"
            return False, {"error": msg}
        except Exception as e:
            return False, {"error": f"无法连接授权服务 ({base_url}): {e}"}

        if not body.get("ok"):
            return False, {"error": body.get("error") or "License 无效"}

        with self.lock:
            self.data["license_key"] = key
            self.data["license_plan"] = body.get("plan") or "pro"
            self.data["license_expires_at"] = int(body.get("expires_at") or 0)
            self.data["license_last_verified_at"] = int(time.time())
            if isinstance(body.get("selectors"), dict) and body["selectors"].get("platforms"):
                self.data["selectors"] = body["selectors"]
            self._save()
            return True, {"root": str(self.root), "license": self.license_summary()}

    def get_selectors(self) -> dict:
        with self.lock:
            return self.data.get("selectors") or load_default_selectors(self.base_dir)


def execute_op(root: Path, op: dict, yolo: bool) -> dict:
    action = op.get("action", "")
    try:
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
            status = subprocess.run(
                ["git", "status", "--short"],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if status.returncode != 0:
                return {"action": action, "ok": False, "error": status.stderr.strip() or "非 Git 仓库"}
            if not status.stdout.strip():
                return {"action": action, "ok": True, "note": "工作区无未提交更改"}
            if not yolo:
                ans = input(f"[确认创建 Git 快照提交] {msg} ? (y/N): ").strip().lower()
                if ans != "y":
                    return {"action": action, "ok": False, "error": "用户取消"}
            subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, timeout=30)
            commit = subprocess.run(
                ["git", "commit", "-m", msg],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            return {
                "action": action,
                "ok": commit.returncode == 0,
                "stdout": truncate(commit.stdout, 2000),
                "stderr": truncate(commit.stderr, 2000),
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
            proc = subprocess.run(
                shell_args,
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=int(op.get("timeout", 120)),
            )
            return {
                "action": action,
                "command": cmd,
                "ok": proc.returncode == 0,
                "exit_code": proc.returncode,
                "stdout": truncate(proc.stdout, 6000),
                "stderr": truncate(proc.stderr, 4000),
            }

        return {"action": action, "ok": False, "error": f"未知操作类型: {action}"}
    except Exception as e:
        return {"action": action, "ok": False, "error": str(e)}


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


def make_handler(state: BridgeState, token: str, yolo: bool):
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
            if self.path == "/health":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "root": str(state.root),
                        "yolo": yolo,
                        "license": state.license_summary(),
                    },
                )
                return
            if self.path == "/selectors":
                self._send_json(200, {"ok": True, "selectors": state.get_selectors()})
                return
            self._send_json(404, {"ok": False, "error": "Not Found"})

        def do_POST(self):
            if not self._check_auth():
                return
            payload = self._read_json()
            if payload is None:
                return

            if self.path == "/license/activate":
                ok, result = state.activate_license(
                    str(payload.get("license_key", "")),
                    str(payload.get("cloud_url", "")),
                )
                self._send_json(200 if ok else 400, {"ok": ok, **result})
                return

            if self.path == "/workspace":
                ok, msg = state.set_workspace(str(payload.get("root", "")))
                if not ok:
                    self._send_json(403, {"ok": False, "error": msg})
                    return
                self._send_json(
                    200,
                    {"ok": True, "root": msg, "yolo": yolo, "license": state.license_summary()},
                )
                return

            if self.path == "/execute":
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
                with EXEC_LOCK:
                    results = [execute_op(state.root, op, yolo) for op in ops]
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
):
    base_dir = Path(__file__).resolve().parent
    actual_token = load_or_create_token(token, base_dir)
    actual_state = state_file or (base_dir / ".bridge_state.json")
    state = BridgeState(actual_state, root, cloud_url, base_dir)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state, actual_token, yolo))
    return httpd, state, actual_token


def main():
    parser = argparse.ArgumentParser(description="Chat2Local Open-Core Sandbox Server")
    parser.add_argument("--root", required=True, help="允许操作的工作目录（严格锁死在此目录内）")
    parser.add_argument("--port", type=int, default=18923, help="本地监听端口")
    parser.add_argument("--token", default=None, help="自定义鉴权 Token（不填则自动生成）")
    parser.add_argument("--cloud-url", default=DEFAULT_CLOUD_URL, help="Pro 授权与选择器热更新服务端地址")
    parser.add_argument("--yolo", action="store_true", help="免确认执行写入与终端命令")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"目录不存在: {root}")

    httpd, state, token = create_server(
        root=root, port=args.port, token=args.token, yolo=args.yolo, cloud_url=args.cloud_url
    )
    lic = state.license_summary()
    print("=" * 64)
    print(f"[Chat2Local 本地沙箱服务] http://127.0.0.1:{args.port}")
    print(f"[工作目录] {state.root}")
    print(f"[授权状态] {lic['tier'].upper()} ({lic})")
    print(f"[权限模式] {'YOLO 全自动' if args.yolo else '安全确认模式 (终端 y/N)'}")
    print(f"[鉴权 Token] {token}")
    print("=" * 64)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nChat2Local 本地服务已停止。")
        httpd.server_close()


if __name__ == "__main__":
    main()
