from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cloud_api.bridge_license import BridgeLicenseStore
from server.bridge_server import create_server, safe_path


class Chat2LocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.ws = self.base / "workspace"
        self.ws.mkdir()
        (self.ws / "hello.txt").write_text("line1\nline2\n", encoding="utf-8")
        (self.ws / ".env").write_text("SECRET=123", encoding="utf-8")

        self.cloud_store = BridgeLicenseStore(
            self.base / "cloud.db",
            default_selectors_path=ROOT / "extension" / "selectors.default.json",
        )
        self.cloud_store.set_selectors(
            {"version": "2026.12.01-hotfix", "platforms": {"gemini": {"label": "Gemini-Hot"}}}
        )

        store_ref = self.cloud_store

        class MockCloud(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                res = store_ref.verify_license(body.get("license_key", ""))
                raw = json.dumps(res).encode("utf-8")
                self.send_response(200 if res.get("ok") else 401)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, fmt, *args):
                pass

        self.cloud_srv = ThreadingHTTPServer(("127.0.0.1", 0), MockCloud)
        self.cloud_port = self.cloud_srv.server_address[1]
        threading.Thread(target=self.cloud_srv.serve_forever, daemon=True).start()

        self.httpd, self.state, self.token = create_server(
            root=self.ws,
            port=0,
            token="test-token-123",
            yolo=True,
            cloud_url=f"http://127.0.0.1:{self.cloud_port}",
            state_file=self.base / ".bridge_state.json",
        )
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.cloud_srv.shutdown()
        self.cloud_srv.server_close()
        self.tmp.cleanup()

    def _req(self, path, method="GET", payload=None, token="test-token-123"):
        headers = {"X-Bridge-Token": token}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_security_guards(self):
        with self.assertRaises(PermissionError):
            safe_path(self.ws, "../outside.txt")
        with self.assertRaises(PermissionError):
            safe_path(self.ws, ".env")
        code, _ = self._req("/health", token="wrong")
        self.assertEqual(code, 401)

    def test_trial_expiry_and_pro_activation_hot_selectors(self):
        # Exhaust trial runs
        self.state.data["trial_runs_used"] = 50
        self.state._save()

        # Free tier still allows Gemini manual
        code, body = self._req(
            "/execute",
            "POST",
            {"platform": "gemini", "trigger": "manual", "ops": [{"action": "list_dir", "path": "."}]},
        )
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])

        # Free tier blocks auto-loop & multi-platform with 402
        code, body = self._req(
            "/execute",
            "POST",
            {"platform": "chatgpt", "trigger": "auto", "ops": [{"action": "list_dir", "path": "."}]},
        )
        self.assertEqual(code, 402)

        # Issue Base USDC Pro key and activate
        issued = self.cloud_store.issue_license("0xabc123", "monthly", "tx_0x1")
        code, act = self._req("/license/activate", "POST", {"license_key": issued["license_key"]})
        self.assertEqual(code, 200)
        self.assertEqual(act["license"]["tier"], "pro")

        # Pro unlocks ChatGPT auto-loop and hot-synced selectors
        code, body = self._req(
            "/execute",
            "POST",
            {"platform": "chatgpt", "trigger": "auto", "ops": [{"action": "read_file", "path": "hello.txt"}]},
        )
        self.assertEqual(code, 200)
        self.assertIn("line1", body["results"][0]["content"])

        code, sel = self._req("/selectors", "GET")
        self.assertEqual(code, 200)
        self.assertEqual(sel["selectors"]["version"], "2026.12.01-hotfix")

    def test_async_job_grep_and_abort(self):
        import time as _time

        code, start = self._req(
            "/execute_async",
            "POST",
            {"platform": "gemini", "trigger": "manual", "ops": [{"action": "grep_search", "path": ".", "query": "line2"}]},
        )
        self.assertEqual(code, 202)
        job_id = start["job_id"]
        done_body = None
        for _ in range(30):
            c2, b2 = self._req(f"/jobs/{job_id}", "GET")
            self.assertEqual(c2, 200)
            if b2["done"]:
                done_body = b2
                break
            _time.sleep(0.1)
        self.assertIsNotNone(done_body)
        self.assertTrue(done_body["results"][0]["ok"])
        self.assertIn("hello.txt:2: line2", done_body["results"][0]["matches"][0])

        # Verify abort kills a sleeping command promptly
        sleep_cmd = "Start-Sleep -Seconds 30" if sys.platform.startswith("win") else "sleep 30"
        code, start2 = self._req(
            "/execute_async",
            "POST",
            {"platform": "gemini", "trigger": "manual", "ops": [{"action": "run_cmd", "command": sleep_cmd, "timeout": 30}]},
        )
        self.assertEqual(code, 202)
        job_id2 = start2["job_id"]
        _time.sleep(0.4)
        ca, ba = self._req(f"/jobs/{job_id2}/abort", "POST", {})
        self.assertEqual(ca, 200)
        self.assertTrue(ba["aborted"])
        aborted_body = None
        for _ in range(40):
            c3, b3 = self._req(f"/jobs/{job_id2}", "GET")
            if b3["done"]:
                aborted_body = b3
                break
            _time.sleep(0.15)
        self.assertIsNotNone(aborted_body)
        self.assertTrue(aborted_body["aborted"])

    def test_verify_accepts_valid_and_plan_id_schema(self):
        # Match crypto-winter.xyz /api/bridge/verify response shape: {valid, plan_id, expires_at}
        class ProdSchemaCloud(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                raw = json.dumps({
                    "valid": True,
                    "plan_id": "annual",
                    "expires_at": 4102444800,
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, fmt, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), ProdSchemaCloud)
        p = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            code, act = self._req(
                "/license/activate",
                "POST",
                {"license_key": "C2L-PRO-TEST-KEY", "cloud_url": f"http://127.0.0.1:{p}"},
            )
            self.assertEqual(code, 200)
            self.assertEqual(act["license"]["tier"], "pro")
            self.assertEqual(act["license"]["plan"], "annual")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_native_host_auto_starts_and_reuses_daemon(self):
        import socket
        from server.bridge_server import save_home_config
        from server.native_host import _post_local, handle_request

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            free_port = s.getsockname()[1]

        iso_home = self.base / ".chat2local_iso"
        save_home_config(iso_home, {"workspace": str(self.ws), "port": free_port, "yolo": True})
        res1 = handle_request({"action": "ensure_running"}, home_dir=iso_home)
        try:
            self.assertTrue(res1.get("ok"), msg=str(res1))
            self.assertTrue(res1.get("auto_started"))
            self.assertEqual(res1.get("port"), free_port)
            self.assertTrue(res1.get("token"))
            self.assertEqual(Path(res1["root"]).resolve(), self.ws.resolve())
            self.assertEqual(res1["health"]["version"], "1.1.0")

            # Second call reuses live daemon without spawning a second copy
            res2 = handle_request({"action": "ensure_running"}, home_dir=iso_home)
            self.assertTrue(res2.get("ok"))
            self.assertFalse(res2.get("auto_started"))
            self.assertEqual(res2.get("token"), res1.get("token"))
        finally:
            if res1.get("token"):
                _post_local(free_port, res1["token"], "/shutdown", {})


if __name__ == "__main__":
    unittest.main()
