# Microsoft Edge Add-ons & Firefox AMO Free Store Submission Kit (Verified Against `manifest.json` v1.0.2)

## 1. Store Listing Copy

- **Name**: `Chat2Local (crypto-winter.xyz)`
- **Short Summary (EN, 131 chars)**: `Connect web Gemini, ChatGPT, Claude & DeepSeek to a zero-dependency Python 127.0.0.1 sandbox to edit locked local code & run tests.`
- **Short Summary (ZH, 69 chars)**: `通过本机纯 Python 零依赖 127.0.0.1 沙箱，让网页版 Gemini/ChatGPT/Claude/DeepSeek 安全读写锁定项目并跑测试。`
- **Website URL**: `https://crypto-winter.xyz/chat2local/`
- **Support / Source URL**: `https://github.com/umbrellayusan/Chat2Local`
- **Privacy Policy URL**: `https://github.com/umbrellayusan/Chat2Local/blob/main/store_assets/PRIVACY_POLICY_EN.md`

### Detailed Description (EN)
```text
Chat2Local v1.0.2 connects your browser-based AI chats (Gemini, ChatGPT, Claude, DeepSeek) to a locked local project directory through an open-source, zero-dependency Python 3.10+ sandbox running strictly on 127.0.0.1:18923.

Stop burning IDE seat quotas (Cursor, Antigravity, Claude Code), stop paying double for raw API tokens, and ditch unreliable Google Drive folder syncing that freezes on node_modules and .git.

KEY FEATURES (v1.0.2)
- Pure Python 3.10+ Local Sandbox: Zero third-party pip dependencies; open-source and auditable in minutes.
- Async Non-Blocking Execution Engine: Uses /execute_async, /jobs/<id>, and /abort so long builds or test suites never freeze your browser tab.
- Windows QuickEdit Freeze Immunity: Automatically disables console QuickEdit mode at startup to eliminate silent terminal hangs.
- Full Process-Tree Abort: One-click Abort terminates the entire subprocess tree (taskkill /F /T on Windows) cleanly.
- Repo-Wide grep_search & Detach Mode: Search your codebase fast without flooding chat context, and launch background dev servers cleanly.

DETERMINISTIC SAFETY GUARDRAILS
- Zero outbound internet host_permissions in the extension — communicates solely with http://127.0.0.1:18923/* authenticated by a random X-Bridge-Token.
- Hard-locked single workspace directory with strict path-traversal checks.
- Built-in denylist blocking .env files, private keys, keystores, and mnemonics.
- Automatic pre-write snapshots saved to .bridge_backup/ before every file edit.
- 15-turn automatic circuit breaker on closed-loop runs.

FREE OPEN-SOURCE CORE & OPTIONAL PRO
- Free forever: Open-source local Python sandbox + manual execution on web Gemini.
- Optional Pro: Multi-platform closed-loop automation across Gemini, ChatGPT, Claude, and DeepSeek with a 3-day / 50-run free trial (Base USDC at https://crypto-winter.xyz/portal/).
```

## 2. Exact `manifest.json` Permissions Justification (100% Code-Accurate)

| Manifest Field | Exact Value in `manifest.json` | Justification for Edge / Firefox Reviewers |
| --- | --- | --- |
| `permissions` | `["storage"]` | Stores only the user's local session token (`X-Bridge-Token`), draggable panel position, and UI preferences locally in `chrome.storage.local`. Zero browsing history collected. |
| `host_permissions` | `["http://127.0.0.1:18923/*"]` | Communicates exclusively with the user's self-hosted, open-source Python 3.10+ companion sandbox running locally on loopback `127.0.0.1:18923` (`/health`, `/execute_async`, `/jobs/<id>`, `/abort`). The extension has **zero** external internet host permissions. |
| `content_scripts.matches` | `gemini.google.com`, `chatgpt.com`, `chat.openai.com`, `claude.ai`, `chat.deepseek.com` | Detects structured Chat2Local JSON action blocks inside the active AI chat tab, renders the draggable Execute/Abort panel, and inserts sandbox results back into the chat composer at the user's explicit request. |

## 3. Notes for Reviewers (3-Step Verification — No Paid Account Needed)

```text
Chat2Local v1.0.2 pairs this extension with a zero-dependency open-source Python 3.10+ local companion server from https://github.com/umbrellayusan/Chat2Local. No paid account or payment details are required to test the complete free workflow.

Step 1 — Start the local sandbox in an isolated test folder:
1. Ensure Python 3.10+ is installed (`python --version`).
2. Download https://github.com/umbrellayusan/Chat2Local and create a folder `test-workspace` with `hello.txt` and `.env` (`SECRET=DO_NOT_READ`).
3. Run: `python server/bridge_server.py --root "./test-workspace"`
4. Confirm it binds strictly to `127.0.0.1:18923` and prints a random `X-Bridge-Token`.

Step 2 — Verify connection & manual execution in Gemini Web (free tier):
1. Open https://gemini.google.com/ with the extension loaded.
2. Paste the printed `X-Bridge-Token` into the draggable Chat2Local panel and click Connect (badge turns green via GET http://127.0.0.1:18923/health).
3. Trigger a Chat2Local JSON block reading `hello.txt` and writing `out.txt`, then click Execute. Confirm `out.txt` is created inside `test-workspace`.

Step 3 — Verify security guardrails & zero external data egress:
1. Attempt to read `.env` or `../outside.txt`: confirm the sandbox rejects it immediately.
2. Overwrite `hello.txt`: confirm the original snapshot is preserved in `test-workspace/.bridge_backup/`.
3. Run a 15-second sleep command (`python -c "import time; time.sleep(15)"`) and click Abort: confirm immediate process-tree termination.
4. Inspect DevTools Network tab: confirm the extension communicates exclusively with `http://127.0.0.1:18923/*`.
```
