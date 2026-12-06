"""Stateless MCP stdio JSON-RPC 2.0 adapter for Chat2Local Reverse MCP Delegation.

Spawns cleanly per IDE window (Antigravity / Cursor / Claude Code) with zero
port conflicts by forwarding all tool calls strictly over loopback HTTP to the
singleton Chat2Local sandbox server on 127.0.0.1:<port>.

All diagnostics go exclusively to stderr so stdout stays strictly JSON-RPC 2.0.
"""

from __future__ import annotations

import argparse
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import sys
import urllib.parse

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from bridge_server import BRIDGE_VERSION, DEFAULT_HOME_DIR, load_home_config
from mcp_queue import build_ide_mcp_config
from native_host import ensure_server_running

SERVER_NAME = "chat2local"
SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")

MCP_TOOLS = [
    {
        "name": "web_ai_submit",
        "description": (
            "Delegate heavy file generation (long HTML/CSS/JS, translations, docs, tests) "
            "to a logged-in Web AI tab (Gemini/ChatGPT/Claude/DeepSeek) via Chat2Local File-Sink. "
            "Pass relative ref_paths so the local sandbox reads references directly without "
            "consuming IDE tokens. Returns task_id immediately; follow up with web_ai_wait."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "instruction": {
                    "type": "string",
                    "description": "Clear, complete generation prompt for the Web AI.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Relative path inside the locked workspace where output will be written directly.",
                },
                "ref_paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional relative paths of local reference files read by the local sandbox (not sent through IDE).",
                },
                "platform": {
                    "type": "string",
                    "enum": ["auto", "gemini", "chatgpt", "claude", "deepseek"],
                    "default": "auto",
                    "description": "Target Web AI platform (Trial: gemini/auto; Pro: all 4 platforms).",
                },
                "overwrite": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether to overwrite an existing file (automatic .bridge_backup snapshot is always created).",
                },
            },
            "required": ["instruction", "output_path"],
        },
    },
    {
        "name": "web_ai_wait",
        "description": (
            "Wait up to 25 seconds for a submitted web_ai_submit task. Returns 'queued' or 'running' "
            "gently if still generating (call again to keep waiting). When completed, returns ONLY "
            "compact File-Sink metadata (path, bytes, lines, 6-line preview, backup_path) — never the full file."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "Task ID returned by web_ai_submit."},
                "wait_seconds": {
                    "type": "number",
                    "default": 20,
                    "minimum": 0,
                    "maximum": 25,
                    "description": "Max seconds to long-poll per call (capped at 25s to prevent IDE RPC timeout).",
                },
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "web_ai_cancel",
        "description": "Cancel a queued or running reverse MCP delegation task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "Task ID to cancel."},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "web_ai_health",
        "description": (
            "Check Chat2Local local sandbox status, online browser MCP Worker tabs/platforms, "
            "Pro/Trial entitlement quota, locked workspace root, and write allowlist."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def _log(msg: str) -> None:
    try:
        sys.stderr.write(f"[chat2local-mcp] {msg}\n")
        sys.stderr.flush()
    except Exception:
        pass


class LoopbackClient:
    """Direct 127.0.0.1 HTTP client (immune to system HTTP proxies)."""

    def __init__(self, home_dir: Path, port: int | None = None, token: str | None = None, auto_wake: bool = True):
        self.home_dir = home_dir.expanduser().resolve()
        self.port_override = port
        self.token_override = token
        self.auto_wake = auto_wake

    def _resolve_conn(self) -> tuple[int, str]:
        cfg = load_home_config(self.home_dir)
        port = int(self.port_override or cfg.get("port") or 18923)
        if self.token_override:
            token = self.token_override.strip()
        else:
            token_file = self.home_dir / ".bridge_token"
            token = token_file.read_text(encoding="utf-8").strip() if token_file.is_file() else ""
        return port, token

    def request(self, method: str, path: str, body: dict | None = None, timeout: float = 30.0) -> tuple[int, dict]:
        port, token = self._resolve_conn()
        code, data = self._raw_request(port, token, method, path, body, timeout)
        if code == 0 and self.auto_wake:
            woke = ensure_server_running(home_dir=self.home_dir, force_restart=False)
            if woke.get("ok"):
                port = int(woke.get("port") or port)
                token = str(woke.get("token") or token)
                code, data = self._raw_request(port, token, method, path, body, timeout)
            else:
                return 0, {"ok": False, "error": woke.get("error") or "无法连接到 Chat2Local 本地沙箱服务"}
        return code, data

    @staticmethod
    def _raw_request(port: int, token: str, method: str, path: str, body: dict | None, timeout: float) -> tuple[int, dict]:
        headers = {"X-Bridge-Token": token}
        raw_body = None
        if body is not None:
            raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(raw_body))
        try:
            with closing(HTTPConnection("127.0.0.1", port, timeout=timeout)) as conn:
                conn.request(method, path, body=raw_body, headers=headers)
                resp = conn.getresponse()
                payload = resp.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(payload) if payload else {}
                except ValueError:
                    parsed = {"ok": False, "error": payload[:300]}
                return resp.status, parsed
        except (OSError, HTTPException) as exc:
            return 0, {"ok": False, "error": f"本地沙箱连接失败 (127.0.0.1:{port}): {exc}"}


def call_tool(client: LoopbackClient, name: str, arguments: dict | None) -> tuple[bool, dict]:
    args = arguments if isinstance(arguments, dict) else {}
    if name == "web_ai_health":
        code, data = client.request("GET", "/mcp/status", timeout=8.0)
        if code == 200 and data.get("ok"):
            return True, {
                "ok": True,
                "root": data.get("root"),
                "write_allowlist": data.get("write_allowlist", []),
                "online_platforms": data.get("online_platforms", []),
                "workers": data.get("workers", []),
                "queued": data.get("queued", 0),
                "running": data.get("running", 0),
                "license": data.get("license", {}),
            }
        return False, data

    if name == "web_ai_submit":
        payload = {
            "instruction": args.get("instruction", ""),
            "output_path": args.get("output_path", ""),
            "ref_paths": args.get("ref_paths") or [],
            "platform": args.get("platform") or "auto",
            "overwrite": args.get("overwrite", True),
        }
        code, data = client.request("POST", "/mcp/tasks", body=payload, timeout=15.0)
        return (code in (200, 202) and bool(data.get("ok"))), data

    if name == "web_ai_wait":
        tid = str(args.get("task_id") or "").strip()
        if not tid:
            return False, {"ok": False, "error": "task_id 不能为空"}
        wait_sec = float(args.get("wait_seconds", 20))
        wait_sec = max(0.0, min(wait_sec, 25.0))
        q = urllib.parse.urlencode({"wait": f"{wait_sec:.1f}"})
        code, data = client.request(
            "GET",
            f"/mcp/tasks/{urllib.parse.quote(tid, safe='')}?{q}",
            timeout=wait_sec + 8.0,
        )
        ok = code == 200 and data.get("status") not in ("failed", "cancelled") and data.get("ok") is not False
        return ok, data

    if name == "web_ai_cancel":
        tid = str(args.get("task_id") or "").strip()
        if not tid:
            return False, {"ok": False, "error": "task_id 不能为空"}
        code, data = client.request(
            "POST",
            f"/mcp/tasks/{urllib.parse.quote(tid, safe='')}/cancel",
            body={},
            timeout=10.0,
        )
        return (code == 200 and bool(data.get("ok"))), data

    return False, {"ok": False, "error": f"Unknown tool: {name}"}


def handle_rpc_message(client: LoopbackClient, msg: dict) -> dict | None:
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Notifications have no id -> no response per JSON-RPC 2.0
    if msg_id is None and method in ("notifications/initialized", "notifications/cancelled"):
        return None

    if method == "initialize":
        req_ver = str(params.get("protocolVersion") or SUPPORTED_PROTOCOLS[0])
        proto = req_ver if req_ver in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": BRIDGE_VERSION},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments")
        ok, data = call_tool(client, tool_name, tool_args)
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                "isError": not ok,
            },
        }

    if msg_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_message(stream) -> tuple[dict | None, str]:
    """Read either NDJSON (MCP standard stdio) or Content-Length framed JSON-RPC."""
    while True:
        line = stream.readline()
        if not line:
            return None, "ndjson"
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stream.read(length)
            return json.loads(body.decode("utf-8")), "lsp"
        return json.loads(stripped.decode("utf-8")), "ndjson"


def _write_message(stream, payload: dict, mode: str = "ndjson") -> None:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if mode == "lsp":
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stream.write(header + encoded)
    else:
        stream.write(encoded + b"\n")
    stream.flush()


def serve_stdio(client: LoopbackClient, in_stream=None, out_stream=None) -> int:
    inp = in_stream or sys.stdin.buffer
    out = out_stream or sys.stdout.buffer
    while True:
        try:
            msg, mode = _read_message(inp)
        except Exception as exc:
            _log(f"JSON-RPC read error: {exc}")
            _write_message(out, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}})
            continue
        if msg is None:
            return 0
        try:
            resp = handle_rpc_message(client, msg)
        except Exception as exc:
            _log(f"RPC handler error: {exc}")
            resp = {
                "jsonrpc": "2.0",
                "id": msg.get("id") if isinstance(msg, dict) else None,
                "error": {"code": -32603, "message": str(exc)},
            }
        if resp is not None:
            _write_message(out, resp, mode=mode)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chat2Local stateless MCP stdio server")
    parser.add_argument("--home", default=str(DEFAULT_HOME_DIR), help="Chat2Local config directory")
    parser.add_argument("--port", type=int, default=None, help="Optional loopback bridge port override")
    parser.add_argument("--token", default=None, help="Optional loopback token override")
    parser.add_argument("--print-config", action="store_true", help="Print ready-to-paste mcpServers JSON and exit")
    args = parser.parse_args(argv)

    home_dir = Path(args.home).expanduser().resolve()
    if args.print_config:
        print(json.dumps(build_ide_mcp_config(home_dir, SERVER_DIR), ensure_ascii=False, indent=2))
        return 0

    if os.name == "nt":
        try:
            import msvcrt

            msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
            msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
        except Exception:
            pass

    client = LoopbackClient(home_dir=home_dir, port=args.port, token=args.token, auto_wake=True)
    return serve_stdio(client)


if __name__ == "__main__":
    raise SystemExit(main())
