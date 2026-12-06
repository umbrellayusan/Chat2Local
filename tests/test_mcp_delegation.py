"""Security, entitlement, File-Sink, and stdio JSON-RPC 2.0 E2E tests for Reverse MCP."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

from server.bridge_server import create_server
from server.ide_autoconfig import configure_detected_ides
from server.mcp_queue import strip_outer_code_fence
from server.mcp_stdio import LoopbackClient, serve_stdio


def _http_json(port: int, path: str, token: str, method: str = "GET", body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"X-Bridge-Token": token}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


class MockVerifyCloud:
    """Mock /api/bridge/verify that asserts zero code/prompt leakage."""

    def __init__(self, valid: bool = True, reason: str = "revoked"):
        self.valid = valid
        self.reason = reason
        self.received_payloads: list[dict] = []
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                parent.received_payloads.append(body)
                if parent.valid:
                    res = {
                        "ok": True,
                        "valid": True,
                        "plan": "monthly",
                        "expires_at": int(time.time()) + 30 * 86400,
                    }
                    code = 200
                else:
                    res = {"ok": False, "valid": False, "reason": parent.reason, "error": "License revoked"}
                    code = 403
                raw = json.dumps(res).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, fmt, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class TestMcpDelegation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.ws = self.base / "workspace"
        self.ws.mkdir()
        self.home = self.base / ".chat2local"
        self.home.mkdir()
        (self.ws / "ref1.txt").write_text("REFERENCE_ONE_SECRET_MARKER_OK", encoding="utf-8")
        (self.ws / "ref2.txt").write_text("REFERENCE_TWO", encoding="utf-8")
        (self.ws / "ref3.txt").write_text("REFERENCE_THREE", encoding="utf-8")
        (self.ws / ".env").write_text("SECRET=123", encoding="utf-8")
        (self.ws / "wallet.keystore").write_text("{}", encoding="utf-8")
        (self.ws / "ledger.sqlite").write_text("db", encoding="utf-8")
        (self.ws / "site").mkdir()
        (self.ws / "site" / "existing.html").write_text("<h1>OLD</h1>\n", encoding="utf-8")
        (self.ws / "service").mkdir()
        (self.ws / "service" / "core.py").write_text("CORE = 1\n", encoding="utf-8")

        self.cloud = MockVerifyCloud(valid=True)
        self.httpd, self.state, self.token = create_server(
            root=self.ws,
            port=0,
            token="test-mcp-token",
            yolo=True,
            cloud_url=self.cloud.url,
            home_dir=self.home,
        )
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.cloud.close()
        self.tmp.cleanup()

    def _activate_pro(self):
        code, res = _http_json(
            self.port,
            "/license/activate",
            self.token,
            method="POST",
            body={"license_key": "C2L-PRO-TEST-9999"},
        )
        self.assertEqual(code, 200, res)
        self.assertEqual(res["license"]["tier"], "pro")

    def test_strip_outer_code_fence(self):
        fenced = "```html\n<div>Hello</div>\n```"
        self.assertEqual(strip_outer_code_fence(fenced, "index.html"), "<div>Hello</div>\n")
        chatter = "Here is the file:\n```python\ndef f():\n    return 1\n```\nHope this helps!"
        self.assertEqual(strip_outer_code_fence(chatter, "a.py"), "def f():\n    return 1\n")
        # Markdown containing an inner code block should stay intact
        md = "# Title\n\n```js\nconsole.log(1)\n```\n\nEnd."
        self.assertIn("# Title", strip_outer_code_fence(md, "doc.md"))

    def test_sandbox_blocks_traversal_sensitive_and_allowlist(self):
        self._activate_pro()
        # 1. Path traversal blocked on output_path and ref_paths
        for bad_out in ("../escape.txt", "../../windows.ini", ".git/config", ".bridge_backup/a.txt"):
            code, res = _http_json(
                self.port, "/mcp/tasks", self.token, method="POST",
                body={"instruction": "write", "output_path": bad_out},
            )
            self.assertEqual(code, 403, f"expected 403 for {bad_out}: {res}")
            self.assertEqual(res.get("code"), "SANDBOX_BLOCKED")

        # 2. Sensitive files blocked on output and ref_paths
        for secret in (".env", "wallet.keystore", "ledger.sqlite", "sub/id_rsa.pem"):
            code, _ = _http_json(
                self.port, "/mcp/tasks", self.token, method="POST",
                body={"instruction": "write", "output_path": secret},
            )
            self.assertEqual(code, 403)
        for secret_ref in (".env", "wallet.keystore", "ledger.sqlite", "../outside.txt"):
            code, _ = _http_json(
                self.port, "/mcp/tasks", self.token, method="POST",
                body={"instruction": "read", "output_path": "site/out.txt", "ref_paths": [secret_ref]},
            )
            self.assertEqual(code, 403)

        # 3. Write allowlist restricts writes while allowing reading non-sensitive refs
        code, res = _http_json(
            self.port, "/mcp/allowlist", self.token, method="POST", body={"allowlist": ["site", "docs"]}
        )
        self.assertEqual(code, 200)
        self.assertEqual(res["write_allowlist"], ["site", "docs"])

        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "edit core", "output_path": "service/core.py"},
        )
        self.assertEqual(code, 403, res)

        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "gen page", "output_path": "site/new.html", "ref_paths": ["service/core.py"]},
        )
        self.assertEqual(code, 202, res)

    def test_trial_and_free_entitlement_gates(self):
        # Trial rejects non-gemini platforms
        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "hi", "output_path": "site/a.html", "platform": "claude"},
        )
        self.assertEqual(code, 402, res)
        self.assertEqual(res.get("code"), "PRO_REQUIRED")
        self.assertIn("crypto-winter.xyz/portal/", res.get("error", ""))

        # Trial rejects > 2 ref_paths
        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={
                "instruction": "hi",
                "output_path": "site/a.html",
                "platform": "gemini",
                "ref_paths": ["ref1.txt", "ref2.txt", "ref3.txt"],
            },
        )
        self.assertEqual(code, 402, res)

        # Trial allows up to 5 runs; cancel refunds slot
        code, sub = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "cancel me", "output_path": "site/c.html", "platform": "gemini"},
        )
        self.assertEqual(code, 202)
        self.assertEqual(sub["license"]["mcp_trial_runs_left"], 4)
        c_code, c_res = _http_json(self.port, f"/mcp/tasks/{sub['task_id']}/cancel", self.token, method="POST", body={})
        self.assertEqual(c_code, 200)
        self.assertEqual(c_res["status"], "cancelled")
        _, st = _http_json(self.port, "/mcp/status", self.token)
        self.assertEqual(st["license"]["mcp_trial_runs_left"], 5)

        # Exhaust all 5 trial runs
        for i in range(5):
            code, _ = _http_json(
                self.port, "/mcp/tasks", self.token, method="POST",
                body={"instruction": f"task {i}", "output_path": f"site/t{i}.html", "platform": "gemini"},
            )
            self.assertEqual(code, 202)

        # 6th run is blocked cleanly with 402
        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "6th", "output_path": "site/t6.html", "platform": "gemini"},
        )
        self.assertEqual(code, 402, res)
        self.assertEqual(res.get("code"), "PRO_REQUIRED")

        # Legacy Gemini manual /execute STILL works on Free tier (v1.1.0 backwards compat)
        with self.state.lock:
            self.state.data["trial_runs_used"] = 999
            self.state._save()
        ex_code, ex_res = _http_json(
            self.port, "/execute", self.token, method="POST",
            body={"platform": "gemini", "trigger": "manual", "ops": [{"action": "list_dir", "path": "."}]},
        )
        self.assertEqual(ex_code, 200, ex_res)
        self.assertTrue(ex_res["ok"])

    def test_pro_file_sink_backup_auto_retry_and_ttl_reverify(self):
        self._activate_pro()

        # Submit task referencing 3 files + targeting existing file on Claude platform
        code, sub = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={
                "instruction": "Rewrite existing.html cleanly",
                "output_path": "site/existing.html",
                "ref_paths": ["ref1.txt", "ref2.txt", "ref3.txt"],
                "platform": "claude",
            },
        )
        self.assertEqual(code, 202, sub)
        tid = sub["task_id"]

        # Gemini worker should NOT claim a Claude task
        _, g_claim = _http_json(
            self.port, "/mcp/worker/claim", self.token, method="POST",
            body={"worker_id": "w-gem", "platform": "gemini", "label": "Gemini"},
        )
        self.assertFalse(g_claim["has_task"])

        # Claude worker claims task and sees local ref content injected into prompt
        _, c_claim = _http_json(
            self.port, "/mcp/worker/claim", self.token, method="POST",
            body={"worker_id": "w-cld", "platform": "claude", "label": "Claude"},
        )
        self.assertTrue(c_claim["has_task"])
        self.assertEqual(c_claim["task"]["task_id"], tid)
        self.assertIn("REFERENCE_ONE_SECRET_MARKER_OK", c_claim["task"]["prompt"])

        # Simulate transient failure -> Pro auto-retries once (requeues)
        _, f_res = _http_json(
            self.port, f"/mcp/tasks/{tid}/fail", self.token, method="POST",
            body={"worker_id": "w-cld", "error": "temporary DOM glitch"},
        )
        self.assertTrue(f_res["requeued"])
        self.assertEqual(f_res["status"], "queued")

        # Claim attempt 2 and complete with fenced HTML
        _, c_claim2 = _http_json(
            self.port, "/mcp/worker/claim", self.token, method="POST",
            body={"worker_id": "w-cld", "platform": "claude", "label": "Claude"},
        )
        self.assertTrue(c_claim2["has_task"])
        self.assertEqual(c_claim2["task"]["attempt"], 2)

        big_body = "```html\n<!doctype html>\n<h1>NEW CONTENT</h1>\n" + ("<p>line</p>\n" * 40) + "```"
        comp_code, comp_res = _http_json(
            self.port, f"/mcp/tasks/{tid}/complete", self.token, method="POST",
            body={"worker_id": "w-cld", "content": big_body},
        )
        self.assertEqual(comp_code, 200, comp_res)
        receipt = comp_res["receipt"]
        self.assertEqual(receipt["output_path"], "site/existing.html")
        self.assertEqual(receipt["attempt"], 2)
        self.assertTrue(receipt["backup_path"].startswith(".bridge_backup/"))
        self.assertEqual(len(receipt["preview_lines"]), 6)
        self.assertNotIn("```", (self.ws / "site" / "existing.html").read_text(encoding="utf-8"))
        # Backup preserved original OLD content
        self.assertEqual((self.ws / receipt["backup_path"]).read_text(encoding="utf-8"), "<h1>OLD</h1>\n")

        # 24h silent TTL re-verify: revoke on cloud -> downgrades without leaking prompt/code
        self.cloud.valid = False
        self.cloud.reason = "revoked"
        with self.state.lock:
            self.state.data["license_last_verified_at"] = int(time.time()) - 90000
            self.state.data["trial_runs_used"] = 999
            self.state._save()
        code, res = _http_json(
            self.port, "/mcp/tasks", self.token, method="POST",
            body={"instruction": "SUPER_PRIVATE_PROMPT", "output_path": "site/blocked.html"},
        )
        self.assertEqual(code, 402, res)
        # Verify cloud only ever received minimal {license_key, device_id}
        for sent in self.cloud.received_payloads:
            self.assertEqual(set(sent.keys()), {"license_key", "device_id"})
            self.assertNotIn("SUPER_PRIVATE_PROMPT", json.dumps(sent))

    def test_mcp_stdio_jsonrpc_end_to_end(self):
        self._activate_pro()

        # Background simulated browser extension worker polling via loopback HTTP
        stop_worker = threading.Event()

        def worker_loop():
            while not stop_worker.is_set():
                _, cl = _http_json(
                    self.port, "/mcp/worker/claim", self.token, method="POST",
                    body={"worker_id": "w-e2e", "platform": "gemini", "label": "Gemini"},
                )
                if cl.get("has_task"):
                    t = cl["task"]
                    _http_json(
                        self.port, f"/mcp/tasks/{t['task_id']}/complete", self.token, method="POST",
                        body={"worker_id": "w-e2e", "content": "```txt\nE2E_GENERATED_LINE_1\nE2E_LINE_2\n```"},
                    )
                    return
                time.sleep(0.05)

        wt = threading.Thread(target=worker_loop, daemon=True)
        wt.start()
        try:
            client = LoopbackClient(self.home, port=self.port, token=self.token, auto_wake=False)
            # Step 1: initialize + tools/list + health + submit via stdio stream
            reqs_1 = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "web_ai_health", "arguments": {}}},
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "web_ai_submit",
                        "arguments": {
                            "instruction": "Write two lines",
                            "output_path": "site/e2e_out.txt",
                            "ref_paths": ["ref1.txt"],
                            "platform": "auto",
                        },
                    },
                },
            ]
            in1 = io.BytesIO(("\n".join(json.dumps(r) for r in reqs_1) + "\n").encode("utf-8"))
            out1 = io.BytesIO()
            self.assertEqual(serve_stdio(client, in1, out1), 0)
            resps = [json.loads(line) for line in out1.getvalue().decode("utf-8").splitlines() if line.strip()]
            self.assertEqual([r["id"] for r in resps], [1, 2, 3, 4])
            tool_names = [t["name"] for t in resps[1]["result"]["tools"]]
            self.assertEqual(tool_names, ["web_ai_submit", "web_ai_wait", "web_ai_cancel", "web_ai_health"])

            submit_payload = json.loads(resps[3]["result"]["content"][0]["text"])
            self.assertFalse(resps[3]["result"]["isError"])
            tid = submit_payload["task_id"]

            # Step 2: web_ai_wait via stdio stream -> returns slim File-Sink receipt
            req_wait = {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "web_ai_wait", "arguments": {"task_id": tid, "wait_seconds": 5}},
            }
            in2 = io.BytesIO((json.dumps(req_wait) + "\n").encode("utf-8"))
            out2 = io.BytesIO()
            self.assertEqual(serve_stdio(client, in2, out2), 0)
            wait_resp = json.loads(out2.getvalue().decode("utf-8").strip())
            self.assertFalse(wait_resp["result"]["isError"])
            receipt = json.loads(wait_resp["result"]["content"][0]["text"])
            self.assertEqual(receipt["status"], "completed")
            self.assertEqual(receipt["output_path"], "site/e2e_out.txt")
            self.assertEqual(receipt["lines"], 2)
            self.assertEqual((self.ws / "site" / "e2e_out.txt").read_text(encoding="utf-8"), "E2E_GENERATED_LINE_1\nE2E_LINE_2\n")
        finally:
            stop_worker.set()
            wt.join(timeout=2)

    def test_smart_ide_autoconfig_merges_safely_and_installs_plugin(self):
        fake_user = self.base / "fake_user"
        agy_cfg_dir = fake_user / ".gemini" / "config"
        agy_cfg_dir.mkdir(parents=True)
        # Empty 0-byte mcp_config.json (exact real-world Antigravity state)
        (agy_cfg_dir / "mcp_config.json").write_text("", encoding="utf-8")

        cursor_dir = fake_user / ".cursor"
        cursor_dir.mkdir(parents=True)
        (cursor_dir / "mcp.json").write_text(
            json.dumps({"mcpServers": {"existing-tool": {"command": "node", "args": ["a.js"]}}}),
            encoding="utf-8",
        )

        res = configure_detected_ides(self.home, user_home=fake_user, install_rule=True)
        self.assertTrue(res["ok"])
        ids = {x["id"] for x in res["configured"]}
        self.assertEqual(ids, {"antigravity", "cursor"})

        agy_data = json.loads((agy_cfg_dir / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("chat2local", agy_data["mcpServers"])
        self.assertTrue((agy_cfg_dir / "plugins" / "chat2local-mcp" / "plugin.json").is_file())
        self.assertTrue((agy_cfg_dir / "plugins" / "chat2local-mcp" / "rules" / "AGENTS.md").is_file())

        cur_data = json.loads((cursor_dir / "mcp.json").read_text(encoding="utf-8"))
        # Existing user MCP server preserved untouched + backup created
        self.assertIn("existing-tool", cur_data["mcpServers"])
        self.assertIn("chat2local", cur_data["mcpServers"])
        self.assertTrue((cursor_dir / "mcp.json.chat2local.bak").is_file())


if __name__ == "__main__":
    unittest.main()
