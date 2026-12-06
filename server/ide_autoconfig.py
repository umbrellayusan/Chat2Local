"""Smart IDE auto-detection & safe non-destructive MCP wiring for Chat2Local.

Automatically detects installed MCP-capable IDEs (Antigravity, Cursor, Claude Code),
safely merges only `mcpServers.chat2local` without touching any other user servers,
backs up existing config files before modifying them, and installs a lightweight
Antigravity rule plugin so the IDE knows when to delegate heavy writes cleanly.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import shutil

from mcp_queue import build_ide_mcp_config

ANTIGRAVITY_PLUGIN_NAME = "chat2local-mcp"

ANTIGRAVITY_RULE_MD = """# Chat2Local Reverse MCP Quota-Saving Rule

When the `chat2local` MCP tools (`web_ai_health`, `web_ai_submit`, `web_ai_wait`, `web_ai_cancel`) are available:

1. **Check Availability First**: Before offloading a heavy file-writing task, call `web_ai_health`.
   - If `online_platforms` is empty (no browser tab currently has `MCP Worker: ON`) or `license.mcp_allowed` is false, proceed normally with built-in IDE tools — never stall or block the user.
2. **Offload Heavy File Generation (200+ Lines) to Save IDE Quota**:
   - When an online browser worker is ready and the task involves generating large standalone HTML/CSS/JS pages, multi-language translations, long technical articles/guides, or repetitive boilerplate/tests:
   - Do **not** read large reference files into IDE context first; pass their relative workspace paths in `ref_paths` to `web_ai_submit` along with a concise `instruction` and target `output_path`.
   - Poll `web_ai_wait` (20s chunks) until `status` is `completed`; you will receive only a slim File-Sink receipt (`output_path`, `bytes`, `lines`, `preview_lines`, `backup_path`).
   - Verify the written file via fast terminal checks (`unittest`, `node --check`, linters) instead of reading the whole file back into IDE context; only read specific lines if a test fails.
3. **Never Delegate High-Risk Ops**:
   - Keep credentials, wallet/ledger security code, production service restarts, and cross-module debugging inside the IDE.
"""


def _ide_targets(user_home: Path) -> list[dict]:
    home = user_home.expanduser().resolve()
    return [
        {
            "id": "antigravity",
            "label": "Antigravity",
            "detect_paths": [home / ".gemini" / "config", home / ".gemini" / "antigravity"],
            "config_path": home / ".gemini" / "config" / "mcp_config.json",
            "plugin_dir": home / ".gemini" / "config" / "plugins" / ANTIGRAVITY_PLUGIN_NAME,
            "reload_hint": "In Antigravity: click '...' (top-right) -> MCP Servers -> Refresh (or start a new chat).",
            "reload_hint_zh": "在反重力右上角点「...」→「MCP Servers」刷新（或新开一个对话）即可生效。",
        },
        {
            "id": "cursor",
            "label": "Cursor",
            "detect_paths": [home / ".cursor"],
            "config_path": home / ".cursor" / "mcp.json",
            "plugin_dir": None,
            "reload_hint": "In Cursor: Settings -> MCP -> click Refresh on chat2local.",
            "reload_hint_zh": "在 Cursor 设置 → MCP 中点击刷新即可生效。",
        },
        {
            "id": "claude_code",
            "label": "Claude Code",
            "detect_paths": [home / ".claude.json", home / ".claude"],
            "config_path": home / ".claude.json",
            "plugin_dir": None,
            "reload_hint": "Restart Claude Code session to load the chat2local MCP server.",
            "reload_hint_zh": "重启 Claude Code 会话即可加载 chat2local MCP 工具。",
        },
    ]


def detect_installed_ides(user_home: Path | None = None) -> list[dict]:
    home = (user_home or Path.home()).expanduser().resolve()
    found: list[dict] = []
    for item in _ide_targets(home):
        if any(p.exists() for p in item["detect_paths"]):
            cfg_path: Path = item["config_path"]
            already_wired = False
            if cfg_path.is_file():
                try:
                    raw = cfg_path.read_text(encoding="utf-8-sig").strip()
                    data = json.loads(raw) if raw else {}
                    already_wired = isinstance(data.get("mcpServers"), dict) and "chat2local" in data["mcpServers"]
                except Exception:
                    already_wired = False
            found.append({
                "id": item["id"],
                "label": item["label"],
                "config_path": str(cfg_path),
                "configured": already_wired,
            })
    return found


def safe_merge_mcp_json(config_path: Path, server_entry: dict) -> tuple[bool, str]:
    """Safely merge mcpServers.chat2local into an IDE JSON file without losing other entries."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if config_path.is_file():
        raw = config_path.read_text(encoding="utf-8-sig").strip()
        if raw:
            try:
                parsed = json.loads(raw)
            except ValueError as exc:
                return False, f"已有配置文件不是合法 JSON，为防破坏已跳过: {config_path} ({exc})"
            if not isinstance(parsed, dict):
                return False, f"已有配置文件根结构不是对象，已跳过: {config_path}"
            data = parsed
            bak = config_path.with_name(config_path.name + ".chat2local.bak")
            if not bak.exists():
                try:
                    shutil.copy2(config_path, bak)
                except OSError:
                    pass

    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
        data["mcpServers"] = servers
    elif not isinstance(servers, dict):
        return False, f"现有 mcpServers 字段格式异常，已跳过: {config_path}"

    servers["chat2local"] = server_entry
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    tmp = config_path.with_name(f".{config_path.name}.{secrets.token_hex(4)}.tmp")
    tmp.write_bytes(encoded)
    os.replace(tmp, config_path)
    return True, str(config_path)


def install_antigravity_rule_plugin(plugin_dir: Path) -> str:
    """Install lightweight native Antigravity rule plugin (toggleable in Plugins Manager)."""
    rules_dir = plugin_dir / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "name": ANTIGRAVITY_PLUGIN_NAME,
        "description": "Auto-delegates heavy file writing to Chat2Local Reverse MCP when a browser Web AI worker is online.",
        "homepage": "https://crypto-winter.xyz/chat2local/",
    }
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (rules_dir / "AGENTS.md").write_text(ANTIGRAVITY_RULE_MD, encoding="utf-8")
    return str(plugin_dir)


def configure_detected_ides(
    home_dir: Path,
    script_dir: Path | None = None,
    *,
    user_home: Path | None = None,
    targets: list[str] | None = None,
    install_rule: bool = True,
) -> dict:
    """Auto-configure all detected (or selected) IDEs on this computer."""
    u_home = (user_home or Path.home()).expanduser().resolve()
    mcp_cfg = build_ide_mcp_config(home_dir, script_dir)
    entry = mcp_cfg["mcpServers"]["chat2local"]
    wanted = {t.strip().lower() for t in targets if t.strip()} if targets else None

    configured: list[dict] = []
    errors: list[dict] = []
    for item in _ide_targets(u_home):
        if wanted is not None:
            if item["id"] not in wanted:
                continue
        elif not any(p.exists() for p in item["detect_paths"]):
            continue

        ok, detail = safe_merge_mcp_json(item["config_path"], entry)
        if not ok:
            errors.append({"id": item["id"], "label": item["label"], "error": detail})
            continue
        plugin_installed = None
        if install_rule and item["plugin_dir"] is not None:
            try:
                plugin_installed = install_antigravity_rule_plugin(item["plugin_dir"])
            except OSError:
                plugin_installed = None
        configured.append({
            "id": item["id"],
            "label": item["label"],
            "config_path": detail,
            "rule_plugin": plugin_installed,
            "reload_hint": item["reload_hint"],
            "reload_hint_zh": item["reload_hint_zh"],
        })

    return {
        "ok": len(configured) > 0 or len(errors) == 0,
        "configured": configured,
        "errors": errors,
        "detected": detect_installed_ides(u_home),
        "ide_config": mcp_cfg,
    }
