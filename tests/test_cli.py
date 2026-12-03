import ast
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

from chat2local import cli
from packaging_check import parse_project, validate_project
from server.bridge_server import BRIDGE_VERSION

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_commands_and_legacy_root(self):
        for command in ("start", "install"):
            with self.subTest(command=command):
                args = cli.parse_args([command, "--root", "."])
                self.assertEqual(args.command, command)
                self.assertEqual(args.root, ROOT)
        status = cli.parse_args(["status"])
        self.assertEqual(status.port, 18923)
        self.assertEqual(cli.parse_args(["--root", "."]).command, "start")
        self.assertEqual(cli.parse_args(["--root=."]).command, "start")

    def test_invalid_root_or_port_is_rejected(self):
        with TemporaryDirectory() as temp, redirect_stderr(io.StringIO()):
            for args in (["start", "--root", str(Path(temp) / "missing")], ["status", "--port", "0"]):
                with self.subTest(args=args), self.assertRaises(SystemExit) as stopped:
                    cli.parse_args(args)
                self.assertEqual(stopped.exception.code, 2)

    def test_start_and_install_dispatch_existing_scripts(self):
        with patch.object(cli.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(cli.main(["start", "--root", ".", "--port", "19001"]), 0)
            argv = run.call_args.args[0]
            self.assertEqual(argv[:2], [sys.executable, str(ROOT / "server/bridge_server.py")])
            self.assertIn("--quiet", argv)
            self.assertEqual(argv[-4:], ["--port", "19001", "--root", str(ROOT)])
            with patch.object(cli, "installation_python", return_value="persistent-python"):
                self.assertEqual(cli.main(["install", "--no-autostart"]), 0)
            argv = run.call_args.args[0]
            self.assertEqual(argv[:2], ["persistent-python", str(ROOT / "server/install_host.py")])
            self.assertIn("--no-autostart", argv)

    def test_pipx_install_requires_persistent_interpreter(self):
        with TemporaryDirectory() as temp:
            base = Path(temp) / "python.exe"
            base.touch()
            venv = Path(temp) / "pipx"
            venv.mkdir()
            temporary = venv / "python.exe"
            temporary.touch()
            with patch.multiple(cli.sys, prefix=str(venv), base_prefix=temp, _base_executable=str(base)):
                self.assertEqual(cli.installation_python(), str(base.resolve()))
            with patch.multiple(cli.sys, prefix=str(venv), base_prefix=temp, _base_executable=str(temporary)):
                with self.assertRaises(OSError):
                    cli.installation_python()

    def test_status_reads_authenticated_loopback_and_does_not_follow_redirect(self):
        token = "fixture-token"
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get("X-Bridge-Token")))
                if self.server.redirect:
                    self.send_response(302)
                    self.send_header("Location", "/should-not-follow")
                    self.end_headers()
                    return
                body = b'{"ok": true, "version": "1.1.0", "root": "private-fixture"}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with TemporaryDirectory() as temp, HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.redirect = False
            (Path(temp) / ".bridge_token").write_text(token, encoding="utf-8")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                argv = ["status", "--port", str(server.server_port), "--home", temp]
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(cli.main(argv), 0)
                    self.assertIn("v1.1.0", out.getvalue())
                    self.assertNotIn(token, out.getvalue())
                    self.assertNotIn("private-fixture", out.getvalue())
                    server.redirect = True
                    self.assertEqual(cli.main(argv), 1)
                    self.assertIn("302", err.getvalue())
                self.assertEqual(requests, [("/health", token), ("/health", token)])
            finally:
                server.shutdown()
                thread.join(2)

    def test_release_version_and_dependencies(self):
        project = parse_project((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        release = ast.parse((ROOT / "scripts/build_release.py").read_text(encoding="utf-8"))
        build_version = next(ast.literal_eval(item.value) for item in release.body
                             if isinstance(item, ast.Assign) and any(isinstance(target, ast.Name)
                                and target.id == "VERSION" for target in item.targets))
        self.assertEqual((validate_project(project), cli.VERSION, BRIDGE_VERSION, build_version), ("1.1.0",) * 4)
        self.assertEqual(project["project"]["dependencies"], [])


if __name__ == "__main__":
    unittest.main()
