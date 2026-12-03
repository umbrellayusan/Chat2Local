"""Zero-admin 1-click installer for Chat2Local v1.1.0 Auto-Connect.

Installs the local sandbox runtime into ~/.chat2local/bin/, registers Chrome /
Edge / Brave / Firefox Native Messaging hosts (HKCU on Windows, user dirs on
macOS/Linux), enables silent background startup, and launches the bridge now.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import sys

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from bridge_server import (
    BRIDGE_VERSION,
    DEFAULT_CLOUD_URL,
    DEFAULT_HOME_DIR,
    load_home_config,
    pick_directory_dialog,
    save_home_config,
)
from native_host import HOST_NAME, ensure_server_running

FIXED_UNPACKED_EXT_ID = "hcphoijmjncfokocfcfgaoijbkneffgm"
FIREFOX_ADDON_ID = "chat2local@crypto-winter.xyz"


def discover_installed_chromium_ext_ids() -> list[str]:
    """Find any already-installed Chat2Local / Gemini Local Bridge extension IDs."""
    found: set[str] = {FIXED_UNPACKED_EXT_ID}
    candidates: list[Path] = []
    if os.name == "nt":
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        for rel in (
            r"Google\Chrome\User Data",
            r"Microsoft\Edge\User Data",
            r"BraveSoftware\Brave-Browser\User Data",
        ):
            p = local_app / rel
            if p.exists():
                candidates.append(p)
    elif sys.platform == "darwin":
        home = Path.home()
        for rel in (
            "Library/Application Support/Google/Chrome",
            "Library/Application Support/Microsoft Edge",
            "Library/Application Support/BraveSoftware/Brave-Browser",
        ):
            p = home / rel
            if p.exists():
                candidates.append(p)
    else:
        home = Path.home()
        for rel in (
            ".config/google-chrome",
            ".config/microsoft-edge",
            ".config/chromium",
            ".config/BraveSoftware/Brave-Browser",
        ):
            p = home / rel
            if p.exists():
                candidates.append(p)

    for base in candidates:
        for fname in ("Secure Preferences", "Preferences"):
            for pref in base.glob(f"*/{fname}"):
                try:
                    data = json.loads(pref.read_text(encoding="utf-8"))
                    settings = data.get("extensions", {}).get("settings", {})
                    for eid, info in settings.items():
                        name = str((info.get("manifest") or {}).get("name") or "").lower()
                        path_str = str(info.get("path") or "").lower()
                        if any(k in name or k in path_str for k in ("chat2local", "gemini local bridge", "crypto-winter")):
                            if isinstance(eid, str) and len(eid) == 32 and eid.isalpha():
                                found.add(eid)
                except Exception:
                    continue
    return sorted(found)


def copy_runtime_files(home_dir: Path) -> Path:
    bin_dir = home_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("bridge_server.py", "native_host.py"):
        src = SERVER_DIR / fname
        if src.exists():
            shutil.copy2(src, bin_dir / fname)
    for sel_candidate in (
        SERVER_DIR.parent / "extension" / "selectors.default.json",
        SERVER_DIR / "selectors.default.json",
    ):
        if sel_candidate.exists():
            shutil.copy2(sel_candidate, bin_dir / "selectors.default.json")
            break
    return bin_dir


def write_native_wrappers(home_dir: Path, bin_dir: Path, extra_ids: list[str]) -> tuple[Path, Path]:
    py_exe = str(Path(sys.executable).resolve())
    native_script = bin_dir / "native_host.py"
    if os.name == "nt":
        wrapper = bin_dir / "native_host_wrapper.bat"
        wrapper.write_text(f'@echo off\r\n"{py_exe}" "{native_script}" %*\r\n', encoding="utf-8")
    else:
        wrapper = bin_dir / "native_host_wrapper.sh"
        wrapper.write_text(f'#!/bin/sh\nexec "{py_exe}" "{native_script}" "$@"\n', encoding="utf-8")
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    ext_ids = sorted(set(discover_installed_chromium_ext_ids()) | {e.strip() for e in extra_ids if e.strip()})
    chromium_manifest = {
        "name": HOST_NAME,
        "description": "Chat2Local Local Sandbox Auto-Connect Host (crypto-winter.xyz)",
        "path": str(wrapper),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{eid}/" for eid in ext_ids],
    }
    firefox_manifest = {
        "name": HOST_NAME,
        "description": "Chat2Local Local Sandbox Auto-Connect Host (crypto-winter.xyz)",
        "path": str(wrapper),
        "type": "stdio",
        "allowed_extensions": [FIREFOX_ADDON_ID],
    }

    chromium_json = home_dir / f"{HOST_NAME}.chromium.json"
    firefox_json = home_dir / f"{HOST_NAME}.firefox.json"
    chromium_json.write_text(json.dumps(chromium_manifest, indent=2), encoding="utf-8")
    firefox_json.write_text(json.dumps(firefox_manifest, indent=2), encoding="utf-8")
    return chromium_json, firefox_json


def register_native_hosts(chromium_json: Path, firefox_json: Path) -> list[str]:
    registered: list[str] = []
    if os.name == "nt":
        import winreg

        reg_targets = [
            ("Chrome", rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}", chromium_json),
            ("Edge", rf"Software\Microsoft\Edge\NativeMessagingHosts\{HOST_NAME}", chromium_json),
            ("Brave", rf"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\{HOST_NAME}", chromium_json),
            ("Firefox", rf"Software\Mozilla\NativeMessagingHosts\{HOST_NAME}", firefox_json),
        ]
        for label, subkey, manifest_path in reg_targets:
            try:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest_path))
                registered.append(label)
            except Exception:
                pass
    else:
        home = Path.home()
        if sys.platform == "darwin":
            targets = [
                ("Chrome", home / "Library/Application Support/Google/Chrome/NativeMessagingHosts", chromium_json),
                ("Edge", home / "Library/Application Support/Microsoft Edge/NativeMessagingHosts", chromium_json),
                ("Brave", home / "Library/Application Support/BraveSoftware/Brave-Browser/NativeMessagingHosts", chromium_json),
                ("Firefox", home / "Library/Application Support/Mozilla/NativeMessagingHosts", firefox_json),
            ]
        else:
            targets = [
                ("Chrome", home / ".config/google-chrome/NativeMessagingHosts", chromium_json),
                ("Edge", home / ".config/microsoft-edge/NativeMessagingHosts", chromium_json),
                ("Chromium", home / ".config/chromium/NativeMessagingHosts", chromium_json),
                ("Firefox", home / ".mozilla/native-messaging-hosts", firefox_json),
            ]
        for label, folder, src_json in targets:
            try:
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_json, folder / f"{HOST_NAME}.json")
                registered.append(label)
            except Exception:
                pass
    return registered


def register_windows_autostart(home_dir: Path, bin_dir: Path, port: int, cloud_url: str) -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg

        py_exe = Path(sys.executable).resolve()
        pyw = py_exe.with_name("pythonw.exe")
        runner = str(pyw if pyw.exists() else py_exe)
        bridge_py = str(bin_dir / "bridge_server.py")
        vbs = bin_dir / "start_silent.vbs"
        cmd_line = (
            f'"""{runner}"" ""{bridge_py}"" --port {port} --home ""{home_dir}"" '
            f'--cloud-url ""{cloud_url}"" --yolo --quiet"'
        )
        vbs.write_text(f'CreateObject("WScript.Shell").Run {cmd_line}, 0, False\r\n', encoding="utf-8")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            winreg.SetValueEx(key, "Chat2LocalBridge", 0, winreg.REG_SZ, f'wscript.exe "{vbs}"')
        return True
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Chat2Local v{BRIDGE_VERSION} 1-Click Auto-Connect Installer")
    parser.add_argument("--root", default=None, help="默认锁定的本地项目目录")
    parser.add_argument("--port", type=int, default=18923, help="本地监听端口")
    parser.add_argument("--cloud-url", default=DEFAULT_CLOUD_URL, help="授权校验服务地址")
    parser.add_argument("--home", default=str(DEFAULT_HOME_DIR), help="配置目录")
    parser.add_argument("--extra-id", action="append", default=[], help="额外授权的扩展 ID")
    parser.add_argument("--no-gui", action="store_true", help="跳过弹窗选文件夹")
    parser.add_argument("--no-autostart", action="store_true", help="不添加开机静默自启")
    args = parser.parse_args()

    home_dir = Path(args.home).expanduser().resolve()
    home_dir.mkdir(parents=True, exist_ok=True)
    existing = load_home_config(home_dir)

    workspace = args.root or existing.get("workspace")
    if not workspace and not args.no_gui:
        print("请在弹出的窗口中选择 Chat2Local 默认锁定的项目文件夹...")
        workspace = pick_directory_dialog(str(Path.home()))
    if not workspace or not Path(workspace).expanduser().is_dir():
        workspace = str(Path.home().resolve())
    else:
        workspace = str(Path(workspace).expanduser().resolve())

    bin_dir = copy_runtime_files(home_dir)
    save_home_config(home_dir, {
        "workspace": workspace,
        "port": args.port,
        "cloud_url": args.cloud_url,
        "yolo": True,
    })
    chromium_json, firefox_json = write_native_wrappers(home_dir, bin_dir, args.extra_id)
    browsers = register_native_hosts(chromium_json, firefox_json)
    autostart_ok = False if args.no_autostart else register_windows_autostart(home_dir, bin_dir, args.port, args.cloud_url)

    # Start or restart the daemon from the installed runtime copy
    status = ensure_server_running(home_dir=home_dir, force_restart=True)
    print("=" * 64)
    print(f"[Chat2Local v{BRIDGE_VERSION} 一键自动连接安装完成]")
    print(f"  运行目录: {bin_dir}")
    print(f"  锁定工作区: {workspace}")
    print(f"  已注册自动唤醒浏览器: {', '.join(browsers) if browsers else '无'}")
    print(f"  开机无黑框自启: {'已开启' if autostart_ok else '未启用'}")
    if status.get("ok"):
        print(f"  后台服务状态: 运行中 (http://127.0.0.1:{status['port']} 🟢)")
        print("  ✅ 现在直接打开 Gemini / ChatGPT / Claude / DeepSeek 即可自动连接！")
        print("  ✅ 无需再开黑框终端，也无需手动复制 Token；如有 Pro 授权码直接在插件首屏输入激活即可。")
    else:
        print(f"  ⚠️ 后台启动提示: {status.get('error')}")
    print("=" * 64)
    return 0 if status.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
