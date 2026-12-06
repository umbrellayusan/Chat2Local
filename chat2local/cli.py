"""Chat2Local console commands for the existing loopback host and installer."""

import argparse
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import subprocess
import sys

VERSION = "1.1.0"
DEFAULT_HOME = Path.home() / ".chat2local"
DEFAULT_PORT = 18923
MAX_HEALTH_BYTES = 64 * 1024


def project_directory(value):
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError("Choose an existing project directory.")
    return path


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1 and 65535.")
    return port


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="chat2local", description="Chat2Local local coding bridge.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start", help="Run the bridge in the foreground.")
    install = commands.add_parser("install", help="Register browser Native Messaging and start the local bridge.")
    status = commands.add_parser("status", help="Check the authenticated loopback health endpoint.")
    mcp = commands.add_parser("mcp", help="Run the stateless MCP stdio server for Antigravity, Cursor, or Claude Code.")
    mcp_cfg = commands.add_parser("mcp-config", help="Print ready-to-paste mcpServers JSON for your IDE.")
    setup_ide = commands.add_parser("setup-ide", help="Auto-detect and configure Antigravity, Cursor, and Claude Code for Chat2Local MCP.")
    for command in (start, install):
        command.add_argument("--root", type=project_directory, help="Existing project directory.")
    for command in (start, install, status, mcp):
        command.add_argument("--port", type=port_number, default=DEFAULT_PORT)
    for command in (start, status, mcp, mcp_cfg, setup_ide):
        command.add_argument("--home", type=Path, default=DEFAULT_HOME, help="Bridge state and configuration directory.")
    start.add_argument("--yolo", action="store_true", help="Allow the bridge to execute without terminal confirmation.")
    install.add_argument("--no-autostart", action="store_true", help="Skip Windows sign-in autostart.")
    # Preserve the C-4 invocation with --root before subcommands were introduced.
    if argv and (argv[0] == "--root" or argv[0].startswith("--root=")):
        argv = ["start", *argv]
    return parser.parse_args(argv)


def runtime_script(filename):
    package = Path(__file__).resolve().parent
    installed = package / "_sandbox" / filename
    return installed if installed.is_file() else package.parent / "server" / filename


def installation_python():
    """Use a stable base interpreter for wrappers that outlive pipx run caches."""
    executable = Path(getattr(sys, "_base_executable", None) or sys.executable).resolve()
    if not executable.is_file():
        raise OSError("A persistent base Python executable is required to register Native Messaging.")
    if sys.prefix != sys.base_prefix and executable.is_relative_to(Path(sys.prefix).resolve()):
        raise OSError("Native Messaging requires a Python executable outside this temporary environment.")
    return str(executable)


def run_host(args):
    if args.command == "install":
        command = [installation_python(), str(runtime_script("install_host.py"))]
        if args.no_autostart:
            command.append("--no-autostart")
    elif args.command == "mcp":
        command = [sys.executable, str(runtime_script("mcp_stdio.py")), "--home", str(args.home), "--port", str(args.port)]
        return subprocess.run(command, check=False).returncode
    elif args.command == "mcp-config":
        command = [sys.executable, str(runtime_script("mcp_stdio.py")), "--home", str(args.home), "--print-config"]
        return subprocess.run(command, check=False).returncode
    elif args.command == "setup-ide":
        script_dir = runtime_script("ide_autoconfig.py").parent
        code = (
            f"import json, sys; from pathlib import Path; sys.path.insert(0, {str(script_dir)!r}); "
            f"from ide_autoconfig import configure_detected_ides; "
            f"print(json.dumps(configure_detected_ides(Path({str(args.home)!r}), Path({str(script_dir)!r})), ensure_ascii=False, indent=2))"
        )
        return subprocess.run([sys.executable, "-c", code], check=False).returncode
    else:
        command = [sys.executable, str(runtime_script("bridge_server.py")), "--home", str(args.home), "--quiet"]
        if args.yolo:
            command.append("--yolo")
    command.extend(["--port", str(args.port)])
    if args.root is not None:
        command.extend(["--root", str(args.root)])
    return subprocess.run(command, check=False).returncode


def show_status(port, home):
    try:
        token_file = home.expanduser() / ".bridge_token"
        token = token_file.read_text(encoding="utf-8").strip() if token_file.is_file() else ""
        headers = {"X-Bridge-Token": token} if token else {}
        # Connect directly to loopback. Proxies and redirects never receive the token.
        with closing(HTTPConnection("127.0.0.1", port, timeout=2)) as connection:
            connection.request("GET", "/health", headers=headers)
            response = connection.getresponse()
            if response.status != 200:
                print(f"Chat2Local health check failed (HTTP {response.status}).", file=sys.stderr)
                return 1
            raw = response.read(MAX_HEALTH_BYTES + 1)
        health = json.loads(raw) if len(raw) <= MAX_HEALTH_BYTES else None
        if not isinstance(health, dict) or health.get("ok") is not True:
            raise ValueError("Invalid health response.")
        version = health.get("version")
        label = f" v{version}" if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version) else ""
        print(f"Chat2Local{label} is running on 127.0.0.1:{port}.")
        return 0
    except (OSError, ValueError, HTTPException):
        print(f"Chat2Local health check unavailable on 127.0.0.1:{port}.", file=sys.stderr)
        return 1


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.command == "status":
        return show_status(args.port, args.home)
    try:
        return run_host(args)
    except KeyboardInterrupt:
        return 130
    except OSError as error:
        print(f"Chat2Local could not start the command: {error}", file=sys.stderr)
        return 1
