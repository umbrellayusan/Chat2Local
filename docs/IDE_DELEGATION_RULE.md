# Chat2Local Reverse MCP Delegation · IDE Setup & Quota-Saving Rule

Delegate heavy file generation (long HTML/CSS/JS, multi-language translations, documentation, boilerplate tests) from **Antigravity, Cursor, or Claude Code** to your logged-in Web AI tab (**Gemini / ChatGPT / Claude / DeepSeek**) via local File-Sink — cutting IDE token consumption by up to **90%** without uploading credentials or touching remote APIs.

---

## 1. Quick Setup (1 Click — Zero JSON Editing)

1. Run the Chat2Local one-click installer (`一键安装并开启自动连接.bat` on Windows, `./install_mac_linux.sh` on macOS/Linux, or `chat2local install`) — it automatically detects **Antigravity, Cursor, and Claude Code**, safely merges `chat2local` into your IDE MCP config (preserving all other MCP servers), and installs the toggleable `chat2local-mcp` Antigravity quota-saving rule plugin.
2. You can also trigger this anytime from the browser extension popup or floating panel by clicking **`⚡ Auto-connect IDE`** (or running `chat2local setup-ide`).
3. Open your logged-in Web AI tab (e.g., `https://gemini.google.com/`) and toggle **`MCP Worker: ON`** once (remembered automatically across reloads).
4. In **Antigravity**, open **`...` (top-right) → `MCP Servers`** to see `chat2local` active (or start a new chat).

*(Manual fallback config paths — click `JSON` in popup or run `chat2local mcp-config`)*:
- **Antigravity (Global)**: `~/.gemini/config/mcp_config.json`
- **Cursor**: `~/.cursor/mcp.json` or `.cursor/mcp.json`
- **Claude Code**: `~/.claude.json` or `.mcp.json`

Example `mcp_config.json`:

```json
{
  "mcpServers": {
    "chat2local": {
      "command": "python",
      "args": ["C:\\Users\\YOUR_USER\\.chat2local\\bin\\mcp_stdio.py"]
    }
  }
}
```

---

## 2. Copyable IDE Delegation Rule (Save 90% IDE Quota)

Drop this rule into your Antigravity global/workspace rules (`AGENTS.md`), Cursor `.cursorrules`, or `CLAUDE.md`:

```markdown
## Reverse MCP Quota-Saving Delegation (Chat2Local)

When `chat2local` MCP tools (`web_ai_health`, `web_ai_submit`, `web_ai_wait`, `web_ai_cancel`) are available:
1. **Offload Heavy Writing (200+ lines)**: For standalone HTML/CSS/JS drafts, multi-language page translations, long technical guides/articles, or repetitive unit tests:
   - First call `web_ai_health` to confirm an online browser MCP Worker tab and check entitlement/workspace.
   - **Do NOT read large reference files into IDE context.** Pass their relative paths in `ref_paths` to `web_ai_submit` along with a concise `instruction` and `output_path`.
   - Poll with `web_ai_wait` (20s chunks) until `status: "completed"`. You will receive only a slim File-Sink receipt (`output_path`, `bytes`, `lines`, `preview_lines`, `backup_path`).
2. **Keep Verification & Security in IDE**:
   - After `web_ai_wait` completes, verify the written file using fast terminal commands (`unittest`, `pytest`, `node --check`, linters) instead of reading the whole file back into IDE context. Only read targeted line ranges if tests report an error.
   - Never delegate credentials, payment/ledger security logic, or production restarts to Web AI.
```

---

## 3. Tier Limits & Local Security Guarantees

- **100% Open-Source Local Sandbox**: Only binds `127.0.0.1:18923`; hard-locks `Path.resolve()` inside the chosen workspace; blocks `.env`, `.pem`, `.key`, `keystore`, `mnemonic`, `private_key`, `.sqlite/.db`, `.git`, `.bridge_backup`; supports optional subdirectory `mcp_write_allowlist`; snapshots overwritten files to `.bridge_backup/<timestamp>/`.
- **Entitlements**:
  - **Free**: Original Gemini manual bridge stays free forever; Reverse MCP returns a clear upgrade prompt (`https://crypto-winter.xyz/portal/#chat2local-pro`).
  - **Trial (3d / 50 runs)**: Includes **5 Reverse MCP runs** on Gemini (up to 2 `ref_paths` per task) to experience end-to-end IDE quota savings.
  - **Pro**: Unlimited Reverse MCP runs, 4-platform routing (`gemini` / `chatgpt` / `claude` / `deepseek`), up to 12 `ref_paths`, automatic retry on transient web failures, and queue/write panel.
